"""
answer.py — Module 3: Answer Generation / RAG (Member 3)
---------------------------------------------------------
Retrieval-Augmented Generation: the answer is built ONLY from the
sections returned by retrieval.search(). The LLM (if one is configured)
is never allowed to answer from its own memory, and no section number
is ever invented — every citation comes from a retrieved section.

How it works:
  1. search(query, top_k=5)  -> top sections with hybrid scores.
  2. Guardrail (V4 STRICT): if the best score is below THRESHOLD (0.5),
     or the question is silly/off-topic, answer ONLY "I don't know"
     (Kannada: "ನನಗೆ ಗೊತ್ತಿಲ್ಲ") — no sections, no scores, no disclaimer.
  3. Otherwise, build a prompt with the top 3 sections and answer
     according to AI_MODE (see below):
       * "template": the local template fallback, which writes the
         answer in plain language from the retrieved section texts.
         Always correct, always works.
       * "gemini" (RECOMMENDED, Version 3): Google's free Gemini
         API (model gemini-3.8-flash) answers from ONLY those
         sections. Needs a free key from Google AI Studio, pasted
         in the Settings tab (stored in the browser only) or set as
         the GEMINI_API_KEY environment variable. If the call fails,
         the template is used.
       * "local": a free local instruction model
         (google/flan-t5-small, CPU) answers from ONLY those
         sections. No API key, no internet needed after the first
         download. If the model cannot load, the template is used.
         EXPERIMENTAL — tested 29 Nov 2026, both flan-t5-small and
         flan-t5-base gave wrong or partial answers (see README).
       * "openai": ask an OpenAI-compatible LLM (needs
         OPENAI_API_KEY), with the instruction to use ONLY those
         sections. If the call fails, the template is used.
  4. Every answer ends with the exact disclaimer (see DISCLAIMER).

Set AI_MODE with the NYAYA_AI_MODE environment variable
("auto" | "gemini" | "template" | "local" | "openai").
Default is "auto": Gemini if a key is available (env var or the key
the user pasted in Settings), otherwise the template. The local model
can be changed with NYAYA_LOCAL_MODEL (default
"google/flan-t5-small"; try "google/flan-t5-base" on a stronger
machine — ~1 GB download).

Kannada: language="kn" (or a query written in Kannada script)
  uses a Kannada template in the fallback, and asks the LLM to
  answer in Kannada when an LLM is configured.
"""

import os
import re

from retrieval import search

# Guardrail: minimum hybrid score for an answer. Below this, refuse.
THRESHOLD = 0.5

# --- AI mode --------------------------------------------------------------
# "auto" (default, Version 3): Gemini if a key is available, else template.
# "gemini": Google Gemini API (free key from Google AI Studio).
# "template": always use the local template fallback.
# "local": free local model, no key needed.
# "openai": OpenAI-compatible LLM, needs OPENAI_API_KEY.
#
# Default is NOT "local", for a tested reason (29 Nov 2026): both free
# local models tried — google/flan-t5-small and google/flan-t5-base —
# failed to answer the demo queries correctly. They copy section text
# instead of answering, answer from the wrong section (e.g. snatching
# BNS-304 for a theft question), or say "I do not know" to a question
# the sections answer. The template fallback always gives a correct,
# cited answer, so it is the fallback for every mode. Set
# NYAYA_AI_MODE=local to try the local model, or NYAYA_AI_MODE=openai
# for a full LLM (needs a key). See README.
AI_MODE = os.environ.get("NYAYA_AI_MODE", "auto").lower()
if AI_MODE not in ("auto", "gemini", "local", "openai", "template"):
    AI_MODE = "auto"

# Gemini models (free tier), tried in order. Change with GEMINI_MODEL
# to force one model. 3.8-flash is the newest but often 503-overloaded;
# 2.5-flash / 2.5-flash-lite are older, stable and usually available,
# so a 503 on one model instantly falls through to the next — no
# waiting during a presentation. Template fallback is the last resort.
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
# NOTE: all 2.x models (2.0 / 2.5-flash / 2.5-flash-lite) return 404
# "no longer available to new users" for a brand-new API key — Google
# retired them for new users (Nov 2026 release notes). Their replacements
# for new keys are 3.8-flash and 3.5-flash-lite, so those are the fallback.
GEMINI_MODELS = [GEMINI_MODEL, "gemini-3.5-flash-lite", "gemini-3.5-flash"]
# Deduplicate, keeping order (in case GEMINI_MODEL is already 3.5-*).
GEMINI_MODELS = list(dict.fromkeys(GEMINI_MODELS))


def _gemini_url(model):
    return ("https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent")


def gemini_key_available():
    """True if a Gemini key is set in the environment."""
    return bool(os.environ.get("GEMINI_API_KEY")
                or os.environ.get("GOOGLE_API_KEY"))


def _gemini_key(explicit=None):
    """The Gemini key to use: an explicitly passed key first (the one
    the user pasted in Settings — it is never stored on the server),
    then the GEMINI_API_KEY / GOOGLE_API_KEY environment variable."""
    if explicit:
        return explicit.strip()
    return (os.environ.get("GEMINI_API_KEY")
            or os.environ.get("GOOGLE_API_KEY") or "").strip() or None


def _gemini_call(api_key, prompt, timeout=120):
    """One call to the Gemini REST API. Returns the model text, or
    raises RuntimeError with the API's error message.
    Tries models in GEMINI_MODELS order: on a 503/429 (overloaded /
    rate-limited) it instantly tries the next model instead of making
    the user wait. Retries once on a network/read timeout, which is
    common on a slow connection."""
    import requests

    last_exc = None
    for model in GEMINI_MODELS:
        for _attempt in range(2):
            try:
                resp = requests.post(
                    _gemini_url(model),
                    headers={"x-goog-api-key": api_key,
                             "Content-Type": "application/json"},
                    json={"contents": [{"parts": [{"text": prompt}]}],
                          "generationConfig": {"temperature": 0.2}},
                    timeout=timeout,
                )
                break
            except (requests.exceptions.Timeout,
                    requests.exceptions.ConnectionError) as exc:
                last_exc = exc
                continue
        else:
            continue  # timed out on this model twice — try next model
        if resp.status_code in (503, 429, 404):
            # 503/429 = overloaded / rate-limited; 404 = model retired
            # for new keys (all 2.x models). Either way, try next model.
            print(f"[answer] Gemini {model} unusable "
                  f"({resp.status_code}), trying next model...")
            last_exc = RuntimeError(
                f"Gemini API error ({resp.status_code}): "
                f"{model} is unavailable right now.")
            continue  # try next model immediately, no waiting
        if resp.status_code != 200:
            try:
                msg = resp.json().get("error", {}).get("message", resp.text)
            except Exception:
                msg = resp.text
            raise RuntimeError(
                f"Gemini API error ({resp.status_code}): {msg}")
        data = resp.json()
        try:
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()
        except (KeyError, IndexError, TypeError):
            raise RuntimeError("Gemini returned an empty or unexpected reply.")
    raise RuntimeError(
        f"All Gemini models are busy right now ({last_exc}). "
        "Try again in a minute — the app falls back to template "
        "answers meanwhile, so the demo never stalls.")


def test_gemini_key(api_key):
    """Check a pasted Gemini key with one tiny call.
    Returns (ok: bool, message: str). Never raises."""
    if not api_key or not api_key.strip():
        return False, "Paste a Gemini API key first."
    try:
        text = _gemini_call(api_key.strip(),
                            "Reply with exactly this word: OK", timeout=90)
        if "OK" in text.upper():
            return True, "Key works — Gemini answered OK."
        return True, f"Key works — Gemini replied: {text[:100]}"
    except Exception as exc:
        return False, str(exc)


def _gemini_answer(query, sections, language, api_key):
    """Ask Gemini, using ONLY the retrieved sections. Returns the
    answer string, or None if there is no key / the call fails."""
    if not api_key:
        return None
    try:
        context = "\n\n".join(
            f"{s['act']} Section {s['section']} ({s['title']}): {s['text']}"
            for s in sections
        )
        lang = "Kannada" if language == "kn" else "English"
        prompt = (
            "Answer ONLY in bullet points: 2-4 points max, each point 1 short line. "
            "No paragraphs, no introduction, no extra explanation. "
            "Cite the exact act and section number in each point. "
            "Short, plain, simple language. If the sections do not contain "
            "the answer, reply with only: I don't know. "
            "Use ONLY the sections below.\n\n"
            f"Sections:\n{context}\n\nQuestion: {query}\nAnswer in {lang} (bullet points only):"
        )
        return _gemini_call(api_key, prompt)
    except Exception as exc:  # API unavailable -> caller uses the fallback
        print(f"[answer] Gemini call failed, using local fallback: {exc}")
        return None

# Local model: small instruction-tuned model that runs on CPU.
# flan-t5-small (~300 MB download) is the default because it fits a
# laptop and answers in seconds on CPU. Set NYAYA_LOCAL_MODEL to
# "google/flan-t5-base" (~1 GB) for better answers on a stronger machine.
LOCAL_MODEL = os.environ.get("NYAYA_LOCAL_MODEL", "google/flan-t5-small")

# V4: SHORT answers — bullet points only, 2-4 points max, each 1 line.
# Disclaimer is one short line, on real answers only (never on "I don't know").
DISCLAIMER = "Note: General legal information only — not legal advice."
IDK_EN = "I don't know"
IDK_KN = "ನನಗೆ ಗೊತ್ತಿಲ್ಲ"

REFUSAL = IDK_EN  # V4 strict guardrail: ONLY "I don't know", nothing else.

# A few Kannada words/phrases for the template fallback. This is NOT a
# full translation — it gives a Kannada answer built from the same
# retrieved sections. A real LLM (see _llm_answer) gives full Kannada.
_KANNADA_INTRO = {
    "BNS": "ಭಾರತೀಯ ನ್ಯಾಯ ಸಂಹಿತೆ (BNS)",
    "BNSS": "ಭಾರತೀಯ ನಾಗರಿಕ ಸುರಕ್ಷಾ ಸಂಹಿತೆ (BNSS)",
    "CPA": "ಗ್ರಾಹಕ ಸಂರಕ್ಷಣಾ ಕಾಯ್ದೆ, 2019",
}
_KANNADA_DISCLAIMER = "ಗಮನಿಸಿ: ಸಾಮಾನ್ಯ ಕಾನೂನು ಮಾಹಿತಿ ಮಾತ್ರ — ಕಾನೂನು ಸಲಹೆಯಲ್ಲ."


def _is_kannada(text):
    """True if the text contains Kannada script (U+0C80–U+0CFF)."""
    return bool(re.search(r"[\u0c80-\u0cff]", text))


def _llm_answer(query, sections, language):
    """Ask an OpenAI-compatible LLM, using ONLY the retrieved sections.

    Returns the answer string, or None if no LLM is configured / it fails.
    Set OPENAI_API_KEY (and optionally OPENAI_BASE_URL / OPENAI_MODEL)
    to enable this. No key is needed for the demo — the fallback is used.
    """
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return None
    try:
        from openai import OpenAI

        client = OpenAI(
            api_key=api_key,
            base_url=os.environ.get("OPENAI_BASE_URL"),
        )
        model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
        context = "\n\n".join(
            f"{s['act']} Section {s['section']} ({s['title']}): {s['text']}"
            for s in sections
        )
        lang = "Kannada" if language == "kn" else "English"
        prompt = (
            "Answer ONLY in bullet points: 2-4 points max, each point 1 short line. "
            "No paragraphs, no introduction, no extra explanation. "
            "Cite the exact act and section number in each point. "
            "Short, plain, simple language. If the sections do not contain "
            "the answer, reply with only: I don't know. "
            "Use ONLY the sections below.\n\n"
            f"Sections:\n{context}\n\nQuestion: {query}\nAnswer in {lang} (bullet points only):"
        )
        resp = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
        )
        return resp.choices[0].message.content.strip()
    except Exception as exc:  # LLM unavailable -> caller uses the fallback
        print(f"[answer] LLM call failed, using local fallback: {exc}")
        return None


def _rag_prompt(query, sections, language):
    """Build the RAG prompt: ONLY the retrieved sections may be used.

    The question comes first so that, if the prompt is truncated to
    fit the model, the question is never the part that gets cut off.
    Each section is capped at 1200 characters so the whole prompt
    fits in ~1024 tokens. (Tested 29 Nov 2026: giving the model only
    the 2 most query-relevant sentences per section made flan-t5
    answer WORSE — it picked the wrong section and output fragments
    like "(iv)" — so the fuller section text is used.)
    """
    lang = "Kannada" if language == "kn" else "English"
    context = "\n\n".join(
        f"{s['act']} Section {s['section']} ({s['title']}): "
        f"{s['text'][:1200]}"
        for s in sections
    )
    return (
        "Answer the question below using ONLY the legal sections given. "
        "Do not use any other knowledge. Answer ONLY in bullet points: "
        "2-4 points max, each point 1 short line, starting with the act "
        "and section number it comes from, like '- Under BNS Section 303 "
        "(Theft), ...'. No paragraphs, no extra explanation. Do not copy "
        "long passages from the sections. Only say 'I do not know' if the "
        "sections say nothing at all about the question. Answer in plain, "
        f"simple {lang}.\n\n"
        f"Question: {query}\n\n"
        f"Sections:\n{context}\n\n"
        "Answer:"
    )


# --- Local LLM: free, no key, runs on CPU --------------------------------
_LOCAL_MODEL = None
_LOCAL_TOKENIZER = None
_LOCAL_TRIED = False


def _load_local_model():
    """Load the local instruction model once. Returns (model, tokenizer)
    or (None, None) if transformers / torch / the model is unavailable.
    The model is downloaded (~300 MB) on the first run only."""
    global _LOCAL_MODEL, _LOCAL_TOKENIZER, _LOCAL_TRIED
    if _LOCAL_TRIED:
        return _LOCAL_MODEL, _LOCAL_TOKENIZER
    _LOCAL_TRIED = True
    try:
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

        _LOCAL_TOKENIZER = AutoTokenizer.from_pretrained(LOCAL_MODEL)
        _LOCAL_MODEL = AutoModelForSeq2SeqLM.from_pretrained(LOCAL_MODEL)
    except Exception as exc:
        print(f"[answer] Local LLM unavailable ({LOCAL_MODEL}): {exc}")
        _LOCAL_MODEL = None
        _LOCAL_TOKENIZER = None
    return _LOCAL_MODEL, _LOCAL_TOKENIZER


def _local_llm_answer(query, sections, language):
    """Answer with the local model, RAG-constrained to `sections`.

    Returns the answer string, or None if the model is unavailable,
    generation fails, or (for Kannada) the model did not actually
    answer in Kannada — in all those cases the caller falls back to
    the template, so the user still gets an answer.
    """
    model, tokenizer = _load_local_model()
    if model is None or tokenizer is None:
        return None
    try:
        prompt = _rag_prompt(query, sections, language)
        inputs = tokenizer(prompt, return_tensors="pt",
                           truncation=True, max_length=1024)
        outputs = model.generate(**inputs, max_new_tokens=180,
                                 do_sample=False)
        text = tokenizer.decode(outputs[0], skip_special_tokens=True).strip()
        if not text:
            return None
        # A Kannada answer must actually be in Kannada script; the
        # small model often answers in English instead — then the
        # template (which is reliably Kannada) is the better answer.
        if language == "kn" and not _is_kannada(text):
            return None
        return text
    except Exception as exc:
        print(f"[answer] Local LLM generation failed: {exc}")
        return None


def _best_sentences(text, query, n=2):
    """Pick the n sentences of a section text that best match the query.

    Sentences are scored by how many (stemmed) query words they contain,
    so the answer shows the punishment / right / remedy the user asked
    about, not just the section's first sentence. Original order kept.
    """
    from corpus import clean_text

    query_words = set(clean_text(query))
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
    # V4: skip fragments that start with a lowercase word (e.g. "of the
    # value of such defective goods...") — they are mid-sentence pieces
    # of long sections like CPA-39 and read badly as a 1-line answer.
    _good = [s for s in sentences if s and (s[0].isupper() or s[0].isdigit() or s[0] == "(")]
    if _good:
        sentences = _good
    if len(sentences) <= n:
        return " ".join(sentences)
    scored = []
    for i, sent in enumerate(sentences):
        words = set(clean_text(sent))
        scored.append((len(query_words & words), i, sent))
    # Top n by overlap, then back into original order.
    top = sorted(scored, reverse=True)[:n]
    top = sorted(top, key=lambda t: t[1])
    return " ".join(t[2] for t in top)


def _plain_answer(query, sections, language):
    """V4 SHORT template: bullet points only, 2-4 points max, each 1 line.

    Top 2 cited sections at most, one best sentence each, trimmed to
    ~180 characters so the answer is never a wall of text. The full
    section text stays in the "Cited Sections" box in the UI.
    """
    lines = []
    if language == "kn":
        lines.append("• ನಿಮ್ಮ ಪ್ರಶ್ನೆಗೆ ಸಂಬಂಧಿಸಿದ ಕಾನೂನು:")
        for s in sections[:2]:
            act_kn = _KANNADA_INTRO.get(s["act"], s["act"])
            best = _best_sentences(s["text"], query, n=1)[:180].strip()
            lines.append(f"• {act_kn}, ಸೆಕ್ಷನ್ {s['section']} ({s['title']}): {best}")
        lines.append(_KANNADA_DISCLAIMER)
        return "\n".join(lines)
    for s in sections[:2]:
        act_name = {
            "BNS": "BNS",
            "BNSS": "BNSS",
            "CPA": "Consumer Protection Act, 2019",
        }.get(s["act"], s["act"])
        best = _best_sentences(s["text"], query, n=1)[:180].strip()
        lines.append(f"• Under {act_name}, Section {s['section']} ({s['title']}): {best}")
    lines.append(DISCLAIMER)
    return "\n".join(lines)


def _to_bullets(text, max_points=4):
    """Force any LLM answer into the V4 short bullet format.

    Keeps up to `max_points` sentences, one per bullet line, each
    trimmed to ~180 characters. Already-bulleted text is kept as-is
    (trimmed to the same limits).
    """
    if not text:
        return text
    lines = [ln.strip() for ln in text.strip().splitlines() if ln.strip()]
    if lines and all(ln.startswith(("•", "-", "*")) for ln in lines):
        kept = [ln[:200] for ln in lines[:max_points]]
        return "\n".join(kept)
    flat = " ".join(lines)
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", flat) if s.strip()]
    kept = [f"• {s[:180].strip()}" for s in sents[:max_points]]
    return "\n".join(kept) if kept else text


def generate_answer(query, language="en", gemini_key=None, ai_mode=None):
    """Answer a question with RAG.

    Returns a dict: {"answer": str, "citations": [sections],
                     "refused": bool, "top_score": float,
                     "ai_mode": str, "scores": [top-5 {id, score}]}
    * language "kn", or a query in Kannada script, -> Kannada answer.
      Input may be English or Kannada either way — retrieval uses the
      Kannada keyword map, and the answer language follows `language`.
    * If the best retrieved score is below THRESHOLD, the answer is
      the exact REFUSAL text and citations is [].
    * `gemini_key`: a key the user pasted in Settings (sent per
      request, never stored on the server). `ai_mode`: override the
      configured AI_MODE for this one call ("auto" resolves to Gemini
      when a key is available, else template).
    """
    if language == "kn" or _is_kannada(query):
        language = "kn"
    else:
        language = "en"

    # --- V4 STRICT guardrail: silly / off-topic / unknown -> ONLY "I don't know"
    # No cited sections, no retrieval scores/graph, no guessed section,
    # no disclaimer — just the two/three words, in the answer language.
    _OFF_TOPIC = ("weather", "cricket", "football", "movie", "film", "song",
                  "music", "recipe", "cooking", "joke", "horoscope", "astrology",
                  "stock", "bitcoin", "cricket score", "match score")
    _LEGAL_WORDS = ("bns", "bnss", "cpa", "theft", "murder", "arrest", "police",
                    "consumer", "defect", "cheat", "court", "law", "section",
                    "punish", "right", "complaint", "robbery", "kidnap",
                    "defamation", "rape", "assault", "bail", "warrant", "fraud",
                    "dowry", "snatch", "stolen", "steal", "kill", "hurt")
    _qlow = query.lower()
    _off_topic = (any(w in _qlow for w in _OFF_TOPIC)
                  and not any(w in _qlow for w in _LEGAL_WORDS))

    results = search(query, top_k=5)
    top_score = results[0]["score"] if results else 0.0
    # V4: on refusal, scores are NOT returned either (no graph to show).
    if _off_topic or not results or top_score < THRESHOLD:
        return {
            "answer": IDK_KN if language == "kn" else IDK_EN,
            "citations": [],
            "refused": True,
            "top_score": round(top_score, 4),
            "ai_mode": "refused",
            "scores": [],
        }
    scores = [{"id": r["id"], "title": r["title"], "score": r["score"]}
              for r in results]

    # Use the top 3 sections for the answer (all of them are cited).
    cited = results[:3]

    # --- Resolve the mode for this call ----------------------------------
    mode = (ai_mode or AI_MODE or "auto").lower()
    if mode not in ("auto", "gemini", "local", "openai", "template"):
        mode = "auto"
    key = _gemini_key(gemini_key)
    if mode == "auto":
        mode = "gemini" if key else "template"

    # --- RAG: answer according to the mode, template as the fallback ----
    # "gemini": free Gemini API (needs a key). "openai": needs
    # OPENAI_API_KEY. "local": free local model (no key). "template":
    # skip the model entirely. Any model failure falls back to the
    # template, so the user always gets an answer.
    answer = None
    used = "template"
    if mode == "gemini":
        answer = _gemini_answer(query, cited, language, key)
        used = "gemini" if answer else "template"
    elif mode == "openai":
        answer = _llm_answer(query, cited, language)
        used = "openai" if answer else "template"
    elif mode == "local":
        answer = _local_llm_answer(query, cited, language)
        used = "local" if answer else "template"
    if answer is None:
        answer = _plain_answer(query, cited, language)
        used = "template"
    else:
        # V4: every LLM answer is forced into short bullet points.
        answer = _to_bullets(answer)
        if language == "en" and DISCLAIMER not in answer:
            answer = answer.rstrip() + "\n" + DISCLAIMER
        elif language == "kn" and _KANNADA_DISCLAIMER not in answer:
            answer = answer.rstrip() + "\n" + _KANNADA_DISCLAIMER

    return {
        "answer": answer,
        "citations": cited,
        "refused": False,
        "top_score": round(top_score, 4),
        "ai_mode": used,
        "scores": scores,
    }


# --- Quick demo:  python answer.py "What is the punishment for theft?" ---
if __name__ == "__main__":
    import sys

    q = sys.argv[1] if len(sys.argv) > 1 else "What is the punishment for theft?"
    out = generate_answer(q)
    print(f"Query: {q}\nTop score: {out['top_score']}  Refused: {out['refused']}  "
          f"AI mode: {out.get('ai_mode')}\n")
    print(out["answer"])
    print("\nCitations:", [(c["id"], c["score"]) for c in out["citations"]])
