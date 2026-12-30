# file: tests/test_ch04_assistant.py
import importlib
import sys
import pytest
from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda
from langgraph.types import Command
import llm_factory
from conftest import FakeLLM

class Model(FakeLLM):
    def with_structured_output(self, schema):
        return RunnableLambda(lambda _: schema(
            application_id="APP-2026-001", loan_id="LN-101",
            customer_name="Ravi", amount_inr=500000, risk_level="LOW"))

def call(name, args, id):
    return AIMessage("", tool_calls=[
        {"name": name, "args": args, "id": id}])

@pytest.fixture
def assistant(monkeypatch, tmp_path):
    script = [
        call("capture_request", {"message": "home loan"}, "1"),
        call("lookup_policy", {"question": "CIBIL"}, "2"),
        call("approve_loan", {"application_id": "APP-2026-001"}, "3"),
        AIMessage("Done")]
    model = Model(messages=iter(script))
    monkeypatch.setattr(llm_factory, "get_llm", lambda: model)
    monkeypatch.setattr(llm_factory, "get_embeddings",
                        lambda: DeterministicFakeEmbedding(size=32))
    monkeypatch.chdir(tmp_path)
    for name in [m for m in sys.modules
                 if m.startswith(("ch02_", "ch03_", "ch04_02"))]:
        del sys.modules[name]
    return importlib.import_module("ch04_02_loan_assistant")

@pytest.mark.parametrize("decision, approved",
                         [("approve", True), ("reject", False)])
def test_human_decides(assistant, decision, approved):
    agent = assistant.build_agent()
    config = {"configurable": {"thread_id": decision}}
    paused = agent.invoke(
        {"messages": [("user", "Please process")]}, config=config)
    assert paused["__interrupt__"]
    done = agent.invoke(Command(resume={"decisions": [
        {"type": decision}]}), config=config)
    text = " ".join(str(m.content) for m in done["messages"])
    assert ("approved for 500000" in text) is approved

def test_unknown_application(assistant):
    out = assistant.approve_loan.invoke({"application_id": "X"})
    assert out.startswith("Not approved")
