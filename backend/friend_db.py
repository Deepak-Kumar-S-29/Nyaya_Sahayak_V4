"""SQLite persistence layer for conversations, chat turns, judgment summaries, and metadata."""

from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

from backend.config import settings


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Database:
    """Lightweight thread-safe SQLite repository for Nyaya Sahayak."""

    def __init__(self, db_path: Optional[str | Path] = None) -> None:
        self.db_path = Path(db_path or settings.DATABASE_PATH)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    language TEXT NOT NULL DEFAULT 'en',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
                    content TEXT NOT NULL,
                    language TEXT NOT NULL DEFAULT 'en',
                    metadata_json TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_messages_conversation
                    ON messages(conversation_id, created_at);

                CREATE TABLE IF NOT EXISTS judgment_summaries (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    source_preview TEXT NOT NULL,
                    textrank_json TEXT NOT NULL,
                    abstractive_json TEXT NOT NULL,
                    rouge_json TEXT,
                    created_at TEXT NOT NULL
                );
                """
            )

    def create_conversation(self, title: str = "New Legal Consultation", language: str = "en") -> Dict[str, Any]:
        conv_id = str(uuid.uuid4())
        now = _utc_now()
        clean_title = (title.strip()[:90] or "New Legal Consultation")
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO conversations (id, title, language, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                (conv_id, clean_title, language, now, now),
            )
        return {
            "id": conv_id,
            "title": clean_title,
            "language": language,
            "created_at": now,
            "updated_at": now,
            "message_count": 0,
        }

    def list_conversations(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT c.id, c.title, c.language, c.created_at, c.updated_at,
                       COUNT(m.id) AS message_count
                FROM conversations c
                LEFT JOIN messages m ON m.conversation_id = c.id
                GROUP BY c.id
                ORDER BY c.updated_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def get_conversation(self, conversation_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            conv = conn.execute(
                "SELECT id, title, language, created_at, updated_at FROM conversations WHERE id = ?",
                (conversation_id,),
            ).fetchone()
            if conv is None:
                return None
            msgs = conn.execute(
                """
                SELECT id, conversation_id, role, content, language, metadata_json, created_at
                FROM messages
                WHERE conversation_id = ?
                ORDER BY created_at ASC
                """,
                (conversation_id,),
            ).fetchall()

        parsed_msgs: List[Dict[str, Any]] = []
        for m in msgs:
            meta = json.loads(m["metadata_json"]) if m["metadata_json"] else {}
            parsed_msgs.append(
                {
                    "id": m["id"],
                    "conversation_id": m["conversation_id"],
                    "role": m["role"],
                    "content": m["content"],
                    "language": m["language"],
                    "metadata": meta,
                    "created_at": m["created_at"],
                }
            )

        return {
            **dict(conv),
            "messages": parsed_msgs,
        }

    def add_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        language: str = "en",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        msg_id = str(uuid.uuid4())
        now = _utc_now()
        meta_str = json.dumps(metadata or {}, ensure_ascii=False)
        with self._connect() as conn:
            # Ensure conversation exists
            exists = conn.execute(
                "SELECT id, title FROM conversations WHERE id = ?", (conversation_id,)
            ).fetchone()
            if exists is None:
                conn.execute(
                    "INSERT INTO conversations (id, title, language, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                    (conversation_id, content[:75].strip() or "Legal Query", language, now, now),
                )
            else:
                # Update default placeholder title on first user message
                if role == "user" and exists["title"] == "New Legal Consultation":
                    new_title = content.strip()[:75]
                    conn.execute(
                        "UPDATE conversations SET title = ?, language = ?, updated_at = ? WHERE id = ?",
                        (new_title, language, now, conversation_id),
                    )
                else:
                    conn.execute(
                        "UPDATE conversations SET updated_at = ? WHERE id = ?",
                        (now, conversation_id),
                    )

            conn.execute(
                """
                INSERT INTO messages (id, conversation_id, role, content, language, metadata_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (msg_id, conversation_id, role, content, language, meta_str, now),
            )
        return {
            "id": msg_id,
            "conversation_id": conversation_id,
            "role": role,
            "content": content,
            "language": language,
            "metadata": metadata or {},
            "created_at": now,
        }

    def delete_conversation(self, conversation_id: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))
            return cur.rowcount > 0

    def clear_conversation_messages(self, conversation_id: str) -> bool:
        with self._connect() as conn:
            exists = conn.execute("SELECT 1 FROM conversations WHERE id = ?", (conversation_id,)).fetchone()
            if not exists:
                return False
            conn.execute("DELETE FROM messages WHERE conversation_id = ?", (conversation_id,))
            conn.execute(
                "UPDATE conversations SET updated_at = ? WHERE id = ?",
                (_utc_now(), conversation_id),
            )
            return True

    def save_summary(
        self,
        title: str,
        source_preview: str,
        textrank_result: Dict[str, Any],
        abstractive_result: Dict[str, Any],
        rouge_result: Optional[Dict[str, Any]] = None,
    ) -> str:
        sid = str(uuid.uuid4())
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO judgment_summaries (id, title, source_preview, textrank_json, abstractive_json, rouge_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sid,
                    title[:160],
                    source_preview[:500],
                    json.dumps(textrank_result, ensure_ascii=False),
                    json.dumps(abstractive_result, ensure_ascii=False),
                    json.dumps(rouge_result, ensure_ascii=False) if rouge_result else None,
                    _utc_now(),
                ),
            )
        return sid
