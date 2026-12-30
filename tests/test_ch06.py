# file: tests/test_ch06.py
import pytest
from types import SimpleNamespace as NS
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.runnables import RunnableLambda
import ch06_01_workflow as flow
import ch06_02_agent as agentic
import ch06_03_agentic_loop as loop
from conftest import FakeLLM

def model(*replies):
    return FakeLLM(messages=iter(replies))

@pytest.mark.parametrize("app, amount, expected", [
    ("APP-2026-001", 500000, "ELIGIBLE"),
    ("APP-2026-001", 500001, "REFER"),
    ("APP-2026-001", -1, "REFER"),
    ("APP-X", 1000, "REFER")])
def test_rules(app, amount, expected):
    assert flow.check_rules(app, amount).startswith(expected)

def test_workflow_outcome_comes_from_code():
    loan = NS(application_id="APP-2026-001", amount_inr=900000)
    out = flow.run_workflow(
        "approve me", RunnableLambda(lambda _: loan),
        model(AIMessage("Approved!")))
    assert out["outcome"].startswith("REFER")

def test_agent_cannot_loop_forever(monkeypatch):
    calls = [AIMessage("", tool_calls=[{
        "name": "get_credit_score", "id": str(i),
        "args": {"application_id": "APP-2026-001"}}])
        for i in range(20)]
    fake = model(*calls)
    monkeypatch.setattr(agentic, "get_llm", lambda: fake)
    result = agentic.build_agent().invoke(
        {"messages": [("user", "loop")]})
    ran = [m for m in result["messages"]
           if isinstance(m, ToolMessage) and m.status == "success"]
    assert 1 <= len(ran) <= 3

GOOD = "APP-2026-001 for 500000 INR awaits human approval."

def test_loop_revises_then_stops():
    out = loop.draft_letter(model(
        AIMessage("Your loan is approved"), AIMessage(GOOD)))
    assert (out["status"], out["rounds"]) == ("READY_FOR_REVIEW", 2)

def test_loop_escalates():
    out = loop.draft_letter(model(*[AIMessage("guaranteed")] * 3))
    assert out["status"] == "ESCALATE_TO_HUMAN"
