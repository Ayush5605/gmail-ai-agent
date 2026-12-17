

from __future__ import annotations

from email.utils import parseaddr
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from gmail_ai_agent.gmail.client import GmailMessage

ALLOWED_SENDER = "onboarding@resend.dev"
SUBJECT_PREFIX = "portfolio contact:"

# Never auto-reply to these; they cause bounce loops or reach nobody.
BLOCKED_LOCAL_PARTS = {
    "noreply",
    "no-reply",
    "donotreply",
    "do-not-reply",
    "mailer-daemon",
    "postmaster",
}


def _gmail_auth_results(msg: GmailMessage) -> list[str]:
    """Only trust Authentication-Results added by Gmail itself (mx.google.com).

    A forged email can carry its own fake Authentication-Results header,
    so headers from any other source are ignored.
    """
    return [
        value.strip().lower()
        for value in msg.header_all("Authentication-Results")
        if value.strip().lower().startswith("mx.google.com")
    ]


def is_trusted_message(msg: GmailMessage) -> tuple[bool, str]:
    """Check that the message really is a portfolio contact notification."""
    _, sender = parseaddr(msg.header("From"))
    if sender.lower() != ALLOWED_SENDER:
        return False, f"unexpected sender: {sender or 'missing'}"

    if not msg.header("Subject").strip().lower().startswith(SUBJECT_PREFIX):
        return False, "subject does not start with 'Portfolio Contact:'"

    results = _gmail_auth_results(msg)
    if not results:
        return False, "no Authentication-Results header from Gmail"
    if not any("dkim=pass" in r for r in results):
        return False, "DKIM did not pass"

    return True, "ok"


def is_safe_recipient(
    email: str, own_address: str, allow_self: bool = False
) -> tuple[bool, str]:
    """Check that it is safe to send an automatic reply to this address.

    Set allow_self=True only while testing with your own address.
    """
    email = email.strip().lower()
    local = email.split("@", 1)[0]

    if not allow_self and email == own_address.strip().lower():
        return False, "recipient is the agent's own address"
    if local in BLOCKED_LOCAL_PARTS:
        return False, f"blocked address: {local}@"
    if email == ALLOWED_SENDER:
        return False, "recipient is the form service itself"

    return True, "ok"