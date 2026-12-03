"""V4 evaluation helpers — friend's evaluation datasets + results."""
import json
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
EVAL_DIR = os.path.join(BASE_DIR, "evaluation")


def _load_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def evaluation_results():
    """Friend's stored evaluation results (retrieval / RAG / multilingual /
    summarisation), plus the dataset sizes. These are THEIR measured
    numbers on the friend's 996-section corpus — kept as-is, labelled."""
    out = {"source": "friend's evaluation run on the 996-section corpus (kept as-is)"}
    for name in ("retrieval_evaluation", "rag_evaluation",
                 "multilingual_evaluation", "summarization_evaluation"):
        data = _load_json(os.path.join(EVAL_DIR, "results", name + ".json"))
        if data is not None:
            out[name] = data
    return out


def list_acts():
    from corpus import load_corpus
    counts = {}
    for s in load_corpus():
        counts[s["act"]] = counts.get(s["act"], 0) + 1
    meta = {"BNS": ("BNS_2023", "Bharatiya Nyaya Sanhita, 2023"),
            "BNSS": ("BNSS_2023", "Bharatiya Nagarik Suraksha Sanhita, 2023"),
            "CPA": ("CPA_2019", "Consumer Protection Act, 2019")}
    acts = []
    for short, (act_id, name) in meta.items():
        acts.append({"act_id": act_id, "short_name": short, "act_name": name,
                     "section_count": counts.get(short, 0)})
    return acts


def list_judgments():
    """V4 judgments: Deepak's 5 (1-3 real JUDIS, 4-5 SAMPLE, labelled in
    the files) + friend's 17-judgment corpus (as supplied, source_dataset
    recorded per entry)."""
    out = []
    for n in range(1, 6):
        path = os.path.join(BASE_DIR, "data", "judgments", f"judgment_{n}.txt")
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as f:
            text = f.read()
        real = n <= 3
        out.append({"id": f"deepak-{n}", "title": f"Judgment {n} — " +
                    ("real Supreme Court judgment (JUDIS)" if real else "SAMPLE judgment — not real"),
                    "court": "Supreme Court of India" if real else "Sample",
                    "is_sample": not real, "judgment_text": text,
                    "word_count": len(text.split())})
    corpus = _load_json(os.path.join(BASE_DIR, "data", "judgments_corpus.json")) or []
    for j in corpus:
        out.append({"id": j.get("id"), "title": j.get("title", "")[:120],
                    "court": j.get("court", ""), "is_sample": False,
                    "source_dataset": j.get("source_dataset"),
                    "source_file": j.get("source_file"),
                    "judgment_text": j.get("judgment_text", ""),
                    "reference_summary": j.get("reference_summary", ""),
                    "word_count": j.get("word_count")})
    return out


def live_retrieval_eval(limit=20):
    """Live V4 retrieval check on the friend's retrieval dataset:
    fraction of queries whose expected section is the top-1 hit."""
    from retrieval import search
    ds = _load_json(os.path.join(EVAL_DIR, "retrieval_dataset.json"))
    if not ds:
        return {"error": "retrieval_dataset.json not found"}
    items = ds if isinstance(ds, list) else ds.get("queries") or ds.get("items") or []
    items = items[:limit]
    top1 = top5 = 0
    checked = 0
    for item in items:
        q = item.get("query") or item.get("question") or ""
        expected = item.get("expected_section") or item.get("section_id") or item.get("expected")
        if not q or not expected:
            continue
        checked += 1
        try:
            hits = [h["id"] for h in search(q, top_k=5)]
        except Exception:
            continue
        exp = str(expected)
        if hits and (hits[0] == exp or hits[0].endswith(exp) or exp in hits[0]):
            top1 += 1
        if any(h == exp or h.endswith(exp) or exp in h for h in hits):
            top5 += 1
    return {"checked": checked, "top1_accuracy": round(top1 / checked, 4) if checked else 0,
            "top5_accuracy": round(top5 / checked, 4) if checked else 0,
            "note": "Live check on V4 merged corpus (1001 sections), first N dataset queries."}
