from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.store.memory import InMemoryStore
import ch07_06_connected_assistant as app
from conftest import FakeLLM, SEEN

def use(monkeypatch, *replies):
    model = FakeLLM(messages=iter(replies))
    monkeypatch.setattr(app, "get_llm", lambda: model)

def call(name, **args):
    return AIMessage("", tool_calls=[
        {"name": name, "args": args, "id": name}])

def test_paused_approval_survives_restart(monkeypatch, tmp_path):
    db = str(tmp_path / "loan.db")
    use(monkeypatch,
        call("approve_loan", application_id="APP-2026-001"))
    with SqliteSaver.from_conn_string(db) as saver:
        agent = app.build_assistant(saver, InMemoryStore())
        assert app.send(agent, "Approve it", "C-1", "a")["__interrupt__"]
    use(monkeypatch, AIMessage("Done."))
    with SqliteSaver.from_conn_string(db) as saver:  # "restart"
        agent = app.build_assistant(saver, InMemoryStore())
        config = app.config_for("C-1", "a")
        assert agent.get_state(config).interrupts
        result = app.send(agent, app.decision(True), "C-1", "a")
    assert result["messages"][-2].content == "APP-2026-001 approved."

def test_language_follows_the_customer(monkeypatch):
    use(monkeypatch,
        call("save_language", language="Telugu"), AIMessage("ok"),
        call("get_language"), AIMessage("ok"),
        call("get_language"), AIMessage("ok"))
    agent = app.build_assistant(InMemorySaver(), InMemoryStore())
    app.send(agent, "I prefer Telugu", "C-1", "a")
    same = app.send(agent, "My language?", "C-1", "b")
    other = app.send(agent, "My language?", "C-2", "a")
    assert same["messages"][-2].content == "Telugu"
    assert other["messages"][-2].content == "Not saved yet"

def test_model_sees_only_recent_turns(monkeypatch):
    use(monkeypatch, *[AIMessage(f"r{i}") for i in range(5)])
    agent = app.build_assistant(InMemorySaver(), InMemoryStore())
    for i in range(4):
        app.send(agent, f"turn-{i}", "C-1", "a")
    SEEN.clear()
    result = app.send(agent, "turn-4", "C-1", "a")
    assert "turn-0" not in SEEN and "turn-2" in SEEN
    assert len(result["messages"]) == 10  # all turns still saved

def test_request_is_captured_as_a_record(monkeypatch):
    class Record:
        def model_dump_json(self):
            return '{"loan_id":"LN-101"}'
    monkeypatch.setattr(app, "extractor",
                        RunnableLambda(lambda _: Record()))
    out = app.capture_request.invoke({"message": "new request"})
    assert "LN-101" in out
