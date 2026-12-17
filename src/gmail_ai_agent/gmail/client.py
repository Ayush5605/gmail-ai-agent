
from __future__ import annotations

import base64
import re
from dataclasses import dataclass, field
from email.message import EmailMessage
from html import unescape

from googleapiclient.discovery import Resource


@dataclass
class GmailMessage:
    id: str
    thread_id: str
    # Every header as (name, value), in order. Kept as a list because some
    # headers (like Authentication-Results) appear more than once.
    headers: list[tuple[str, str]] = field(default_factory=list)
    body: str = ""

    def header(self, name: str) -> str:
        """Return the first header with this name (case-insensitive), or ''."""
        name = name.lower()
        for key, value in self.headers:
            if key.lower() == name:
                return value
        return ""

    def header_all(self, name: str) -> list[str]:
        name = name.lower()
        return [v for k, v in self.headers if k.lower() == name]


def search(service: Resource, query: str, max_results: int = 10) -> list[str]:
    """Return message IDs matching a Gmail search query."""
    response = (
        service.users()
        .messages()
        .list(userId="me", q=query, maxResults=max_results)
        .execute()
    )
    return [m["id"] for m in response.get("messages", [])]


def get_message(service: Resource, msg_id: str) -> GmailMessage:
    """Fetch a full message with headers and a plain-text body."""
    raw = (
        service.users()
        .messages()
        .get(userId="me", id=msg_id, format="full")
        .execute()
    )
    payload = raw.get("payload", {})
    headers = [(h["name"], h["value"]) for h in payload.get("headers", [])]
    return GmailMessage(
        id=raw["id"],
        thread_id=raw["threadId"],
        headers=headers,
        body=_extract_body(payload),
    )


def _decode(data: str) -> str:
    return base64.urlsafe_b64decode(data.encode()).decode("utf-8", errors="replace")


def _find_part(payload: dict, mime_type: str) -> str:
    """Depth-first search for the first part of a given MIME type."""
    if payload.get("mimeType") == mime_type and payload.get("body", {}).get("data"):
        return _decode(payload["body"]["data"])
    for part in payload.get("parts", []) or []:
        found = _find_part(part, mime_type)
        if found:
            return found
    return ""


def _html_to_text(html: str) -> str:
    html = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</tr>", "\n", html)
    text = re.sub(r"<[^>]+>", "", html)
    return unescape(text)


def _extract_body(payload: dict) -> str:
    """Prefer text/plain; fall back to text/html converted to plain text."""
    text = _find_part(payload, "text/plain")
    if text:
        return text.replace("\r\n", "\n").strip()
    html = _find_part(payload, "text/html")
    return _html_to_text(html).replace("\r\n", "\n").strip() if html else ""


def send_email(service: Resource, to: str, subject: str, body: str) -> dict:
    """Send a brand-new email (not a reply to the form service)."""
    msg = EmailMessage()  # raises on newlines in headers, which blocks header injection
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    return service.users().messages().send(userId="me", body={"raw": raw}).execute()


def get_or_create_label(service: Resource, name: str) -> str:
    """Return the ID of a label, creating it if needed."""
    labels = service.users().labels().list(userId="me").execute().get("labels", [])
    for label in labels:
        if label["name"].lower() == name.lower():
            return label["id"]
    created = (
        service.users()
        .labels()
        .create(
            userId="me",
            body={
                "name": name,
                "labelListVisibility": "labelShow",
                "messageListVisibility": "show",
            },
        )
        .execute()
    )
    return created["id"]


def add_label(service: Resource, msg_id: str, label_id: str) -> None:
    service.users().messages().modify(
        userId="me", id=msg_id, body={"addLabelIds": [label_id]}
    ).execute()
