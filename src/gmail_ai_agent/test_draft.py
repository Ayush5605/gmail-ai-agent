
from gmail_ai_agent.gmail.service import fetch_unread_emails
from gmail_ai_agent.gmail.parser import (
    extract_email_body,
    extract_contact_email
)
from gmail_ai_agent.gmail.drafts import (create_reply_draft,draft_exists_for_message)
from gmail_ai_agent.agent.graph import email_agent


def main():

    emails = fetch_unread_emails()

    if not emails:
        print("No unread emails found.")
        return

    # Test with only the first email
    email = emails[0]

    print("Email keys:", email.keys())
    print("Message ID:", email.get("message_header_id"))

    # Extract email body
    email_body = extract_email_body(email["payload"])

    # Extract actual visitor email
    recipient = extract_contact_email(email_body) or email["sender"]

    print("Draft recipient:", recipient)

    # Prepare agent state
    state = {
        "email_id": email["id"],
        "thread_id": email["thread_id"],
        "sender": email["sender"],
        "subject": email["subject"],
        "email_body": email_body,
        "generated_reply": "",
        "status": "pending"
    }

    # Generate AI reply
    result = email_agent.invoke(state)

    reply = result["generated_reply"]

    print("\nGenerated Reply:")
    print("-----------------------------")
    print(reply)

    # Validate original Message-ID
    original_message_id = email.get("message_header_id")

    if not original_message_id:
        print("Error: Original Message-ID header is missing.")
        return
    if draft_exists_for_message(original_message_id):
       print("A draft already exists for this email. Skipping.")
       return

    # Create Gmail draft
    draft = create_reply_draft(
        recipient=recipient,
        subject=email["subject"],
        reply_body=reply,
        thread_id=email["thread_id"],
        original_message_id=original_message_id
    )

    print("\nGmail draft created successfully!")
    print("Draft ID:", draft["id"])


if __name__ == "__main__":
    main()
