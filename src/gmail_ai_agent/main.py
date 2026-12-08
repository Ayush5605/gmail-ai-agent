
from gmail_ai_agent.gmail.service import fetch_unread_emails
from gmail_ai_agent.gmail.parser import extract_email_body


def main():

    print("Fetching unread emails...\n")

    emails = fetch_unread_emails()

    if not emails:
        print("No unread emails found.")
        return

    for index, email in enumerate(emails, start=1):

        body = extract_email_body(email["payload"])

        print(f"\nEmail {index}")
        print("-" * 40)
        print("Sender:", email["sender"])
        print("Subject:", email["subject"])
        print("Body:", body)
        print("Thread ID:", email["thread_id"])


if __name__ == "__main__":
    main()
