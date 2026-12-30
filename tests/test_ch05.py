# file: tests/test_ch05.py
import pytest
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.store.memory import InMemoryStore
import llm_factory
import ch05_01_short_term_memory as short
import ch05_03_trim_history as trim
import ch05_04_long_term_memory as long_term
from conftest import SEEN, FakeLLM

def use_model(monkeypatch, module, replies):
    SEEN.clear()
    model = FakeLLM(messages=iter(replies))
    monkeypatch.setattr(module, "get_llm", lambda: model)

def ok(n):
    return [AIMessage("ok") for _ in range(n)]

def test_same_thread_remembers(monkeypatch):
    use_model(monkeypatch, short, ok(2))
    agent = short.build_agent(InMemorySaver())
    short.ask(agent, "I am APP-2026-001", "a")
    SEEN.clear()
    short.ask(agent, "Who am I?", "a")
    assert "I am APP-2026-001" in SEEN

def test_other_thread_sees_nothing(monkeypatch):
    use_model(monkeypatch, short, ok(2))
    agent = short.build_agent(InMemorySaver())
    short.ask(agent, "I am APP-2026-001", "a")
    SEEN.clear()
    short.ask(agent, "Who am I?", "b")
    assert "I am APP-2026-001" not in SEEN

def test_history_survives_restart(monkeypatch, tmp_path):
    use_model(monkeypatch, short, ok(2))
    db = str(tmp_path / "m.db")
    with SqliteSaver.from_conn_string(db) as saver:
        short.ask(short.build_agent(saver), "first turn", "a")
    SEEN.clear()
    with SqliteSaver.from_conn_string(db) as saver:
        short.ask(short.build_agent(saver), "second turn", "a")
    assert "first turn" in SEEN

def test_trim_limits_prompt_not_storage(monkeypatch):
    use_model(monkeypatch, trim, ok(5))
    agent = trim.build_agent()
    for i in range(1, 6):
        SEEN.clear()
        short.ask(agent, f"note {i}", "a")
    assert "note 1" not in SEEN and "note 5" in SEEN
    state = agent.get_state({"configurable": {"thread_id": "a"}})
    assert len(state.values["messages"]) == 10

def test_preferences_are_per_customer(monkeypatch):
    def call(name, args, id):
        return AIMessage("", tool_calls=[
            {"name": name, "args": args, "id": id}])
    use_model(monkeypatch, long_term, [
        call("save_language", {"language": "Telugu"}, "1"), *ok(1),
        call("get_language", {}, "2"), *ok(1)])
    store = InMemoryStore()
    agent = long_term.build_agent(store)
    long_term.ask(agent, "I prefer Telugu", "t1", "C-1")
    SEEN.clear()
    long_term.ask(agent, "My language?", "t2", "C-2")
    assert "Not saved yet" in SEEN
    assert store.get(("preferences", "C-1"), "language")

def test_redaction_does_not_clean_old_checkpoints():
    """Documents a real risk: history still holds the raw input."""
    from langchain.agents import create_agent
    from langchain.agents.middleware import PIIMiddleware
    agent = create_agent(
        model=FakeLLM(messages=iter(ok(1))), tools=[],
        middleware=[PIIMiddleware("email")],
        checkpointer=InMemorySaver())
    config = {"configurable": {"thread_id": "pii"}}
    agent.invoke(
        {"messages": [("user", "mail ravi@example.com")]}, config)
    history = agent.get_state_history(config)
    assert any("ravi@" in str(s.values) + str(s.tasks) for s in history)
