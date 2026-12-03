"""
corpus.py — Module 1: Corpus and Index (Member 1)
--------------------------------------------------
What it does:
  * Loads the V4 merged corpus — 1001 sections (358 BNS + 531 BNSS + 112 CPA 2019) from data/*.json
  * Cleans the text: lowercase, remove punctuation, remove stop-words,
    apply Porter stemming (NLTK).
  * Builds an inverted index:  word (stem) -> list of section IDs,
    e.g. "theft" -> ["BNS-303", "BNS-304"]

The section texts are the VERBATIM bare-act texts from the Gazette of
India (BNS Act 45 of 2023, BNSS Act 46 of 2023, CPA Act 35 of 2019).
V4 merged corpus: 996 sections from the friend's full extraction +
Deepak's 60 curated sections (55 overlapped, Deepak's text wins on
conflict; 5 extra CPA sections) = 1001 sections total. Check India
Code before relying on any section in real life.
"""

import json
import os
import re

# Folder that holds this file, so the paths work no matter where
# you run the app from.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")

# English stop-words (a small built-in list, so no NLTK download is needed).
STOP_WORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "of", "to", "in", "on", "for", "with", "by", "at", "from", "as",
    "and", "or", "but", "if", "then", "than", "that", "this", "these",
    "those", "it", "its", "he", "she", "they", "them", "his", "her",
    "their", "we", "you", "i", "me", "my", "our", "your", "who", "whom",
    "which", "what", "when", "where", "why", "how", "can", "could",
    "shall", "will", "would", "may", "might", "must", "should", "do",
    "does", "did", "done", "have", "has", "had", "not", "no", "any",
    "all", "each", "every", "both", "such", "into", "under", "over",
    "after", "before", "between", "through", "during", "about", "up",
    "out", "off", "also", "one", "two", "first", "second",
    # Generic words that match almost any legal text and would let a
    # nonsense query ("asdfghjkl random words") score highly.
    "word", "words",
}

try:
    # PorterStemmer needs no downloaded data, so this always works.
    from nltk.stem import PorterStemmer
    _STEMMER = PorterStemmer()
except Exception:  # pragma: no cover - NLTK missing, use a no-op stemmer
    _STEMMER = None


# Kannada -> English keyword map, so a question asked in Kannada
# ("ಕಳ್ಳತನಕ್ಕೆ ಶಿಕ್ಷೆ ಏನು?" = "What is the punishment for theft?")
# still retrieves the right English sections. This is a keyword map,
# not a full translation — a real LLM gives full Kannada answers.
KANNADA_KEYWORDS = {
    "ಕಳ್ಳತನ": "theft", "ಶಿಕ್ಷೆ": "punishment", "ಕೊಲೆ": "murder",
    "ಪೊಲೀಸ್": "police arrest", "ಪೋಲಿಸ್": "police arrest",
    "ಬಂಧನ": "arrest", "ಹಕ್ಕು": "rights", "ದೂರು": "complaint",
    "ಫೋನ್": "phone", "ಅಂಗಡಿ": "shop", "ದೋಷ": "defect",
    "ವಂಚನೆ": "cheating", "ಅತ್ಯಾಚಾರ": "rape", "ಅಪಹರಣ": "kidnapping",
    "ಮಾನಹಾನಿ": "defamation", "ದರೋಡೆ": "robbery",
    "ಗ್ರಾಹಕ": "consumer", "ನ್ಯಾಯಾಲಯ": "court",
}


def clean_text(text):
    """Lowercase, remove punctuation, drop stop-words, stem each word.

    Returns a list of stemmed tokens, e.g.
    clean_text("Theft of a phone") -> ["theft", "phone"]
    """
    # Translate any Kannada keywords to English before tokenising,
    # so Kannada questions match the English corpus.
    for kn_word, en_word in KANNADA_KEYWORDS.items():
        if kn_word in text:
            text = text.replace(kn_word, " " + en_word + " ")
    text = text.lower()
    text = re.sub(r"[^a-z0-9 ]", " ", text)          # keep letters/digits only
    text = re.sub(r"\s+", " ", text).strip()         # collapse extra spaces
    tokens = []
    for word in text.split():
        if word in STOP_WORDS:                       # stop-word removal
            continue
        if _STEMMER is not None:
            word = _STEMMER.stem(word)               # stemming: "taking"->"take"
        tokens.append(word)
    return tokens


def load_corpus():
    """Load all sections from data/bns_sections.json, bnss_sections.json
    and cpa_sections.json. Returns a list of dicts, each with
    act / section / title / text, plus a handy "id" like "BNS-303".
    """
    sections = []
    for filename in ("bns_sections.json", "bnss_sections.json",
                     "cpa_sections.json", "other_sections.json"):
        path = os.path.join(DATA_DIR, filename)
        if not os.path.exists(path):
            continue  # other_sections.json only exists after an act upload
        with open(path, encoding="utf-8") as f:
            for item in json.load(f):
                item = dict(item)  # do not change the loaded JSON in memory
                item["id"] = f"{item['act']}-{item['section']}"
                sections.append(item)
    return sections


def build_index(sections):
    """Build an inverted index from a list of sections.

    Returns a dict:  stemmed word -> sorted list of section IDs.
    Example: index["theft"] == ["BNS-303", "BNS-304"]
    """
    index = {}
    for sec in sections:
        # Index the title + the text, so a word in the title also matches.
        words = set(clean_text(sec["title"] + " " + sec["text"]))
        for word in words:
            index.setdefault(word, []).append(sec["id"])
    # Sort each posting list so the output is stable and easy to read.
    for word in index:
        index[word] = sorted(set(index[word]))
    return index


# --- Quick demo when you run this file directly:  python corpus.py ---
if __name__ == "__main__":
    secs = load_corpus()
    print(f"Loaded {len(secs)} sections.")
    idx = build_index(secs)
    print(f"Index has {len(idx)} unique words.")
    print("theft ->", idx.get("theft"))
    print("arrest ->", idx.get("arrest"))
