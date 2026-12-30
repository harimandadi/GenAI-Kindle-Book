"""Run a review and let the officer approve the memo."""
from deepagents.backends.utils import create_file_data
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore
from langgraph.types import Command
from ch12_04_persistent import open_index
from ch23_01_case_tools import Case
from ch23_02_deep_reviewer import build_reviewer

def set_preferences(store, officer_id, text):
    """The application writes memory. The model only reads it."""
    store.put(("officer", officer_id), "/AGENTS.md",
              create_file_data(text))

def review(agent, case, thread, decide):
    config = {"configurable": {"thread_id": thread},
              "recursion_limit": 100}
    result = agent.invoke(
        {"messages": [("user", "Prepare the case review.")]},
        config, context=case)
    while result.get("__interrupt__"):
        asked = result["__interrupt__"][0].value
        answers = [decide(a) for a in asked["action_requests"]]
        result = agent.invoke(
            Command(resume={"decisions": answers}),
            config, context=case)
    return result

def officer(action):
    print(action["args"]["text"])
    if input("Save this memo? yes/no > ").strip() == "yes":
        return {"type": "approve"}
    return {"type": "reject", "message": "Officer said no."}

if __name__ == "__main__":
    store = InMemoryStore()
    set_preferences(store, "MGR-7", "Use short sentences.")
    agent = build_reviewer(
        open_index()[0], lambda app, who, text: print("saved", app),
        checkpointer=InMemorySaver(), store=store)
    case = Case("MGR-7", "APP-2026-001")
    result = review(agent, case, "case-1", officer)
    print(result["messages"][-1].text)
