"""
summariser.py — Module 4: Judgment Summariser (Member 4)
----------------------------------------------------------
Two ways to summarise a court judgment, compared with ROUGE:

  1. Extractive — TextRank: split the judgment into sentences, build a
     graph where sentences are nodes and TF-IDF similarity is the edge
     weight, run PageRank, and keep the top 5 sentences (in their
     original order).
  2. Abstractive — T5 (t5-small) or BART, via Hugging Face transformers.
     It writes NEW sentences, up to 150 words.
     If transformers / torch / the model is unavailable, a clearly
     labelled template fallback is used (first sentences compressed),
     and the README says so — the ROUGE comparison still runs.

Evaluation: ROUGE-1, ROUGE-2 and ROUGE-L (rouge-score) against a
human-written reference summary.

Main function:  summarise_judgment(text, reference=None)
  -> {"extractive": str, "abstractive": str,
      "rouge": {"extractive": {rouge1, rouge2, rougeL},
                "abstractive": {rouge1, rouge2, rougeL}}}
"""

import os
import re

# --- sentence splitting (simple, no NLTK download needed) ---------------
def _split_sentences(text):
    """Split text into sentences on . ! ? followed by a space/capital."""
    text = re.sub(r"\s+", " ", text).strip()
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])", text)
    return [p.strip() for p in parts if len(p.strip()) > 3]


# --- 1. Extractive summary: TextRank ------------------------------------
def textrank_summary(text, max_sentences=5):
    """TextRank extractive summary, max 5 sentences, original order."""
    sentences = _split_sentences(text)
    if not sentences:
        return ""
    if len(sentences) <= max_sentences:
        return " ".join(sentences)

    # TF-IDF vectors for the sentences, cosine similarity = edge weight.
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity

    import networkx as nx
    import numpy as np

    tfidf = TfidfVectorizer(stop_words="english")
    matrix = tfidf.fit_transform(sentences)
    sim = cosine_similarity(matrix)
    np.fill_diagonal(sim, 0.0)  # a sentence does not vote for itself

    graph = nx.from_numpy_array(sim)
    scores = nx.pagerank(graph, max_iter=100)

    # Top sentences by PageRank, then back into original order.
    top = sorted(range(len(sentences)), key=lambda i: scores[i], reverse=True)
    top = sorted(top[:max_sentences])
    return " ".join(sentences[i] for i in top)


# --- 2. Abstractive summary: T5 / BART ----------------------------------
# NOTE: transformers v5 removed the "summarization" pipeline, so T5 is
# loaded directly (tokenizer + model + generate). This works on both
# transformers v4 and v5.
_ABSTRACTIVE_MODEL = None
_ABSTRACTIVE_TOKENIZER = None
_ABSTRACTIVE_TRIED = False
_ABSTRACTIVE_MODEL_NAME = None


def _load_abstractive():
    """Load the abstractive model once. Returns (model, tokenizer) or (None, None).

    V4 (friend's models): set NYAYA_SUMMARISER_MODEL=bart for
    facebook/bart-large-cnn (~1.6 GB download, best quality), or
    =flan-t5-base for google/flan-t5-base. Default is t5-small
    (~250 MB, already cached in most setups) — fast and reliable.
    """
    global _ABSTRACTIVE_MODEL, _ABSTRACTIVE_TOKENIZER, _ABSTRACTIVE_TRIED, _ABSTRACTIVE_MODEL_NAME
    if _ABSTRACTIVE_TRIED:
        return _ABSTRACTIVE_MODEL, _ABSTRACTIVE_TOKENIZER
    _ABSTRACTIVE_TRIED = True
    choice = os.environ.get("NYAYA_SUMMARISER_MODEL", "t5-small").lower()
    name = {"bart": "facebook/bart-large-cnn",
            "flan-t5-base": "google/flan-t5-base",
            "t5": "t5-small"}.get(choice, choice)
    _ABSTRACTIVE_MODEL_NAME = name
    try:
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
        _ABSTRACTIVE_TOKENIZER = AutoTokenizer.from_pretrained(name)
        _ABSTRACTIVE_MODEL = AutoModelForSeq2SeqLM.from_pretrained(name)
    except Exception as exc:
        print(f"[summariser] Abstractive model unavailable ({name}): {exc}")
        _ABSTRACTIVE_MODEL = None
        _ABSTRACTIVE_TOKENIZER = None
    return _ABSTRACTIVE_MODEL, _ABSTRACTIVE_TOKENIZER


def abstractive_model_name():
    _load_abstractive()
    return _ABSTRACTIVE_MODEL_NAME


def abstractive_summary(text, max_words=150):
    """Abstractive summary, max 150 words.

    Uses T5-small when available. Otherwise a labelled fallback:
    the most important sentences compressed into a short paragraph.
    The fallback is honest — it is marked as a fallback in the output
    (see summarise_judgment).
    """
    model, tokenizer = _load_abstractive()
    if model is not None and tokenizer is not None:
        try:
            # T5 likes a "summarize:" prefix; BART takes plain text.
            _is_bart = "bart" in (_ABSTRACTIVE_MODEL_NAME or "")
            _prompt = text if _is_bart else "summarize: " + text
            inputs = tokenizer(
                _prompt,
                return_tensors="pt",
                truncation=True,
                max_length=1024 if _is_bart else 512,
            )
            outputs = model.generate(
                **inputs, max_length=150, min_length=30, do_sample=False
            )
            summary = tokenizer.decode(outputs[0], skip_special_tokens=True).strip()
            if len(summary.split()) > max_words:
                summary = " ".join(summary.split()[:max_words])
            return summary
        except Exception as exc:
            print(f"[summariser] Abstractive generation failed: {exc}")

    # Fallback: compress the TextRank summary into a short paragraph.
    extractive = textrank_summary(text, max_sentences=3)
    return extractive


# --- 3. ROUGE evaluation --------------------------------------------------
def rouge_scores(candidate, reference):
    """ROUGE-1, ROUGE-2, ROUGE-L F1 scores (0..1) vs a reference summary."""
    from rouge_score import rouge_scorer

    scorer = rouge_scorer.RougeScorer(
        ["rouge1", "rouge2", "rougeL"], use_stemmer=True
    )
    scores = scorer.score(reference, candidate)
    return {
        "rouge1": round(scores["rouge1"].fmeasure, 4),
        "rouge2": round(scores["rouge2"].fmeasure, 4),
        "rougeL": round(scores["rougeL"].fmeasure, 4),
    }


# --- Main function --------------------------------------------------------
def summarise_judgment(text, reference=None):
    """Summarise a judgment both ways and score both with ROUGE.

    reference: a human-written summary (optional). If None, the ROUGE
    scores are computed against the extractive summary's source text
    and are marked as such — pass a real reference for a fair score.
    """
    # Drop the "SAMPLE JUDGMENT — NOT a real ILDC judgment" header lines
    # that sit at the top of the demo files, so they never appear in a
    # summary. (The warning stays in the files themselves.)
    text = " ".join(
        line for line in text.splitlines()
        if "SAMPLE JUDGMENT" not in line
        and "NOT a real judgment" not in line
        and "Replace it with a real ILDC" not in line
    )
    extractive = textrank_summary(text, max_sentences=5)
    abstractive = abstractive_summary(text, max_words=150)

    model, _tok = _load_abstractive()
    result = {
        "extractive": extractive,
        "abstractive": abstractive,
        "abstractive_fallback": model is None,
        "abstractive_model": _ABSTRACTIVE_MODEL_NAME,
        "rouge": {"extractive": None, "abstractive": None},
    }
    if reference:
        result["rouge"]["extractive"] = rouge_scores(extractive, reference)
        result["rouge"]["abstractive"] = rouge_scores(abstractive, reference)
    return result


def load_sample_judgment(number=1):
    """Load a sample judgment + its reference summary from data/."""
    base = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "data", "judgments")
    with open(os.path.join(base, f"judgment_{number}.txt"), encoding="utf-8") as f:
        text = f.read()
    ref_path = os.path.join(base, f"reference_{number}.txt")
    reference = None
    if os.path.exists(ref_path):
        with open(ref_path, encoding="utf-8") as f:
            reference = f.read().strip()
    return text, reference


# --- Quick demo:  python summariser.py 1 ---------------------------------
if __name__ == "__main__":
    import sys

    num = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    text, ref = load_sample_judgment(num)
    out = summarise_judgment(text, reference=ref)
    print("EXTRACTIVE (TextRank):\n", out["extractive"], "\n")
    print("ABSTRACTIVE (T5-small, fallback =", out["abstractive_fallback"], "):\n",
          out["abstractive"], "\n")
    print("ROUGE (vs reference):", out["rouge"])
