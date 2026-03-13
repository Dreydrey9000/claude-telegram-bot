"""SQLite storage for conversations and user state."""

import sqlite3
from pathlib import Path
from datetime import datetime


class Storage:
    """Persistent storage for messages and per-user state."""

    def __init__(self, db_path: str = "bot_data.db"):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS messages (
                    id        INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id   INTEGER NOT NULL,
                    role      TEXT    NOT NULL,
                    content   TEXT    NOT NULL,
                    timestamp TEXT    NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_msg_user
                    ON messages(user_id, timestamp);

                CREATE TABLE IF NOT EXISTS user_state (
                    user_id      INTEGER PRIMARY KEY,
                    current_dir  TEXT,
                    last_active  TEXT
                );
            """)

    # ── messages ──────────────────────────────────────────────

    def save_message(self, user_id: int, role: str, content: str):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT INTO messages (user_id, role, content, timestamp) "
                "VALUES (?, ?, ?, ?)",
                (user_id, role, content, datetime.utcnow().isoformat()),
            )

    def get_messages(self, user_id: int, limit: int = 100) -> list[dict]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT role, content, timestamp FROM messages "
                "WHERE user_id = ? ORDER BY timestamp DESC LIMIT ?",
                (user_id, limit),
            ).fetchall()
        return list(reversed([dict(r) for r in rows]))

    def clear_messages(self, user_id: int):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("DELETE FROM messages WHERE user_id = ?", (user_id,))

    # ── user state ────────────────────────────────────────────

    def get_current_dir(self, user_id: int) -> Path | None:
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT current_dir FROM user_state WHERE user_id = ?",
                (user_id,),
            ).fetchone()
        if row and row[0]:
            return Path(row[0])
        return None

    def set_current_dir(self, user_id: int, path: Path):
        now = datetime.utcnow().isoformat()
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT INTO user_state (user_id, current_dir, last_active) "
                "VALUES (?, ?, ?) "
                "ON CONFLICT(user_id) DO UPDATE "
                "SET current_dir = excluded.current_dir, "
                "    last_active = excluded.last_active",
                (user_id, str(path), now),
            )
