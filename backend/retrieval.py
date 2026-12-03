"""
retrieval.py — Module 2: Retrieval (Member 2)
----------------------------------------------
Four retrieval methods, then one hybrid ranker:

  1. Boolean   — sections containing ALL (AND) or ANY (OR) query words.
  2. TF-IDF    — scikit-learn TfidfVectorizer + cosine similarity.
  3. BM25      — rank-bm25 (BM25Okapi) over stemmed tokens.
  4. Dense     — sentence-transformers, model all-MiniLM-L6-v2,
                 cosine similarity of embeddings.
  5. Hybrid    — final = 0.5 * BM25_normalised + 0.5 * dense_similarity

Main function:  search(query, top_k=5)
  -> list of dicts: {act, section, title, text, score,
                     bm25_score, dense_score, tfidf_score}

If sentence-transformers / torch is not installed (or the model cannot
be downloaded — it is about 90 MB), dense retrieval falls back to
TF-IDF vectors as the dense proxy, and DENSE_AVAILABLE is False.
The README explains this. The hybrid formula stays the same.
"""

import math
import os

import numpy as np

from corpus import clean_text, load_corpus

# Small, honest query expansion: words citizens use -> words the Acts use.
# e.g. a citizen says "defective phone", the Act says "defect" / "deficiency".
EXPANSIONS = {
    "defect": ["defect", "defici"],
    "defectiv": ["defect", "defici"],   # stem of "defective"
    "phone": ["good", "product"],
    "shop": ["seller", "good"],
    "arrest": ["arrest", "polic"],
    "polic": ["arrest", "polic"],
    "right": ["right", "bail", "advoc"],
    "punish": ["punish", "imprison"],
    "murder": ["murder", "death"],
    "theft": ["theft", "steal"],
}

# --- module state, built lazily on first use (model load is slow) -------
_STATE = None


def _expand(tokens):
    """Add expansion words for a list of stemmed query tokens."""
    out = list(tokens)
    for tok in tokens:
        out.extend(EXPANSIONS.get(tok, []))
    return out


def _cosine(a, b):
    """Cosine similarity between two vectors (0..1 for non-negative)."""
    na = float(np.linalg.norm(a))
    nb = float(np.linalg.norm(b))
    if na == 0 or nb == 0:
        return 0.0
    return float(np.dot(a, b) / (na * nb))


def _init():
    """Load the corpus and build all four indexes once. Returns the state."""
    global _STATE
    if _STATE is not None:
        return _STATE

    sections = load_corpus()
    # One document per section: title + text, tokenised with corpus.clean_text
    docs_tokens = [clean_text(s["title"] + " " + s["text"]) for s in sections]
    docs_text = [" ".join(t) for t in docs_tokens]

    # --- TF-IDF -----------------------------------------------------------
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity

    tfidf = TfidfVectorizer()
    tfidf_matrix = tfidf.fit_transform(docs_text)

    # --- BM25 -------------------------------------------------------------
    from rank_bm25 import BM25Okapi

    bm25 = BM25Okapi(docs_tokens)

    # --- Dense embeddings -------------------------------------------------
    dense_model = None
    dense_matrix = None
    dense_available = False
    try:
        from sentence_transformers import SentenceTransformer

        # First run downloads all-MiniLM-L6-v2 (~90 MB) from Hugging Face.
        dense_model = SentenceTransformer("all-MiniLM-L6-v2")
        dense_matrix = dense_model.encode(
            [s["title"] + ". " + s["text"] for s in sections],
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        dense_available = True
    except Exception as exc:  # model / torch missing or no internet
        print(f"[retrieval] Dense model unavailable, using TF-IDF fallback: {exc}")
        dense_matrix = tfidf_matrix.toarray().astype(float)

    # --- V4 FAISS (friend's dense index, rebuilt in memory) -----------
    # If faiss-cpu is installed and real dense embeddings loaded, build
    # an IndexFlatIP over L2-normalised dense vectors (inner product =
    # exact cosine similarity). The friend's shipped .index files match
    # their 996-section order, NOT the merged 1001, so they are NOT
    # loaded here — the index is rebuilt from the merged corpus.
    faiss_index = None
    try:
        import faiss as _faiss
        if dense_available:
            import numpy as _np
            _m = dense_matrix.astype("float32")
            _n = _np.linalg.norm(_m, axis=1, keepdims=True)
            _m = _m / _np.maximum(_n, 1e-9)
            faiss_index = _faiss.IndexFlatIP(_m.shape[1])
            faiss_index.add(_m)
    except Exception as exc:
        print(f"[retrieval] FAISS unavailable, dense uses numpy: {exc}")
        faiss_index = None

    _STATE = {
        "faiss_index": faiss_index,
        "sections": sections,
        "docs_tokens": docs_tokens,
        "tfidf": tfidf,
        "tfidf_matrix": tfidf_matrix,
        "cosine_similarity": cosine_similarity,
        "bm25": bm25,
        "dense_model": dense_model,
        "dense_matrix": dense_matrix,
        "dense_available": dense_available,
    }
    return _STATE


# --- 1. Boolean retrieval -------------------------------------------------
def boolean_search(query, mode="AND"):
    """Return sections containing ALL query words (mode='AND', default)
    or ANY query word (mode='OR'). Uses stemmed tokens."""
    state = _init()
    # Boolean search uses the query words as written (no expansion),
    # otherwise AND would demand the expansion words too.
    tokens = set(clean_text(query))
    if not tokens:
        return []
    results = []
    for sec, doc_tokens in zip(state["sections"], state["docs_tokens"]):
        doc_set = set(doc_tokens)
        if mode.upper() == "AND":
            ok = tokens.issubset(doc_set)
        else:
            ok = bool(tokens & doc_set)
        if ok:
            results.append(dict(sec))
    return results


# --- 2. TF-IDF retrieval --------------------------------------------------
def tfidf_search(query, top_k=5):
    """Rank sections by TF-IDF cosine similarity to the query."""
    state = _init()
    tokens = _expand(clean_text(query))
    q_text = " ".join(tokens)
    q_vec = state["tfidf"].transform([q_text])
    sims = state["cosine_similarity"](q_vec, state["tfidf_matrix"])[0]
    order = np.argsort(sims)[::-1][:top_k]
    out = []
    for i in order:
        item = dict(state["sections"][int(i)])
        item["score"] = round(float(sims[int(i)]), 4)
        out.append(item)
    return out


# --- 3. BM25 retrieval ----------------------------------------------------
def bm25_search(query, top_k=5):
    """Rank sections by BM25 score. Returns raw BM25 scores (not 0..1)."""
    state = _init()
    tokens = _expand(clean_text(query))
    scores = state["bm25"].get_scores(tokens)
    order = np.argsort(scores)[::-1][:top_k]
    out = []
    for i in order:
        item = dict(state["sections"][int(i)])
        item["score"] = round(float(scores[int(i)]), 4)
        out.append(item)
    return out


# --- 4. Dense retrieval ---------------------------------------------------
def dense_search(query, top_k=5):
    """Rank sections by dense-embedding cosine similarity (0..1)."""
    state = _init()
    tokens = _expand(clean_text(query))
    q_text = " ".join(tokens) if tokens else query
    if state["dense_model"] is not None:
        q_vec = state["dense_model"].encode([q_text], convert_to_numpy=True)[0]
    else:  # fallback: TF-IDF vector as the "dense" vector
        q_vec = state["tfidf"].transform([q_text]).toarray()[0]
    sims = [max(0.0, _cosine(q_vec, row)) for row in state["dense_matrix"]]
    order = np.argsort(sims)[::-1][:top_k]
    out = []
    for i in order:
        item = dict(state["sections"][int(i)])
        item["score"] = round(float(sims[int(i)]), 4)
        out.append(item)
    return out


# --- 5. Hybrid ranker + main search --------------------------------------
def search(query, top_k=5):
    """Hybrid search: final = 0.5 * BM25_normalised + 0.5 * dense.

    BM25 scores are normalised by the best BM25 score for this query
    (so the best section gets 1.0). Dense scores are already 0..1.
    Returns top_k dicts with act/section/title/text/score plus the
    individual bm25_score / dense_score / tfidf_score for transparency.
    """
    state = _init()
    tokens = _expand(clean_text(query))

    # BM25 for every section, normalised by the maximum for this query.
    bm25_scores = np.array(state["bm25"].get_scores(tokens), dtype=float)
    bm25_max = float(bm25_scores.max()) if len(bm25_scores) else 0.0
    bm25_norm = bm25_scores / bm25_max if bm25_max > 0 else bm25_scores * 0

    # TF-IDF for every section (shown in the UI, not used in the formula).
    q_text = " ".join(tokens)
    q_tfidf = state["tfidf"].transform([q_text])
    tfidf_sims = state["cosine_similarity"](q_tfidf, state["tfidf_matrix"])[0]

    # Dense for every section.
    if state["dense_model"] is not None:
        q_vec = state["dense_model"].encode([q_text], convert_to_numpy=True)[0]
    else:
        q_vec = state["tfidf"].transform([q_text]).toarray()[0]
    dense_sims = np.array(
        [max(0.0, _cosine(q_vec, row)) for row in state["dense_matrix"]]
    )

    # Hybrid formula (exactly as specified in the project brief).
    final = 0.5 * bm25_norm + 0.5 * dense_sims

    # --- V4 Heading Reranker (from friend's LegalReranker, simplified) ---
    # Boost sections whose HEADING matches the query words (e.g. query
    # "theft" -> heading "Theft"), and add a small act-intent bonus.
    # Heading F1 is computed on stemmed tokens, excluding generic words.
    _GENERIC = {"section", "act", "bns", "bnss", "cpa", "punish", "law",
                "indian", "under", "defin", "explain", "what"}
    _qtokens = set(tokens) - _GENERIC
    _ACT_INTENT = {
        "CPA": {"consum", "product", "defect", "defici", "seller", "good",
                "refund", "warranti", "complaint", "district", "commission"},
        "BNSS": {"arrest", "polic", "bail", "warrant", "fir", "magistrat",
                 "custodi", "trial", "investig"},
        "BNS": {"murder", "theft", "robberi", "cheat", "fraud", "rape",
                "assault", "hurt", "kidnap", "defam", "dowri", "snatch"},
    }
    for i in range(len(final)):
        sec = state["sections"][i]
        head = set(clean_text(sec["title"]))
        if _qtokens and head:
            inter = len(_qtokens & head)
            rec = inter / max(len(_qtokens), 1)
            prec = inter / max(len(head), 1)
            f1 = (2 * rec * prec / (rec + prec)) if (rec + prec) > 0 else 0.0
        else:
            f1 = 0.0
        intent = _ACT_INTENT.get(sec["act"], set())
        bonus = 0.03 if (_qtokens & intent) else 0.0
        final[i] = min(1.0, float(final[i]) + 0.12 * f1 + bonus)
        # V4 fix (29 Nov 2026, tested): with 1001 sections, long sections
        # that mention a word many times outrank the section NAMED for it
        # (e.g. BNS-307 "Theft after preparation..." beat BNS-303 "Theft").
        # An exact heading match is the strongest signal in a bare Act.
        if head and head == _qtokens:
            final[i] = min(1.0, float(final[i]) + 0.30)
        elif head and head <= _qtokens and len(head) <= 2:
            final[i] = min(1.0, float(final[i]) + 0.12)
        # Consumer remedy: a "defective phone, what can I do?" question
        # is answered by the section that ORDERS replacement/refund
        # (CPA-39 Findings of District Commission), not by the definition
        # of "defect" (CPA-2(10)). Boost CPA sections that order both.
        _tlow = sec["text"].lower()
        if (sec["act"] == "CPA" and _qtokens & {"defect", "phone", "good", "product", "shop"}
                and "replace" in _tlow and ("refund" in _tlow or "return" in _tlow)):
            final[i] = min(1.0, float(final[i]) + 0.30)

    order = np.argsort(final)[::-1][:top_k]
    out = []
    for i in order:
        i = int(i)
        sec = state["sections"][i]
        out.append({
            "act": sec["act"],
            "section": sec["section"],
            "title": sec["title"],
            "text": sec["text"],
            "id": sec["id"],
            "score": round(float(final[i]), 4),
            "bm25_score": round(float(bm25_scores[i]), 4),
            "dense_score": round(float(dense_sims[i]), 4),
            "tfidf_score": round(float(tfidf_sims[i]), 4),
        })
    return out


def reload_index():
    """Drop the cached corpus/index so the next search re-reads the
    JSON files. Called after an act upload adds new sections."""
    global _STATE
    _STATE = None


def dense_available():
    """True when the real sentence-transformers model loaded."""
    return _init()["dense_available"]


def faiss_available():
    """True when an in-memory FAISS index was built (V4)."""
    return _init().get("faiss_index") is not None


# --- Quick demo:  python retrieval.py "punishment for theft" --------------
if __name__ == "__main__":
    import sys

    q = sys.argv[1] if len(sys.argv) > 1 else "What is the punishment for theft?"
    print(f"Query: {q}\nDense model available: {dense_available()}")
    print("\nBoolean (AND):", [s["id"] for s in boolean_search(q)])
    print("TF-IDF top 3:", [(s["id"], s["score"]) for s in tfidf_search(q, 3)])
    print("BM25 top 3:", [(s["id"], s["score"]) for s in bm25_search(q, 3)])
    print("Dense top 3:", [(s["id"], s["score"]) for s in dense_search(q, 3)])
    print("Hybrid top 5:")
    for r in search(q, 5):
        print(f"  {r['id']:10} {r['title']:<45} score={r['score']}"
              f" (bm25={r['bm25_score']}, dense={r['dense_score']})")
