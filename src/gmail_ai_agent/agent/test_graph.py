
from gmail_ai_agent.agent.graph import email_agent


test_email = {
    "email_id": "test123",
    "thread_id": "thread123",
    "sender": "person@example.com",
    "subject": "Internship Opportunity",
    "email_body": "Hi, I saw your portfolio and would like to discuss an internship opportunity.",
    "generated_reply": "",
    "status": "pending"
}


result = email_agent.invoke(test_email)

print("\nGenerated Reply:")
print("-----------------------------")
print(result["generated_reply"])

print("\nStatus:", result["status"])
