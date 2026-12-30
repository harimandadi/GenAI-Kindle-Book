# file: ch05_04_long_term_memory.py
from dataclasses import dataclass
from typing import Literal
from langchain.agents import create_agent
from langchain.tools import tool, ToolRuntime
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore
from llm_factory import get_llm

@dataclass
class Customer:
    customer_id: str  # set by your login code, never by the model

@tool
def save_language(language: Literal["English", "Hindi", "Telugu"],
                  runtime: ToolRuntime[Customer]) -> str:
    """Remember the customer's preferred language."""
    ns = ("preferences", runtime.context.customer_id)
    runtime.store.put(ns, "language", {"value": language})
    return f"Saved: {language}"

@tool
def get_language(runtime: ToolRuntime[Customer]) -> str:
    """Look up the customer's preferred language."""
    ns = ("preferences", runtime.context.customer_id)
    item = runtime.store.get(ns, "language")
    return item.value["value"] if item else "Not saved yet"

def build_agent(store):
    return create_agent(
        model=get_llm(), tools=[save_language, get_language],
        system_prompt=("You are a loan assistant. Save the language "
                       "when asked. Check it before replying."),
        context_schema=Customer, store=store,
        checkpointer=InMemorySaver())

def ask(agent, text, thread_id, customer_id):
    result = agent.invoke(
        {"messages": [{"role": "user", "content": text}]},
        {"configurable": {"thread_id": thread_id}},
        context=Customer(customer_id))
    return result["messages"][-1].text

if __name__ == "__main__":
    agent = build_agent(InMemoryStore())
    print(ask(agent, "Please remember I prefer Telugu.", "t1", "C-1"))
    print(ask(agent, "Which language do I prefer?", "t2", "C-1"))
