import sys
from types import ModuleType, SimpleNamespace as NS
import pytest
from langchain_core.documents import Document
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.runnables import RunnableLambda
from langgraph.types import Command
import ch07_01_specialists as team
import ch07_02_supervisor as sup
import ch07_03_router as router
import ch07_04_parallel_router as many
import ch07_05_handoffs as hand
from conftest import FakeLLM, SEEN

APP = "APP-2026-001"

def fake(monkeypatch, module, *replies):
    model = FakeLLM(messages=iter(replies))
    monkeypatch.setattr(module, "get_llm", lambda: model)

def call(name, n=1, **args):
    return AIMessage("", tool_calls=[
        {"name": name, "args": args, "id": f"c{n}"}])

def start(agent, text):
    config = {"configurable": {"thread_id": "t1"}}
    msg = {"messages": [{"role": "user", "content": text}]}
    return agent.invoke(msg, config), config

def tool_texts(result):
    return [m.content for m in result["messages"]
            if isinstance(m, ToolMessage)]

@pytest.mark.parametrize("decision, expected", [
    ("approve", "approved."), ("reject", "Rejected.")])
def test_supervisor_delegates_and_pauses(monkeypatch, decision,
                                         expected):
    fake(monkeypatch, sup,
         call("ask_document_agent", 1, application_id=APP),
         call("ask_eligibility_agent", 2, application_id=APP),
         call("approve_loan", 3, application_id=APP),
         AIMessage("Done."))
    fake(monkeypatch, team,
         call("list_missing_documents", 4, application_id=APP),
         call("DocumentReport", 6, missing=[]),
         call("check_eligibility", 5, application_id=APP),
         call("EligibilityReport", 7, eligible=True, reason="ok"))
    agent = sup.build_supervisor()
    result, config = start(agent, f"Process {APP}")
    assert result["__interrupt__"]          # nothing approved yet
    assert tool_texts(result) == [
        '{"missing":[]}', '{"eligible":true,"reason":"ok"}']
    answer = {"type": decision}
    if decision == "reject":
        answer["message"] = "Rejected."
    result = agent.invoke(
        Command(resume={"decisions": [answer]}), config)
    assert tool_texts(result)[-1].endswith(expected)

def test_code_blocks_approval_when_documents_missing(monkeypatch):
    monkeypatch.setitem(team.APPLICATIONS, APP,
                        {"amount_inr": 500000, "documents": []})
    state = NS(state={"messages": []})
    out = sup.approve_loan.func(APP, state)
    assert out == "Not approved: documents are missing."

def test_policy_specialist_uses_retriever(monkeypatch):
    stub = ModuleType("ch03_05_vectorstores_faiss_chroma")
    stub.faiss_retriever = RunnableLambda(
        lambda q: [Document(page_content="Late fee is 2 percent")])
    monkeypatch.setitem(sys.modules, stub.__name__, stub)
    fake(monkeypatch, team,
         call("search_policy", question="late fee"),
         AIMessage("2 percent"))
    SEEN.clear()
    assert team.run_specialist("policy", "Late fee?") == "2 percent"
    assert any("Late fee is 2 percent" in s for s in SEEN)

def test_router_runs_only_the_chosen_specialist(monkeypatch):
    picked = []
    monkeypatch.setattr(router, "run_specialist",
                        lambda n, t: picked.append(n) or "ok")
    chooser = RunnableLambda(lambda _: router.Route(agent="documents"))
    assert router.route("Missing?", chooser) == ("documents", "ok")
    assert picked == ["documents"]

@pytest.mark.parametrize("app, step", [
    (APP, "eligibility"), ("APP-X", None)])
def test_handoff_only_for_known_application(monkeypatch, app, step):
    fake(monkeypatch, hand,
         call("hand_to_eligibility", application_id=app),
         AIMessage("ok"))
    result, _ = start(hand.build_agent(), app)
    assert result.get("step") == step

def broken(name, task):
    raise TimeoutError("model timed out")

def test_failed_check_blocks_approval(monkeypatch):
    monkeypatch.setattr(team, "run_specialist", broken)
    fake(monkeypatch, sup,
         call("ask_document_agent", 1, application_id=APP),
         call("approve_loan", 2, application_id=APP),
         AIMessage("Could not check."))
    agent = sup.build_supervisor()
    result, config = start(agent, f"Process {APP}")
    result = agent.invoke(
        Command(resume={"decisions": [{"type": "approve"}]}), config)
    first, last = tool_texts(result)
    assert first.startswith("CHECK FAILED")
    assert last.startswith("Not approved: a check failed")

def test_parallel_router_combines_answers(monkeypatch):
    def run(name, task):
        if name == "eligibility":
            raise TimeoutError
        return "nothing missing"
    monkeypatch.setattr(team, "run_specialist", run)
    chooser = RunnableLambda(lambda _: many.Routes(
        agents=["documents", "eligibility", "documents"]))
    writer = RunnableLambda(lambda prompt: AIMessage(prompt))
    out = many.ask_many("Status?", chooser, writer)
    assert out.count("documents: nothing missing") == 1
    assert "CHECK FAILED: eligibility" in out
