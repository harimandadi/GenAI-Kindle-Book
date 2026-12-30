# file: ch05_03_trim_history.py
from langchain.agents import create_agent
from langchain.agents.middleware import wrap_model_call
from langchain_core.messages import trim_messages
from langgraph.checkpoint.memory import InMemorySaver
from llm_factory import get_llm
from ch05_01_short_term_memory import PROMPT, ask

MAX_MESSAGES = 6

@wrap_model_call
def recent_messages_only(request, handler):
    """Send only recent turns to the model; keep the full history."""
    recent = trim_messages(
        request.messages, strategy="last", token_counter=len,
        max_tokens=MAX_MESSAGES, start_on="human")
    return handler(request.override(messages=recent))

def build_agent():
    return create_agent(
        model=get_llm(), tools=[], system_prompt=PROMPT,
        middleware=[recent_messages_only],
        checkpointer=InMemorySaver())

if __name__ == "__main__":
    agent = build_agent()
    for i in range(1, 6):
        print(ask(agent, f"Note {i}: keep this short.", "ravi-trim"))
    state = agent.get_state(
        {"configurable": {"thread_id": "ravi-trim"}})
    print("Saved messages:", len(state.values["messages"]))
