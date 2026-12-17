"""SQLite storage: stops double sends and limits how often anyone gets a reply.

Place this file at: src/gmail_ai_agent/storage/db.py

Typical use in the handler:

    db = Database()
    if not db.claim_message(msg.id):          # already handled (or being handled)
        return
    if db.replied_recently(contact.email):    # one reply per visitor per day
        db.finish_message(msg.id, "skipped", contact.email)
        return
    if db.sends_since(hours=1) >= MAX_PER_HOUR:
        db.finish_message(msg.id, "skipped", contact.email)
        return
    try:
        send_email(...)
    except Exception:
        db.finish_message(msg.id, "failed", contact.email)
        raise
    db.record_reply(contact.email, msg.id)
    db.finish_message(msg.id, "sent", contact.email)

The message is claimed BEFORE sending. If the agent crashes mid-way it may
miss one reply, but it can never send two. In dry-run mode, skip record_reply.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

# src/gmail_ai_agent/storage/db.py -> parents[3] is the project root.
BASE_DIR = Path(__file__).resolve().parents[3]
DEFAULT_DB_PATH = BASE_DIR / "data" / "agent.db"

_TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
VALID_STATUSES = {"sent", "skipped", "failed"}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS messages (
    message_id    TEXT PRIMARY KEY,
    visitor_email TEXT,
    status        TEXT NOT NULL,
    created_at    TEXT NOT NULL,
    updated_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS replies (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    visitor_email TEXT NOT NULL,
    message_id    TEXT NOT NULL,
    sent_at       TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_replies_email_time ON replies (visitor_email, sent_at);
CREATE INDEX IF NOT EXISTS idx_replies_time ON replies (sent_at);
"""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _fmt(moment: datetime) -> str:
    return moment.strftime(_TIME_FORMAT)


class Database:
    def __init__(self, path: Path | str = DEFAULT_DB_PATH) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.path)
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    # --- idempotency -------------------------------------------------------

    def claim_message(self, message_id: str) -> bool:
        """Try to take ownership of a message. True only the first time."""
        now = _fmt(_now())
        with self._conn:
            cursor = self._conn.execute(
                "INSERT OR IGNORE INTO messages "
                "(message_id, status, created_at, updated_at) VALUES (?, 'claimed', ?, ?)",
                (message_id, now, now),
            )
        return cursor.rowcount == 1

    def finish_message(
        self, message_id: str, status: str, visitor_email: str | None = None
    ) -> None:
        """Mark a claimed message as sent, skipped or failed."""
        if status not in VALID_STATUSES:
            raise ValueError(f"status must be one of {sorted(VALID_STATUSES)}")
        with self._conn:
            self._conn.execute(
                "UPDATE messages SET status = ?, visitor_email = COALESCE(?, visitor_email), "
                "updated_at = ? WHERE message_id = ?",
                (status, visitor_email, _fmt(_now()), message_id),
            )

    def get_status(self, message_id: str) -> str | None:
        row = self._conn.execute(
            "SELECT status FROM messages WHERE message_id = ?", (message_id,)
        ).fetchone()
        return row[0] if row else None

    # --- rate limiting -----------------------------------------------------

    def record_reply(self, visitor_email: str, message_id: str) -> None:
        with self._conn:
            self._conn.execute(
                "INSERT INTO replies (visitor_email, message_id, sent_at) VALUES (?, ?, ?)",
                (visitor_email.strip().lower(), message_id, _fmt(_now())),
            )

    def replied_recently(self, visitor_email: str, hours: float = 24) -> bool:
        """True if this visitor already got a reply within the last `hours`."""
        cutoff = _fmt(_now() - timedelta(hours=hours))
        row = self._conn.execute(
            "SELECT 1 FROM replies WHERE visitor_email = ? AND sent_at >= ? LIMIT 1",
            (visitor_email.strip().lower(), cutoff),
        ).fetchone()
        return row is not None

    def sends_since(self, hours: float = 1) -> int:
        """Total replies sent in the last `hours` (use as a global hourly cap)."""
        cutoff = _fmt(_now() - timedelta(hours=hours))
        row = self._conn.execute(
            "SELECT COUNT(*) FROM replies WHERE sent_at >= ?", (cutoff,)
        ).fetchone()
        return row[0]

    # --- housekeeping ------------------------------------------------------

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "Database":
        return self

    def __exit__(self, *exc) -> None:
        self.close()
