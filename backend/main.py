"""
Nyaya Sahayak V4 — FastAPI backend (hybrid)
=============================================
Built on the friend's FastAPI structure (main.py / config.py, lifespan
index loader, CORS, request logging, Swagger at /docs) with Deepak's
V3 core modules ported in:

  * corpus.py / retrieval.py — merged 1001-section corpus, hybrid
    BM25 + dense, Heading Reranker, optional in-memory FAISS
  * answer.py — Gemini (3.8-flash -> 3.5-flash-lite -> 3.5-flash,
    120s timeout, 1 retry) + template fallback. NO Ollama anywhere.
  * summariser.py — TextRank + T5-small (default) / BART / Flan-T5-base
  * history.py — JSON history + SQLite mirror (data/nyaya_sahayak.db)
  * uploads.py — judgment + act uploads

V4 rules:
  * SHORT answers: bullet points only, 2-4 points max, each 1 line.
  * STRICT guardrail: relevance < 0.5 or silly/off-topic -> ONLY
    "I don't know" (Kannada: "ನನಗೆ ಗೊತ್ತಿಲ್ಲ") — no citations, no
    scores/graph, no disclaimer, Gemini AND template paths.
  * Disclaimer (real answers only, one line):
    "Note: General legal information only — not legal advice."

Routes (all under /api, plus the friend's routes for the React UI):
  GET  /api/health, /api/methods?q=, /api/acts, /api/acts/{act}/sections,
       /api/section/{id}, /api/judgments, /api/judgments/{id},
       /api/sample-judgment?n=, /api/evaluation, /api/evaluation/results,
       /api/history
  POST /api/ask (= /api/chat), /api/retrieve, /api/summarise (= /api/summarize),
       /api/test-gemini, /api/upload-judgment, /api/upload-act,
       /api/conversations (compat shim -> history)
  DELETE /api/history, /api/history/{id}, /api/conversations/{id} (compat)

Run:  uvicorn main:app --host 127.0.0.1 --port 8000
  (from the backend/ folder; or: bash ../run_backend.sh)
Docs: http://127.0.0.1:8000/docs
"""
import io
import json
import logging
import os
import sys
import time
from contextlib import asynccontextmanager

# Allow `import corpus` etc. when run as `uvicorn main:app` from backend/.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from answer import AI_MODE, DISCLAIMER, generate_answer, gemini_key_available, test_gemini_key
from corpus import load_corpus
from evaluation import evaluation_results, list_acts, list_judgments, live_retrieval_eval
from history import add_entry as _hist_add  # noqa: F401  (re-exported via history_store)
import history as history_store
from retrieval import (bm25_search, dense_available, dense_search, faiss_available,
                       reload_index, search, tfidf_search, boolean_search)
from summariser import abstractive_model_name, load_sample_judgment, summarise_judgment
from uploads import MAX_UPLOAD_BYTES, add_sections_to_corpus, corpus_size, extract_text, parse_sections

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s")
logger = logging.getLogger("nyaya_sahayak_v4")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Nyaya Sahayak V4 starting — loading merged corpus ...")
    secs = load_corpus()
    logger.info("Loaded %d sections (BNS/BNSS/CPA merged)", len(secs))
    yield
    logger.info("Nyaya Sahayak V4 shutting down.")


app = FastAPI(title="Nyaya Sahayak API — V4",
              description="Legal Q&A for Citizens (BNS, BNSS, CPA 2019). "
                          "General legal information only — not legal advice.",
              version="4.0.0", docs_url="/docs", redoc_url="/redoc",
              lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    logger.info("%s %s -> %d (%.1f ms)", request.method, request.url.path,
                response.status_code, (time.perf_counter() - start) * 1000)
    return response


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s: %s", request.method, request.url.path, exc)
    return JSONResponse(status_code=500, content={"detail": "An internal error occurred.",
                                                  "error_type": type(exc).__name__})


# ---------------------------------------------------------------- health
@app.get("/")
def root():
    return {"name": "Nyaya Sahayak", "version": "4.0.0", "docs": "/docs",
            "health": "/api/health"}


@app.get("/api/health")
def health():
    return {"status": "ok", "version": "4.0.0",
            "dense_available": dense_available(),
            "faiss_available": faiss_available(),
            "ai_mode": AI_MODE, "disclaimer": DISCLAIMER,
            "gemini_key_set": gemini_key_available(),
            "corpus_size": corpus_size(),
            "abstractive_model": abstractive_model_name()}


# ---------------------------------------------------------------- ask / chat
def _do_ask(data: dict):
    question = (data.get("question") or "").strip()
    language = data.get("language") or "en"
    if language == "auto":
        language = "en"
    if not question:
        return {"answer": "I don't know", "citations": [], "refused": True,
                "top_score": 0.0, "ai_mode": "refused", "scores": []}
    result = generate_answer(question, language=language,
                             gemini_key=data.get("gemini_key"),
                             ai_mode=data.get("ai_mode"))
    entry = history_store.add_entry(question, result["answer"], result["citations"],
                                    result["top_score"], language,
                                    result.get("ai_mode", "template"),
                                    refused=result["refused"])
    result["history_id"] = entry["id"]
    return result


@app.post("/api/ask")
def ask(data: dict):
    return _do_ask(data)


@app.post("/api/chat")
def chat(data: dict):
    """Friend's React chat route — same answer, friend-shaped response."""
    q = (data.get("question") or "").strip()
    lang = data.get("language") or "en"
    if lang == "auto":
        lang = "en"
    r = _do_ask({"question": q, "language": lang,
                 "gemini_key": data.get("gemini_key"),
                 "ai_mode": data.get("ai_mode")})
    _act_full = {"BNS": "Bharatiya Nyaya Sanhita (BNS), 2023",
                 "BNSS": "Bharatiya Nagarik Suraksha Sanhita (BNSS), 2023",
                 "CPA": "Consumer Protection Act, 2019"}
    _cites = [{"source_id": c["id"], "id": c["id"], "act": c["act"],
               "act_name": _act_full.get(c["act"], c["act"]),
               "section_number": c["section"], "section_heading": c["title"],
               "text": c["text"], "chapter": "", "effective_date": "",
               "source": c.get("source", "Gazette of India / India Code"),
               "verified": True, "score": c.get("score")}
              for c in r["citations"]]
    return {"conversation_id": r.get("history_id"), "message_id": r.get("history_id"),
            "answer": r["answer"], "citations": _cites,
            "refused": r["refused"], "refusal_reason": "I don't know" if r["refused"] else None,
            "rejected_citations": [], "sources": [c.get("id") for c in r["citations"]],
            "confidence": r["top_score"], "relevance_score": r["top_score"],
            "language": lang, "model": "gemini-3.8-flash", "provider": "gemini",
            "retrieval_method": "hybrid", "disclaimer": DISCLAIMER if not r["refused"] else "",
            "date_applicability": None, "safety_checks": {"refused": r["refused"]}}


@app.post("/api/test-gemini")
def test_gemini(data: dict):
    ok, message = test_gemini_key(data.get("key") or "")
    return {"ok": ok, "message": message}


# ---------------------------------------------------------------- retrieval lab / acts
@app.get("/api/methods")
def methods(q: str = ""):
    if not q:
        return {"error": "Pass ?q=your+question"}
    return {"query": q,
            "boolean_and": [s["id"] for s in boolean_search(q, mode="AND")],
            "boolean_or": [s["id"] for s in boolean_search(q, mode="OR")],
            "tfidf": [{"id": s["id"], "score": s["score"]} for s in tfidf_search(q, 5)],
            "bm25": [{"id": s["id"], "score": s["score"]} for s in bm25_search(q, 5)],
            "dense": [{"id": s["id"], "score": s["score"]} for s in dense_search(q, 5)],
            "hybrid": [{"id": s["id"], "score": s["score"]} for s in search(q, 5)],
            "dense_available": dense_available(), "faiss_available": faiss_available()}


@app.post("/api/retrieve")
def retrieve(data: dict):
    q = (data.get("query") or "").strip()
    method = (data.get("method") or "hybrid").lower()
    top_k = int(data.get("top_k") or 5)
    act_filter = data.get("act_filter")
    if method == "boolean":
        out = boolean_search(q, mode="AND")[:top_k]
        return {"query": q, "method": method,
                "results": [{"id": s["id"], "act": s["act"], "section": s["section"],
                             "title": s["title"], "text": s["text"], "score": 1.0} for s in out]}
    fn = {"tfidf": tfidf_search, "bm25": bm25_search, "dense": dense_search}.get(method, search)
    out = fn(q, top_k)
    if act_filter:
        short = {"BNS_2023": "BNS", "BNSS_2023": "BNSS", "CPA_2019": "CPA"}.get(act_filter, act_filter)
        out = [s for s in out if s["act"] == short]
    return {"query": q, "method": method, "results": out}


@app.get("/api/acts")
def acts():
    return {"acts": list_acts()}


@app.get("/api/acts/{act_id}/sections")
def act_sections(act_id: str, search: str = "", offset: int = 0, limit: int = 50):
    short = {"BNS_2023": "BNS", "BNSS_2023": "BNSS", "CPA_2019": "CPA"}.get(act_id, act_id)
    secs = [s for s in load_corpus() if s["act"] == short]
    if search:
        q = search.lower()
        secs = [s for s in secs if q in s["title"].lower() or q in s["text"].lower()
                or q in str(s["section"])]
    return {"act": short, "total": len(secs),
            "sections": [{"id": s["id"], "act": s["act"], "section": s["section"],
                          "title": s["title"], "text": s["text"][:600],
                          "source": s.get("source", "")} for s in secs[offset:offset + limit]]}


@app.get("/api/section/{section_id}")
def section_detail(section_id: str):
    for s in load_corpus():
        if s["id"] == section_id or s["id"] == section_id.replace("_2023_", "-").replace("_2019_", "-"):
            return s
    return JSONResponse(status_code=404, content={"detail": "Section not found"})


# ---------------------------------------------------------------- summarise / judgments
@app.post("/api/summarise")
def summarise(data: dict):
    text = (data.get("text") or data.get("judgment_text") or "").strip()
    reference = (data.get("reference") or data.get("reference_summary") or "").strip() or None
    if not text:
        # A judgment_id alone: load it from the bundled judgments.
        jid = data.get("judgment_id")
        if jid:
            for j in list_judgments():
                if str(j.get("id")) == str(jid):
                    text = j.get("judgment_text", "")
                    if not reference:
                        reference = j.get("reference_summary") or None
                    break
    if not text:
        return JSONResponse(status_code=400, content={"error": "Please paste a judgment text first."})
    base = summarise_judgment(text, reference=reference)
    # Enrich to the friend's SummarizerPage shape (keeps V3 fields too).
    def _wrap(s, model_name):
        words = s.split()
        src_words = set(text.lower().split())
        grounded = round(len([w for w in set(words) if w.lower() in src_words]) / max(len(set(words)), 1), 4) if words else 0.0
        return {"summary": s, "word_count": len(words), "compression_ratio": round(len(words) / max(len(text.split()), 1), 4),
                "lexical_source_grounding": grounded, "model_name": model_name,
                "chunks_processed": 1, "structured_sections": {}}
    r = base.get("rouge") or {}
    def _rouge_block(d):
        d = d or {}
        return {"rouge1": {"f1": d.get("rouge1", 0)}, "rouge2": {"f1": d.get("rouge2", 0)},
                "rougeL": {"f1": d.get("rougeL", 0)}}
    model_name = base.get("abstractive_model") or "t5-small"
    base["extractive"] = _wrap(base.get("extractive", ""), "TextRank")
    base["abstractive"] = _wrap(base.get("abstractive", ""), model_name)
    base["rouge_comparison"] = {"textrank": _rouge_block(r.get("extractive")),
                                "abstractive": _rouge_block(r.get("abstractive"))}
    base["grounding_comparison"] = {"textrank": {"lexical_source_grounding": base["extractive"]["lexical_source_grounding"]},
                                    "abstractive": {"lexical_source_grounding": base["abstractive"]["lexical_source_grounding"]}}
    base["original_word_count"] = len(text.split())
    base["disclaimer"] = DISCLAIMER
    return base


@app.post("/api/summarize")
def summarize(data: dict):
    return summarise(data)


@app.get("/api/sample-judgment")
def sample_judgment(n: int = 1):
    n = max(1, min(5, n))
    text, reference = load_sample_judgment(n)
    return {"number": n, "text": text, "reference": reference}


@app.get("/api/judgments")
def judgments():
    return {"judgments": list_judgments()}


@app.get("/api/judgments/{judgment_id}")
def judgment_detail(judgment_id: str):
    for j in list_judgments():
        if str(j.get("id")) == judgment_id:
            return j
    return JSONResponse(status_code=404, content={"detail": "Judgment not found"})


# ---------------------------------------------------------------- evaluation
@app.get("/api/evaluation")
def evaluation():
    return evaluation_results()


@app.get("/api/evaluation/results")
def evaluation_results_route():
    return evaluation_results()


@app.get("/api/evaluation/live")
def evaluation_live():
    return live_retrieval_eval()


# ---------------------------------------------------------------- uploads
@app.post("/api/upload-judgment")
async def upload_judgment(file: UploadFile = File(...),
                          reference: UploadFile = File(None)):
    try:
        data = await file.read()
        if len(data) > MAX_UPLOAD_BYTES or len(data) == 0:
            return JSONResponse(status_code=400, content={"error": "File is empty or over the 10 MB limit."})
        text = extract_text(data, file.filename)
        if len(text.strip()) < 100:
            return JSONResponse(status_code=400, content={"error": "Could not read enough text — try a text PDF or .txt file."})
        ref = None
        if reference is not None:
            ref_data = await reference.read()
            ref = extract_text(ref_data, reference.filename).strip() or None
        result = summarise_judgment(text, reference=ref)
        result["filename"] = file.filename
        result["text_chars"] = len(text)
        return result
    except Exception as exc:
        return JSONResponse(status_code=400, content={"error": f"Could not read this file: {exc}"})


@app.post("/api/upload-act")
async def upload_act(file: UploadFile = File(...), act: str = Form("OTHER")):
    try:
        data = await file.read()
        if len(data) > MAX_UPLOAD_BYTES or len(data) == 0:
            return JSONResponse(status_code=400, content={"error": "File is empty or over the 10 MB limit."})
        act = (act or "OTHER").upper()
        if act not in ("BNS", "BNSS", "CPA", "OTHER"):
            act = "OTHER"
        text = extract_text(data, file.filename)
        sections = parse_sections(text, act, source=file.filename)
        added, skipped = add_sections_to_corpus(sections, act)
        reload_index()
        return {"filename": file.filename, "act": act, "parsed": len(sections),
                "added": added, "skipped": skipped, "corpus_size": corpus_size(),
                "message": f"Added {added} new section(s) from {file.filename} "
                           f"({skipped} already in the corpus). Corpus now has {corpus_size()} sections."}
    except Exception as exc:
        return JSONResponse(status_code=400, content={"error": str(exc)})


# ---------------------------------------------------------------- history (V3 + compat shims)
@app.get("/api/history")
def get_history():
    return {"history": history_store.list_entries()}


@app.delete("/api/history/{entry_id}")
def delete_history_entry(entry_id: str):
    if history_store.delete_entry(entry_id):
        return {"deleted": entry_id}
    return JSONResponse(status_code=404, content={"error": "History entry not found."})


@app.delete("/api/history")
def clear_history():
    return {"cleared": history_store.clear_all()}


@app.get("/api/conversations")
def list_conversations():
    return [{"id": e["id"], "title": e["question"][:60], "language": e["language"],
             "created_at": e["timestamp"]} for e in history_store.list_entries()]


@app.get("/api/conversations/{conv_id}")
def get_conversation(conv_id: str):
    for e in history_store.list_entries():
        if e["id"] == conv_id:
            return {"id": e["id"], "title": e["question"][:60],
                    "messages": [{"id": e["id"] + "-q", "role": "user", "content": e["question"],
                                  "created_at": e["timestamp"]},
                                 {"id": e["id"] + "-a", "role": "assistant", "content": e["answer"],
                                  "created_at": e["timestamp"],
                                  "metadata": {"refused": e["refused"], "citations": e["citations"]}}]}
    return JSONResponse(status_code=404, content={"detail": "Conversation not found"})


@app.post("/api/conversations")
def create_conversation(data: dict):
    return {"id": "new", "title": data.get("title", "New Legal Consultation"),
            "language": data.get("language", "en")}


@app.post("/api/conversations/{conv_id}/clear")
def clear_conversation(conv_id: str):
    return {"cleared": conv_id}


@app.delete("/api/conversations/{conv_id}")
def delete_conversation(conv_id: str):
    history_store.delete_entry(conv_id)
    return {"deleted": conv_id}


if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", "8000"))
    print(f"Nyaya Sahayak V4 — starting at http://127.0.0.1:{port}  (docs: /docs)")
    uvicorn.run("main:app", host="127.0.0.1", port=port)
