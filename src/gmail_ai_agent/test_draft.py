
from gmail_ai_agent.gmail.service import fetch_unread_emails
from gmail_ai_agent.gmail.parser import (
    extract_email_body,
    extract_contact_email
)
from gmail_ai_agent.agent.graph import email_agent


def process_email(email):

    # 1. Extract email details
    email_body = extract_email_body(email["payload"])

    recipient = (
        extract_contact_email(email_body)
        or email["sender"]
    )

    message_header_id = email.get("message_header_id")

    if not message_header_id:
        print("Missing Message-ID. Skipping email.")
        return "failed"

    # 2. Prepare LangGraph state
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
        "draft_id": "",
        "status": "pending",
        "error": ""
    }

    # 3. Execute agent
    result = email_agent.invoke(state)

    print("Workflow Status:", result["status"])

    if result["status"] == "duplicate_found":
        print("Draft already exists. Skipping.")
        return "skipped"

    if result["status"] == "failed":
        print("Error:", result["error"])
        return "failed"

    if result["status"] == "draft_created":
        print("Draft created:", result["draft_id"])
        print("Recipient:", recipient)
        print("Generated Reply:")
        print(result["generated_reply"])
        return "success"

    return "failed"


def main():

    # 1. Fetch unread emails
    emails = fetch_unread_emails()

    if not emails:
        print("No unread emails found.")
        return

    print(f"\nFound {len(emails)} unread emails.")
    print("=" * 50)

    # 2. Process each email independently
    success = 0
    skipped = 0
    failed = 0

    for index, email in enumerate(emails, start=1):

        print(f"\nProcessing Email {index}/{len(emails)}")
        print("-" * 50)
        print("Subject:", email["subject"])
        print("Sender:", email["sender"])

        try:
            result = process_email(email)

            if result == "success":
                success += 1
            elif result == "skipped":
                skipped += 1
            else:
                failed += 1

        except Exception as e:
            failed += 1
            print("Unexpected error:", str(e))

    # 3. Processing summary
    print("\n" + "=" * 50)
    print("PROCESSING SUMMARY")
    print("=" * 50)
    print("Total emails:", len(emails))
    print("Drafts created:", success)
    print("Duplicates skipped:", skipped)
    print("Failed:", failed)


if __name__ == "__main__":
    main()
