"""
Hierarchical Memory Architecture for Nexus-Agent.
Includes Working Context Buffer (short-term) and SQLite Persistent Knowledge & Mistake Journal (long-term).
"""

from contextlib import closing
import sqlite3
import json
from typing import Any, Dict, List, Optional
from datetime import datetime
from nexus_agent.core.schema import Message


class WorkingMemory:
    """Keep the original instructions and trim complete tool exchanges."""

    def __init__(self, max_messages: int = 40):
        self.max_messages = max_messages
        self.messages: List[Message] = []

    def add_message(self, role: str, content: str, metadata: Optional[Dict[str, Any]] = None):
        msg = Message(role=role, content=content, metadata=metadata or {})
        self.messages.append(msg)
        if len(self.messages) <= self.max_messages:
            return
        start = int(self.messages[0].role == "system")
        if start and self.messages[1].role == "user" and self.max_messages >= 3:
            start += 1
        while len(self.messages) > self.max_messages:
            end = start + 1
            while end < len(self.messages) and self.messages[end].role == "tool":
                end += 1
            # Let one oversized batch finish rather than orphaning its results.
            if end >= len(self.messages):
                break
            del self.messages[start:end]

    def get_messages(self) -> List[Message]:
        return list(self.messages)

    def clear(self):
        self.messages.clear()


class PersistentKnowledgeStore:
    """
    SQLite persistent storage for long-term project knowledge and self-reflection mistakes.
    Allows agents to recall lessons learned across executions.
    """

    def __init__(self, db_path: str = "nexus_memory.db"):
        self.db_path = db_path
        self._init_db()

    def _get_conn(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)

    def _init_db(self):
        with closing(self._get_conn()) as conn, conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS knowledge_items (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    category TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS reflection_journal (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id TEXT NOT NULL,
                    error_signature TEXT NOT NULL,
                    root_cause TEXT NOT NULL,
                    remedy TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS file_snapshots (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    file_path TEXT NOT NULL,
                    content_before TEXT NOT NULL,
                    content_after TEXT NOT NULL,
                    diff_summary TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.commit()

    def record_snapshot(self, file_path: str, content_before: str, content_after: str, diff_summary: str = "") -> int:
        """Store a reversible snapshot before file modification."""
        with closing(self._get_conn()) as conn, conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO file_snapshots (file_path, content_before, content_after, diff_summary)
                VALUES (?, ?, ?, ?)
            """, (file_path, content_before, content_after, diff_summary))
            conn.commit()
            return cursor.lastrowid

    def list_snapshots(self, limit: int = 15) -> List[Dict[str, Any]]:
        """List recent reversible code snapshots."""
        with closing(self._get_conn()) as conn, conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT id, file_path, diff_summary, created_at
                FROM file_snapshots
                ORDER BY id DESC LIMIT ?
            """, (limit,))
            rows = cursor.fetchall()
            return [
                {
                    "id": r[0],
                    "file_path": r[1],
                    "diff_summary": r[2],
                    "created_at": r[3]
                }
                for r in rows
            ]

    def rollback_snapshot(self, snapshot_id: int) -> Dict[str, Any]:
        """Roll back file to its exact state before the snapshot."""
        with closing(self._get_conn()) as conn, conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT file_path, content_before
                FROM file_snapshots WHERE id = ?
            """, (snapshot_id,))
            row = cursor.fetchone()
            if not row:
                raise ValueError(f"Snapshot ID {snapshot_id} not found.")

            file_path, content_before = row[0], row[1]
            from pathlib import Path
            p = Path(file_path)
            p.parent.mkdir(parents=True, exist_ok=True)
            with open(p, "w", encoding="utf-8") as f:
                f.write(content_before)

            return {
                "success": True,
                "snapshot_id": snapshot_id,
                "file_path": file_path,
                "message": f"Successfully restored '{file_path}' to state before snapshot {snapshot_id}."
            }

    def record_knowledge(self, key: str, value: str, category: str = "general"):
        with closing(self._get_conn()) as conn, conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO knowledge_items (key, value, category, updated_at)
                VALUES (?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(key) DO UPDATE SET
                    value=excluded.value,
                    category=excluded.category,
                    updated_at=CURRENT_TIMESTAMP
            """, (key, value, category))
            conn.commit()

    def get_knowledge(self, key: str) -> Optional[str]:
        with closing(self._get_conn()) as conn, conn:
            cursor = conn.cursor()
            cursor.execute("SELECT value FROM knowledge_items WHERE key = ?", (key,))
            row = cursor.fetchone()
            return row[0] if row else None

    def list_knowledge(self, category: Optional[str] = None) -> List[Dict[str, Any]]:
        with closing(self._get_conn()) as conn, conn:
            cursor = conn.cursor()
            if category:
                cursor.execute("SELECT key, value, category, updated_at FROM knowledge_items WHERE category = ?", (category,))
            else:
                cursor.execute("SELECT key, value, category, updated_at FROM knowledge_items")
            rows = cursor.fetchall()
            return [{"key": r[0], "value": r[1], "category": r[2], "updated_at": r[3]} for r in rows]

    def record_reflection(self, task_id: str, error_signature: str, root_cause: str, remedy: str):
        """Record a mistake and remedy to prevent repeating errors."""
        with closing(self._get_conn()) as conn, conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO reflection_journal (task_id, error_signature, root_cause, remedy)
                VALUES (?, ?, ?, ?)
            """, (task_id, error_signature, root_cause, remedy))
            conn.commit()

    def recall_reflections(self, keyword: str) -> List[Dict[str, Any]]:
        with closing(self._get_conn()) as conn, conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT task_id, error_signature, root_cause, remedy, created_at
                FROM reflection_journal
                WHERE error_signature LIKE ? OR root_cause LIKE ?
                ORDER BY id DESC LIMIT 5
            """, (f"%{keyword}%", f"%{keyword}%"))
            rows = cursor.fetchall()
            return [
                {
                    "task_id": r[0],
                    "error_signature": r[1],
                    "root_cause": r[2],
                    "remedy": r[3],
                    "created_at": r[4]
                }
                for r in rows
            ]
