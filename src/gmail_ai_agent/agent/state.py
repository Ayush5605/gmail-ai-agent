
from typing import TypedDict


class EmailAgentState(TypedDict):
    # Original email information
    email_id: str
    thread_id: str
    sender: str
    subject: str
    email_body: str

    # AI-generated response
    generated_reply: str

    # Processing status
    status: str
