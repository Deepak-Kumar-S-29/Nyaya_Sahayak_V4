"""
history.py — Version 3: Q&A history (Member 5)
----------------------------------------------
Stores every answered question in a LOCAL JSON file only:
    data/history.json   (created on first use, never uploaded anywhere)

Each entry: {"id", "timestamp", "question", "answer", "citations",
             "top_score", "language", "ai_mode", "refused"}

API used by app.py:
    add_entry(...) -> entry dict
    list_entries() -> list (newest first)
    delete_entry(entry_id) -> True/False
    clear_all() -> number deleted
"""

import json
import os
import sqlite3
import threading
import uuid
from datetime import datetime, timezone

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
HISTORY_PATH = os.path.join(BASE_DIR, "data", "history.json")

_LOCK = threading.Lock()
MAX_ENTRIES = 200  # keep the file small; oldest entries drop off


def _load():
    if not os.path.exists(HISTORY_PATH):
        return []
    try:
        with open(HISTORY_PATH, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except Exception:
        return []


# --- V4 SQLite mirror (friend's storage) -------------------------------
# Every entry is also written to data/nyaya_sahayak.db (same folder as
# history.json). JSON stays the primary store; SQLite is a mirror so
# the Evaluation / Acts pages and any SQL demo can query history.
# A SQLite failure must never break the JSON history.
def _sqlite_path():
    return os.path.join(BASE_DIR, "data", "nyaya_sahayak.db")


def _sqlite_exec(sql, params=()):
    try:
        os.makedirs(os.path.dirname(_sqlite_path()), exist_ok=True)
        conn = sqlite3.connect(_sqlite_path())
        try:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS history ("
                "id TEXT PRIMARY KEY, timestamp TEXT, question TEXT, "
                "answer TEXT, citations TEXT, top_score REAL, "
                "language TEXT, ai_mode TEXT, refused INTEGER)")
            conn.execute(sql, params)
            conn.commit()
        finally:
            conn.close()
    except Exception as exc:
        print(f"[history] SQLite mirror skipped: {exc}")


def _save(entries):
    os.makedirs(os.path.dirname(HISTORY_PATH), exist_ok=True)
    tmp = HISTORY_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(entries, f, ensure_ascii=False, indent=2)
    os.replace(tmp, HISTORY_PATH)


def add_entry(question, answer, citations, top_score, language, ai_mode,
              refused=False):
    """Add one Q&A to history. Returns the stored entry."""
    entry = {
        "id": uuid.uuid4().hex[:12],
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "question": question,
        "answer": answer,
        "citations": [c.get("id", f"{c.get('act')}-{c.get('section')}")
                      for c in (citations or [])],
        "top_score": top_score,
        "language": language,
        "ai_mode": ai_mode,
        "refused": bool(refused),
    }
    with _LOCK:
        entries = _load()
        entries.append(entry)
        entries = entries[-MAX_ENTRIES:]
        _save(entries)
    _sqlite_exec(
        "INSERT OR REPLACE INTO history VALUES (?,?,?,?,?,?,?,?,?)",
        (entry["id"], entry["timestamp"], entry["question"],
         entry["answer"], ",".join(entry["citations"]),
         entry["top_score"], entry["language"], entry["ai_mode"],
         1 if entry["refused"] else 0))
    return entry


def list_entries():
    """All entries, newest first."""
    with _LOCK:
        return list(reversed(_load()))


def delete_entry(entry_id):
    """Delete one entry by id. Returns True if something was deleted."""
    with _LOCK:
        entries = _load()
        kept = [e for e in entries if e.get("id") != entry_id]
        if len(kept) == len(entries):
            return False
        _save(kept)
    _sqlite_exec("DELETE FROM history WHERE id=?", (entry_id,))
    return True


def clear_all():
    """Delete all history. Returns the number of entries removed."""
    with _LOCK:
        entries = _load()
        _save([])
    _sqlite_exec("DELETE FROM history")
    return len(entries)
