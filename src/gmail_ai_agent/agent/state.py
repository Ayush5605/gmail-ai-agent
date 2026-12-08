
from typing import TypedDict


class EmailAgentState(TypedDict):
    email_id: str
    thread_id: str
    message_header_id: str

    sender: str
    recipient: str
    subject: str
    email_body: str

    generated_reply: str
    is_duplicate: bool
    status: str
    draft_id: str
    error: str
