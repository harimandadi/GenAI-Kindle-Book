import pytest
from langchain_core.messages import AIMessage
from langgraph.errors import GraphRecursionError
import ch08_01_first_graph as first
import ch08_02_routing as routing
import ch08_03_tool_loop as loop
import ch08_04_memory_stream as saved
from conftest import FakeLLM

APP = "APP-2026-001"

def use(monkeypatch, *replies):
    model = FakeLLM(messages=iter(replies))
    monkeypatch.setattr(loop, "get_llm", lambda: model)

def wants_tool(i):
    return AIMessage("", tool_calls=[{
        "name": "check_eligibility", "id": f"c{i}",
        "args": {"application_id": APP, "amount": 400000}}])

def test_first_graph_writes_a_note():
    out = first.build_graph().invoke(
        {"application_id": APP, "amount_inr": 500000})
    assert out["note"].startswith(APP + ": ELIGIBLE")

@pytest.mark.parametrize("amount, last", [
    (400000, "sent to manager"), (900000, "referred")])
def test_routing(amount, last):
    out = routing.build_graph().invoke(
        {"application_id": APP, "amount_inr": amount})
    assert out["trail"] == ["checked", last]

def test_tool_loop_runs_the_tool_then_answers(monkeypatch):
    use(monkeypatch, wants_tool(1), AIMessage("Eligible."))
    out = loop.build_graph().invoke({"messages": [("user", "?")]})
    types = [m.type for m in out["messages"]]
    assert types == ["human", "ai", "tool", "ai"]
    assert out["messages"][2].content.startswith("ELIGIBLE")

def test_recursion_limit_stops_a_loop(monkeypatch):
    use(monkeypatch, *[wants_tool(i) for i in range(20)])
    with pytest.raises(GraphRecursionError):
        loop.build_graph().invoke(
            {"messages": [("user", "?")]}, {"recursion_limit": 6})

def test_stream_and_saved_state(capsys):
    graph = saved.build_saved_graph()
    values = saved.run(graph, 900000, "t1")
    assert "refer: ['referred']" in capsys.readouterr().out
    assert values["trail"] == ["checked", "referred"]
