
from gmail_ai_agent.gmail.service import fetch_unread_emails
from gmail_ai_agent.gmail.parser import (
    extract_email_body,
    extract_contact_email
)
from gmail_ai_agent.gmail.drafts import create_reply_draft
from gmail_ai_agent.agent.graph import email_agent


def main():

    # 1. Fetch unread emails
    emails = fetch_unread_emails()

    if not emails:
        print("No unread emails found.")
        return

    email = emails[0]

    # 2. Extract email details
    email_body = extract_email_body(email["payload"])

    recipient = (
        extract_contact_email(email_body)
        or email["sender"]
    )

    message_header_id = email.get("message_header_id")

    if not message_header_id:
        print("Original Message-ID missing. Skipping email.")
        return

    # 3. Prepare LangGraph state
    state = {
        "email_id": email["id"],
        "thread_id": email["thread_id"],
        "message_header_id": message_header_id,
        "sender": email["sender"],
        "recipient": recipient,
        "subject": email["subject"],
        "email_body": email_body,
        "generated_reply": "",
        "is_duplicate": False,
        "status": "pending"
    }

    # 4. Execute LangGraph
    result = email_agent.invoke(state)

    print("\nWorkflow status:", result["status"])

    # 5. Stop if duplicate
    if result["is_duplicate"]:
        print("Draft already exists. Skipping.")
        return

    # 6. Create Gmail draft
    reply = result["generated_reply"]

    print("\nGenerated Reply:")
    print("-----------------------------")
    print(reply)

    draft = create_reply_draft(
        recipient=result["recipient"],
        subject=result["subject"],
        reply_body=reply,
        thread_id=result["thread_id"],
        original_message_id=result["message_header_id"]
    )

    print("\nGmail draft created successfully!")
    print("Draft ID:", draft["id"])


if __name__ == "__main__":
    main()
