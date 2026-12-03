"""
uploads.py — Version 3: file uploads (Member 5)
----------------------------------------------
Two upload types, both parsed on the user's own machine only:

  a) Judgment upload (PDF or TXT) -> plain text, for the summariser.
  b) Act upload (PDF or TXT) -> split into sections and appended to
     the JSON corpus (data/<act>_sections.json), then the search
     index is rebuilt. The new sections get source = uploaded filename.

Limits: max 10 MB per file. A warning in the UI tells users not to
upload private or confidential documents.
"""

import json
import os
import re

from corpus import DATA_DIR, load_corpus

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB

# Which JSON file each act lives in. "Other" goes in its own file.
ACT_FILES = {
    "BNS": "bns_sections.json",
    "BNSS": "bnss_sections.json",
    "CPA": "cpa_sections.json",
    "OTHER": "other_sections.json",
}


def extract_text(file_bytes, filename):
    """Extract plain text from uploaded PDF or TXT bytes."""
    name = (filename or "").lower()
    if name.endswith(".pdf"):
        from pypdf import PdfReader
        import io

        reader = PdfReader(io.BytesIO(file_bytes))
        parts = []
        for page in reader.pages:
            parts.append(page.extract_text() or "")
        return "\n".join(parts)
    if name.endswith(".txt"):
        return file_bytes.decode("utf-8", errors="replace")
    raise ValueError("Only .pdf and .txt files are supported.")


def parse_sections(text, act, source):
    """Split act text into sections.

    Accepts the two layouts real acts use:
      "12. Theft" / "12 — Theft" at the start of a line, or
      "Section 12. Theft" at the start of a line.
    Returns a list of {"act", "section", "title", "text", "source"}.
    Raises ValueError if fewer than 2 sections are found, so a
    random document cannot be added as "law" by accident.
    """
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # Headings: optional "Section", a number, a separator, a short title.
    pattern = re.compile(
        r"(?m)^\s*(?:Section\s+)?(\d{1,3}[A-Z]?)\s*[.\-–—]\s+"
        r"([^\n]{2,90})\s*$"
    )
    matches = list(pattern.finditer(text))
    # Drop matches whose "title" looks like body text (long sentence).
    matches = [m for m in matches if not m.group(2).strip().endswith((".", ","))]
    if len(matches) < 2:
        raise ValueError(
            f"Only {len(matches)} section heading(s) found — could not "
            "split this file into sections. It must use headings like "
            "'12. Theft' or 'Section 12. Theft' on their own lines."
        )
    sections = []
    for i, m in enumerate(matches):
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[start:end].strip()
        # The heading line itself is the title; body is the section text.
        # Strip page headers/footers that repeat (e.g. Gazette numbers).
        body = re.sub(r"(?m)^\s*CG-DL-[^\n]*$", "", body).strip()
        if len(body) < 20:
            continue
        sections.append({
            "act": act,
            "section": m.group(1).strip(),
            "title": m.group(2).strip(),
            "text": body,
            "source": source,
        })
    if len(sections) < 2:
        raise ValueError("Only %d usable section(s) found in this file."
                         % len(sections))
    return sections


def add_sections_to_corpus(new_sections, act):
    """Append new sections to the act's JSON file, skipping duplicates.

    Returns (added_count, skipped_count). The caller must rebuild the
    search index afterwards (retrieval.reload_index()).
    """
    filename = ACT_FILES.get(act, ACT_FILES["OTHER"])
    path = os.path.join(DATA_DIR, filename)
    existing = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            existing = json.load(f)
    seen = {(e.get("act"), str(e.get("section"))) for e in existing}
    added = skipped = 0
    for sec in new_sections:
        key = (sec["act"], str(sec["section"]))
        if key in seen:
            skipped += 1
            continue
        seen.add(key)
        existing.append(sec)
        added += 1
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(existing, f, ensure_ascii=False, indent=2)
    return added, skipped


def corpus_size():
    """Current number of sections in the corpus (for the UI)."""
    return len(load_corpus())
