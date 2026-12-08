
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


# Load environment variables
load_dotenv()


# Initialize Groq LLM
llm = ChatGroq(
    model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
    temperature=0.4,
    api_key=os.getenv("GROQ_API_KEY")
)


# LangGraph node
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


# Build graph
builder = StateGraph(EmailAgentState)

builder.add_node("generate_reply", generate_reply)

builder.add_edge(START, "generate_reply")
builder.add_edge("generate_reply", END)

# Compile graph
email_agent = builder.compile()
