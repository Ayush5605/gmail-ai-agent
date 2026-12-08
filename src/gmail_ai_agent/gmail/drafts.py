
import base64

from email.message import EmailMessage

from gmail_ai_agent.gmail.auth import get_gmail_service


def create_reply_draft(
    recipient: str,
    subject: str,
    reply_body: str,
    thread_id: str,
    original_message_id: str
):
    """Create a Gmail reply draft in the original email thread."""

    service = get_gmail_service()

    message = EmailMessage()

    message["To"] = recipient

    # Preserve the original subject
    if not subject.lower().startswith("re:"):
        subject = f"Re: {subject}"

    message["Subject"] = subject

    # Link the reply to the original message
    message["In-Reply-To"] = original_message_id
    message["References"] = original_message_id

    message.set_content(reply_body)

    # Encode message using Base64URL
    encoded_message = base64.urlsafe_b64encode(
        message.as_bytes()
    ).decode()

    draft_body = {
        "message": {
            "raw": encoded_message,
            "threadId": thread_id
        }
    }

    # Create draft, NOT send
    draft = service.users().drafts().create(
        userId="me",
        body=draft_body
    ).execute()

    return draft


def draft_exists_for_message(original_message_id: str) -> bool:
    """Check whether a draft already exists for this original email."""

    service = get_gmail_service()

    page_token = None

    while True:
        response = service.users().drafts().list(
            userId="me",
            maxResults=100,
            pageToken=page_token
        ).execute()

        for draft in response.get("drafts", []):
            draft_data = service.users().drafts().get(
                userId="me",
                id=draft["id"],
                format="full"
            ).execute()

            payload = draft_data.get("message", {}).get("payload", {})
            headers = payload.get("headers", [])

            for header in headers:
                if (
                    header.get("name", "").lower() == "in-reply-to"
                    and header.get("value", "").strip() == original_message_id.strip()
                ):
                    return True

        page_token = response.get("nextPageToken")

        if not page_token:
            break

    return False

