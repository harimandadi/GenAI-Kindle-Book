import pytest
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda
import ch10_01_parallel as parallel
import ch10_02_send as send
import ch10_03_evaluator as letter
import ch10_04_supervisor_graph as team
import ch10_05_recovery as recovery
from conftest import FakeLLM

APP = "APP-2026-001"

@pytest.mark.parametrize("app, decision", [
    (APP, "FORWARD"), ("APP-X", "REFER")])
def test_parallel_checks_join(app, decision):
    out = parallel.build_graph().invoke({"application_id": app})
    assert len(out["findings"]) == 2
    assert out["decision"] == decision

def test_send_makes_one_worker_per_document():
    out = send.build_graph().invoke(
        {"documents": ["income proof", "gym card"]})
    assert out["summary"] == "2 checked, 1 unknown"

@pytest.mark.parametrize("replies, tries, clean", [
    (["You are approved", "We are reviewing it"], 2, True),
    (["approved"] * 3, 3, False)])
def test_letter_loop_stops(monkeypatch, replies, tries, clean):
    model = FakeLLM(messages=iter(map(AIMessage, replies)))
    monkeypatch.setattr(letter, "get_llm", lambda: model)
    out = letter.build_graph().invoke({"facts": "f"})
    assert out["tries"] == tries
    assert (out["problem"] == "") is clean

def test_supervisor_cannot_skip_or_repeat(monkeypatch):
    class Stubborn:  # a model that always says "finish"
        def with_structured_output(self, shape):
            return RunnableLambda(lambda _: shape(next="finish"))
    monkeypatch.setattr(team, "get_llm", Stubborn)
    monkeypatch.setattr(team, "safe_run", lambda n, t: "ok")
    out = team.build_graph().invoke({"application_id": APP})
    assert out["done"] == ["documents", "eligibility"]
    assert out["outcome"] == "COMPLETE"

def test_a_failed_check_is_referred(monkeypatch):
    class Any:
        def with_structured_output(self, shape):
            return RunnableLambda(lambda _: shape(next="finish"))
    monkeypatch.setattr(team, "get_llm", Any)
    monkeypatch.setattr(team, "safe_run",
                        lambda n, t: f"CHECK FAILED: {n}")
    out = team.build_graph().invoke({"application_id": APP})
    assert out["outcome"].startswith("REFER")

def flaky(failures):
    calls = []
    def fetch(application_id):
        calls.append(1)
        if len(calls) <= failures:
            raise recovery.BureauDown()
        return 742
    return fetch, calls

@pytest.mark.parametrize("failures, status, attempts", [
    (2, "SCORED", 3), (5, "PARKED for manual follow-up", 3)])
def test_retry_then_dead_letter(monkeypatch, failures,
                                status, attempts):
    fetch, calls = flaky(failures)
    monkeypatch.setattr(recovery, "fetch_score", fetch)
    recovery.DEAD_LETTERS.clear()
    out = recovery.build_graph(wait=0).invoke(
        {"application_id": APP})
    assert (out["status"], len(calls)) == (status, attempts)
    assert len(recovery.DEAD_LETTERS) == (failures > 2)
