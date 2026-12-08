
from gmail_ai_agent.gmail.auth import get_gmail_service

SENDER_EMAIL = "onboarding@resend.dev"


def fetch_unread_emails():
    service = get_gmail_service()

    results = service.users().messages().list(
        userId="me",
        q=f"from:{SENDER_EMAIL} is:unread",
        maxResults=10
    ).execute()

    messages = results.get("messages", [])
    emails = []

    for message in messages:
        message_id = message["id"]

        email_data = service.users().messages().get(
            userId="me",
            id=message_id,
            format="full"
        ).execute()

        headers = email_data.get("payload", {}).get("headers", [])

        subject = ""
        sender = ""
        message_header_id = ""

        for header in headers:
            name = header["name"].lower()

            if name == "subject":
                subject = header["value"]

            elif name == "from":
                sender = header["value"]

            elif name == "message-id":
                message_header_id = header["value"]

        emails.append({
            "id": message_id,
            "thread_id": email_data["threadId"],
            "sender": sender,
            "subject": subject,
            "snippet": email_data.get("snippet", ""),
            "payload": email_data["payload"],
            "message_header_id": message_header_id
        })

    return emails
