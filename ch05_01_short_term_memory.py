# file: ch05_01_short_term_memory.py
from langchain.agents import create_agent
from langgraph.checkpoint.memory import InMemorySaver
from llm_factory import get_llm

PROMPT = "You are a concise banking loan assistant."

def build_agent(checkpointer=None):
    return create_agent(model=get_llm(), tools=[],
                        system_prompt=PROMPT, checkpointer=checkpointer)

def ask(agent, text, thread_id):
    config = {"configurable": {"thread_id": thread_id}}
    result = agent.invoke(
        {"messages": [{"role": "user", "content": text}]}, config)
    return result["messages"][-1].text

if __name__ == "__main__":
    agent = build_agent(InMemorySaver())
    print(ask(agent, "My application is APP-2026-001.", "ravi-1"))
    print(ask(agent, "What is my application ID?", "ravi-1"))
    print(ask(agent, "What is my application ID?", "meena-1"))
