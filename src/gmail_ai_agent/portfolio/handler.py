"""The auto-reply pipeline for portfolio contact emails.

Place this file at: src/gmail_ai_agent/portfolio/handler.py

Plain code makes every decision (who to reply to, whether to send). The LLM
only writes the short acknowledgment text inside replier.write_reply().
"""

from __future__ import annotations

import logging
import os
from collections import Counter
from dataclasses import dataclass

from googleapiclient.discovery import Resource
from googleapiclient.errors import HttpError

from gmail_ai_agent.gmail.client import (
    add_label,
    get_message,
    get_or_create_label,
    search,
    send_email,
)
from gmail_ai_agent.portfolio.extractor import parse_contact
from gmail_ai_agent.portfolio.replier import SUBJECT, write_reply
from gmail_ai_agent.portfolio.validator import (
    ALLOWED_SENDER,
    is_safe_recipient,
    is_trusted_message,
)
from gmail_ai_agent.storage.db import Database

logger = logging.getLogger(__name__)


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    dry_run: bool = True            # log what would be sent, change nothing
    allow_self: bool = False        # allow replying to your own address (testing only)
    poll_seconds: int = 60
    max_per_hour: int = 5           # global cap on automatic replies
    cooldown_hours: float = 24      # one reply per visitor per this many hours
    label_name: str = "agent-processed"

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            dry_run=_env_bool("DRY_RUN", True),
            allow_self=_env_bool("ALLOW_SELF_REPLY", False),
            poll_seconds=int(os.getenv("POLL_SECONDS", "60")),
            max_per_hour=int(os.getenv("MAX_REPLIES_PER_HOUR", "5")),
            cooldown_hours=float(os.getenv("VISITOR_COOLDOWN_HOURS", "24")),
        )

    @property
    def query(self) -> str:
        return (
            f'from:{ALLOWED_SENDER} subject:"Portfolio Contact" '
            f"newer_than:2d -label:{self.label_name}"
        )


class Processor:
    def __init__(
        self, service: Resource, db: Database, own_address: str, settings: Settings
    ) -> None:
        self.service = service
        self.db = db
        self.own_address = own_address
        self.settings = settings
        self._label_id: str | None = None
        self._dry_seen: set[str] = set()  # keeps dry-run from logging the same mail every poll

    def run_once(self) -> dict[str, int]:
        """Check the inbox once. Returns a count of outcomes for logging."""
        counts: Counter[str] = Counter()
        for msg_id in search(self.service, self.settings.query, max_results=10):
            try:
                outcome = self.process(msg_id)
            except Exception:
                logger.exception("Unexpected error on message %s", msg_id)
                outcome = "error"
            counts[outcome] += 1
            if outcome == "deferred":
                break  # hourly cap reached; try again next poll
        return dict(counts)

    def process(self, msg_id: str) -> str:
        s = self.settings

        if self.db.get_status(msg_id):
            self._label(msg_id)  # make sure it stops matching the search
            return "already_handled"
        if s.dry_run and msg_id in self._dry_seen:
            return "dry_run_seen"

        msg = get_message(self.service, msg_id)

        ok, reason = is_trusted_message(msg)
        if not ok:
            return self._skip(msg_id, None, f"untrusted message ({reason})")

        contact = parse_contact(msg.body)
        if contact is None:
            return self._skip(msg_id, None, "no valid visitor email in the body")

        ok, reason = is_safe_recipient(contact.email, self.own_address, s.allow_self)
        if not ok:
            return self._skip(msg_id, contact.email, reason)

        if self.db.replied_recently(contact.email, s.cooldown_hours):
            return self._skip(msg_id, contact.email, "visitor already got a reply recently")

        if self.db.sends_since(hours=1) >= s.max_per_hour:
            logger.warning("Hourly send cap (%d) reached; deferring.", s.max_per_hour)
            return "deferred"

        body = write_reply(contact.name, contact.message)

        if s.dry_run:
            self._dry_seen.add(msg_id)
            logger.info(
                "[DRY RUN] would send to %s | subject: %s\n%s", contact.email, SUBJECT, body
            )
            return "dry_run"

        # Claim BEFORE sending: a crash can cost one reply but never cause two.
        if not self.db.claim_message(msg_id):
            return "already_handled"

        try:
            send_email(self.service, contact.email, SUBJECT, body)
        except Exception:
            logger.exception("Send failed for message %s", msg_id)
            self.db.finish_message(msg_id, "failed", contact.email)
            self._label(msg_id)
            return "failed"

        self.db.record_reply(contact.email, msg_id)
        self.db.finish_message(msg_id, "sent", contact.email)
        self._label(msg_id)
        logger.info("Replied to %s (message %s)", contact.email, msg_id)
        return "sent"

    def _skip(self, msg_id: str, email: str | None, reason: str) -> str:
        logger.info("Skipping %s: %s", msg_id, reason)
        if self.settings.dry_run:
            self._dry_seen.add(msg_id)
            return "skipped"
        if self.db.claim_message(msg_id):
            self.db.finish_message(msg_id, "skipped", email)
        self._label(msg_id)
        return "skipped"

    def _label(self, msg_id: str) -> None:
        try:
            if self._label_id is None:
                self._label_id = get_or_create_label(self.service, self.settings.label_name)
            add_label(self.service, msg_id, self._label_id)
        except HttpError:
            logger.exception("Could not label message %s", msg_id)