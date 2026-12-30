# file: tests/test_ch04.py
import runpy
import pytest
from langchain_core.messages import AIMessage
from langgraph.types import Command
import llm_factory
from conftest import ROOT, SEEN, FakeLLM

def call(name, args, id):
    return AIMessage("", tool_calls=[
        {"name": name, "args": args, "id": id}])

IDS = {"application_id": "APP-2026-001", "loan_id": "LN-101"}
ASK = call("approve_loan", {**IDS, "amount": 500000}, "1")
DONE = call("LoanDecision",
            {**IDS, "status": "REJECTED", "summary": "Declined"}, "2")

@pytest.fixture
def app(monkeypatch):
    SEEN.clear()
    model = FakeLLM(messages=iter([ASK, DONE]))
    monkeypatch.setattr(llm_factory, "get_llm", lambda: model)
    return runpy.run_path(str(ROOT / "part1_foundations" / "ch04_langchain_v1_agent.py"))

def test_approval_waits_for_a_human(app):
    assert app["result"]["__interrupt__"]

def test_pii_never_reaches_the_model(app):
    text = " ".join(SEEN)
    assert "ravi@example.com" not in text
    assert "4111-1111-1111-1111" not in text

def test_reject_does_not_approve(app):
    out = app["agent"].invoke(
        Command(resume={"decisions": [
            {"type": "reject", "message": "Declined"}]}),
        config=app["config"])
    assert not any("INR approved" in str(m.content)
                   for m in out["messages"])
    assert out["structured_response"].status == "REJECTED"
