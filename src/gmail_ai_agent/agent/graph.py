
import os

from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage
from langgraph.graph import StateGraph, START, END

from gmail_ai_agent.agent.state import EmailAgentState
from gmail_ai_agent.agent.prompts import (
    SYSTEM_PROMPT,
    build_email_prompt
)
from gmail_ai_agent.gmail.drafts import (
    draft_exists_for_message,
    create_reply_draft
)

load_dotenv()

llm = ChatGroq(
    model=os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
    temperature=0.4,
    api_key=os.getenv("GROQ_API_KEY")
)


# Node 1: Check duplicate
def check_duplicate(state: EmailAgentState):
    exists = draft_exists_for_message(
        state["message_header_id"]
    )

    return {
        "is_duplicate": exists,
        "status": "duplicate_found" if exists else "new_email"
    }


# Conditional routing
def route_after_duplicate_check(state: EmailAgentState):
    if state["is_duplicate"]:
        return "end"

    return "generate_reply"


# Node 2: Generate reply
def generate_reply(state: EmailAgentState):
    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(
            content=build_email_prompt(
                sender=state["sender"],
                subject=state["subject"],
                email_body=state["email_body"]
            )
        )
    ]

    response = llm.invoke(messages)

    return {
        "generated_reply": response.content,
        "status": "reply_generated"
    }


# Node 3: Create Gmail draft
def create_draft(state: EmailAgentState):
    draft = create_reply_draft(
        recipient=state["recipient"],
        subject=state["subject"],
        reply_body=state["generated_reply"],
        thread_id=state["thread_id"],
        original_message_id=state["message_header_id"]
    )

    return {
        "draft_id": draft["id"],
        "status": "draft_created"
    }


# Build graph
builder = StateGraph(EmailAgentState)

builder.add_node("check_duplicate", check_duplicate)
builder.add_node("generate_reply", generate_reply)
builder.add_node("create_draft", create_draft)

builder.add_edge(START, "check_duplicate")

builder.add_conditional_edges(
    "check_duplicate",
    route_after_duplicate_check,
    {
        "end": END,
        "generate_reply": "generate_reply"
    }
)

builder.add_edge("generate_reply", "create_draft")
builder.add_edge("create_draft", END)

email_agent = builder.compile()
