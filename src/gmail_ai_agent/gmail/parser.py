
import base64


def decode_body(data: str) -> str:
    """Decode Gmail's Base64URL encoded email content."""

    decoded_bytes = base64.urlsafe_b64decode(data)
    return decoded_bytes.decode("utf-8", errors="replace")


def extract_email_body(payload: dict) -> str:
    """Extract the email body from Gmail's message payload."""

    body = ""

    def process_parts(parts):
        nonlocal body

        for part in parts:
            mime_type = part.get("mimeType", "")
            part_body = part.get("body", {}).get("data")

            if mime_type == "text/plain" and part_body:
                body = decode_body(part_body)
                return

            if part.get("parts"):
                process_parts(part["parts"])

            if body:
                return

    # Handle simple emails
    mime_type = payload.get("mimeType", "")
    data = payload.get("body", {}).get("data")

    if mime_type == "text/plain" and data:
        return decode_body(data)

    # Handle multipart emails
    process_parts(payload.get("parts", []))

    return body.strip()


import re

def extract_contact_email(email_body: str) -> str | None:
    """
    Extract the visitor's email address from a portfolio contact form.
    Expected format: Email: visitor@example.com
    """
    match = re.search(
        r"(?im)^\s*Email:\s*([^\s<>]+@[^\s<>]+)\s*$",
        email_body
    )

    return match.group(1) if match else None

