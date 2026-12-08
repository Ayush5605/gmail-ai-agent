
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
    processed_ids = set()

    for message in messages:

        message_id = message["id"]

        # Avoid duplicate messages
        if message_id in processed_ids:
            continue

        processed_ids.add(message_id)

        email_data = service.users().messages().get(
            userId="me",
            id=message_id,
            format="full"
        ).execute()

        headers = email_data["payload"].get("headers", [])

        subject = ""
        sender = ""

        for header in headers:
            name = header["name"].lower()

            if name == "subject":
                subject = header["value"]

            elif name == "from":
                sender = header["value"]

        emails.append({
            "id": message_id,
            "thread_id": email_data["threadId"],
            "sender": sender,
            "subject": subject,
            "snippet": email_data.get("snippet", ""),
            "payload": email_data["payload"]
        })

    return emails
