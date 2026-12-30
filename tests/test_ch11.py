from types import SimpleNamespace as NS
import pytest
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command
import loan_records as records
import ch05_04_long_term_memory as memory
import ch07_01_specialists as data
import ch10_03_evaluator as writer
import ch10_05_recovery as bureau
import ch11_01_approval as approval
import ch11_02_review_edit as review
import ch11_03_chatbot_approval as desk
import ch11_04_loan_graph as loan
import ch11_05_loan_assistant as assistant
from conftest import FakeLLM

APP = "APP-2026-001"
CONFIG = {"configurable": {"thread_id": "t"}}
OWNER = NS(context=memory.Customer("C-1"))
OTHER = NS(context=memory.Customer("C-2"))
YES = {"approved": True, "approver": "MGR-7"}

@pytest.fixture(autouse=True)
def clean(monkeypatch, tmp_path):
    """Fresh records, a fake letter writer, restored data."""
    monkeypatch.setattr(records, "DB", str(tmp_path / "r.db"))
    note = RunnableLambda(lambda _: AIMessage("We will call you."))
    monkeypatch.setattr(writer, "get_llm", lambda: note)
    monkeypatch.setitem(data.APPLICATIONS, APP, {
        **data.APPLICATIONS[APP]})
    bureau.DEAD_LETTERS.clear()

def waiting_case(wait=0):
    graph = loan.build_graph(InMemorySaver(), wait=wait)
    return graph, loan.start(graph, APP)

@pytest.mark.parametrize("ok, status", [
    (True, "APPROVED"), (False, "REJECTED")])
def test_manager_decides(ok, status):
    approval.APPROVED.clear()
    graph = approval.build_graph()
    paused = graph.invoke(
        {"application_id": APP, "amount_inr": 1}, CONFIG)
    assert paused["__interrupt__"] and not approval.APPROVED
    done = graph.invoke(Command(resume={**YES, "approved": ok}),
                        CONFIG)
    assert done["status"] == status
    assert bool(approval.APPROVED) is ok

@pytest.mark.parametrize("reply", [
    "yes", {"approved": True}, {**YES, "approved": "false"},
    {**YES, "approver": "intern"}])
def test_bad_reply_is_asked_again(reply):
    graph, _ = waiting_case()
    again = graph.invoke(Command(resume=reply), loan.config_for(APP))
    assert again["__interrupt__"][0].value["error"]
    assert records.approved_amount(APP) is None

def test_bad_input_is_asked_again():
    graph = review.build_graph()
    graph.invoke({"amount_inr": 5000000}, CONFIG)
    again = graph.invoke(Command(resume="five lakh"), CONFIG)
    assert again["__interrupt__"][0].value["error"]
    done = graph.invoke(Command(resume="500000"), CONFIG)
    assert done["amount_inr"] == 500000

def test_case_survives_restart_and_runs_once(tmp_path):
    db = str(tmp_path / "g.db")
    with SqliteSaver.from_conn_string(db) as saver:
        loan.start(loan.build_graph(saver), APP)
    with SqliteSaver.from_conn_string(db) as saver:  # "restart"
        graph = loan.build_graph(saver)
        done = loan.decide(graph, APP, True, "MGR-7")
        again = loan.start(graph, APP)
        assert loan.decide(graph, APP, True, "MGR-7") is None
    assert done["status"] == again["status"] == "APPROVED"
    assert done["letter"] == "We will call you."

@pytest.mark.parametrize("change", [
    {"amount_inr": 9_000_000}, {"amount_inr": 100}, {"documents": []}])
def test_change_while_waiting_is_referred(change):
    graph, _ = waiting_case()
    data.APPLICATIONS[APP].update(change)
    done = loan.decide(graph, APP, True, "MGR-7")
    assert done["status"] == "REFERRED"
    assert records.approved_amount(APP) is None

def test_bureau_down_is_parked(monkeypatch):
    def down(application_id):
        raise bureau.BureauDown()
    monkeypatch.setattr(bureau, "fetch_score", down)
    _, out = waiting_case()
    assert out["reason"] == "credit bureau unavailable"
    assert bureau.DEAD_LETTERS[0]["application_id"] == APP

@pytest.mark.parametrize("app, amount, status", [
    (APP, 900000, "REFERRED"), ("APP-X", 500000, "REFERRED")])
def test_wrong_request_never_reaches_manager(
        monkeypatch, app, amount, status):
    claim = NS(application_id=app, amount_inr=amount)
    monkeypatch.setattr(loan, "extractor",
                        RunnableLambda(lambda _: claim))
    graph = loan.build_graph(InMemorySaver())
    assert loan.start(graph, app, "I want...")["status"] == status

def release(who=OWNER):
    return desk.release_sanction_letter.func(APP, who)

def test_letter_needs_a_recorded_approval():
    assert release() == "Not released: the loan is not approved."
    records.record_approval(APP, 500000)
    assert "no access" in release(OTHER)
    data.APPLICATIONS[APP]["documents"] = []
    assert "record changed" in release()

@pytest.mark.parametrize("answer, result", [
    ("approve", "Letter released."), ("", "Not released")])
def test_chatbot_tool_waits(monkeypatch, answer, result):
    records.record_approval(APP, 500000)
    call = AIMessage("", tool_calls=[{
        "name": "release_sanction_letter", "id": "c1",
        "args": {"application_id": APP}}])
    model = FakeLLM(messages=iter([call, AIMessage("Done.")]))
    monkeypatch.setattr(desk, "get_llm", lambda: model)
    bot, who = desk.build_chatbot(), OWNER.context
    paused = bot.invoke({"messages": [("user", "go")]},
                        CONFIG, context=who)
    assert paused["__interrupt__"]
    out = bot.invoke(Command(resume=answer), CONFIG, context=who)
    assert out["messages"][-2].content.startswith(result)

def test_queue_case_and_status(monkeypatch):
    claim = NS(application_id=APP, amount_inr=500000)
    monkeypatch.setattr(loan, "extractor",
                        RunnableLambda(lambda _: claim))
    send, ask = assistant.submit_request, assistant.application_status
    assert send.func(APP, "Please", OTHER).startswith("No access")
    send.func(APP, "Please", OWNER)
    cases = loan.build_graph(InMemorySaver())
    assert assistant.process_queue(cases) == 1
    assert ask.func(APP, OWNER).startswith("WAITING")
    loan.decide(cases, APP, False, "MGR-7")
    assert ask.func(APP, OWNER) == (
        "REFERRED. A loan officer will contact you.")
    assert ask.func(APP, OTHER).startswith("No access")
