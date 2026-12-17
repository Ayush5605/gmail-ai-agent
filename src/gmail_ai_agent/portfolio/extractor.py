
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}$")

_NAME_RE = re.compile(r"^[ \t]*Name:[ \t]*(.+?)[ \t]*$", re.IGNORECASE | re.MULTILINE)
_EMAIL_LINE_RE = re.compile(r"^[ \t]*Email:[ \t]*(\S+)[ \t]*$", re.IGNORECASE | re.MULTILINE)
_MESSAGE_RE = re.compile(r"^[ \t]*Message:[ \t]*\n?(.*)\Z", re.IGNORECASE | re.MULTILINE | re.DOTALL)

MAX_NAME_LEN = 60
MAX_MESSAGE_LEN = 2000


@dataclass(frozen=True)
class Contact:
    name: str
    email: str
    message: str


def _clean(text: str) -> str:
    """Remove control characters and collapse whitespace."""
    text = "".join(ch for ch in text if ch in "\n\t" or unicodedata.category(ch)[0] != "C")
    return text.strip()


def parse_contact(body: str) -> Contact | None:
    """Return a Contact, or None if the email address is missing or invalid."""
    body = body.replace("\r\n", "\n")

    email_match = _EMAIL_LINE_RE.search(body)
    if not email_match:
        return None
    email = email_match.group(1).strip().strip("<>").lower()
    if len(email) > 254 or not EMAIL_RE.match(email):
        return None

    name_match = _NAME_RE.search(body)
    name = _clean(name_match.group(1)) if name_match else ""
    name = " ".join(name.split())[:MAX_NAME_LEN] or "there"

    message_match = _MESSAGE_RE.search(body)
    message = _clean(message_match.group(1)) if message_match else ""
    message = message[:MAX_MESSAGE_LEN]

    return Contact(name=name, email=email, message=message)
