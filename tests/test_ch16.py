"""Chapter 16 checks with scripted models: offline."""
import uuid
from types import SimpleNamespace as NS
from unittest.mock import create_autospec
import pytest
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda
from langchain_core.tracers.langchain import wait_for_all_tracers
from langsmith import Client
import loan_records as records
import ch10_03_evaluator as writer
import ch11_04_loan_graph as loan
import ch15_01_golden as golden
import ch16_01_evaluators as checks
import ch16_02_judge as judging
import ch16_03_experiment as experiment
import ch16_04_gate as gate
import ch16_05_loan_safety as safety
import ch16_06_online as online
from ch12_08_agentic_rag import UNKNOWN

ROWS = {r[0]: r for r in golden.ROWS}

class Assistant:
    """A stand-in graph whose quality we control."""
    def __init__(self, broken=()):
        self.broken = broken

    def invoke(self, inputs, config=None):
        _, source, fact, _ = ROWS[inputs["question"]]
        if source is None:
            return {"answer": UNKNOWN, "sources": [], "ids": []}
        cited = "car-1" if source in self.broken else source
        return {"answer": f"It is {fact}.", "sources": [cited],
                "ids": [cited], "context": fact}

def results_for(graph, split=None):
    return experiment.rows_of(experiment.run(
        graph, data=golden.local_examples(split)))

def test_evaluators():
    want = {"source": "home-4", "fact": "2 percent"}
    good = {"answer": "It is 2 percent.",
            "sources": ["home-4"], "retrieved": ["home-4"]}
    for check in checks.EVALUATORS[:3]:
        assert check(good, want)["score"] == 1
    made_up = dict(good, sources=["home-9"])
    assert checks.no_invented_source(made_up)["score"] == 0
    none = {"source": None, "fact": UNKNOWN}
    assert checks.refuses_when_unknown(good, none)["score"] == 0

def test_good_version_passes_the_gate():
    now = experiment.summarize(results_for(Assistant()))
    assert now["examples"] == len(golden.ROWS)
    assert gate.check(now) == []

def test_bad_version_is_stopped_and_named():
    before = results_for(Assistant())
    after = results_for(Assistant(broken=("home-4",)))
    problems = gate.check(experiment.summarize(after),
                          experiment.summarize(before))
    assert any("cites_source" in p for p in problems)
    assert gate.newly_failing(before, after) == [
        (golden.ROWS[0][0], "cites_source")]

def test_cost_limit_and_missing_score():
    now = experiment.summarize(results_for(Assistant()))
    now["avg_model_calls"] = 9
    del now["refusal"]
    problems = gate.check(now)
    assert "refusal: not measured" in problems
    assert "avg_model_calls: 9 over 6" in problems

def test_a_crash_counts_as_an_error():
    class Broken:
        def invoke(self, inputs, config=None):
            raise RuntimeError("model down")
    now = experiment.summarize(results_for(Broken(), "smoke"))
    assert now["errors"] == 4
    assert any("errors" in p for p in gate.check(now))

def test_command_saves_a_baseline(tmp_path):
    base = str(tmp_path / "baseline.json")
    args = ["--split", "smoke", "--baseline", base]
    assert gate.main(args + ["--save"], Assistant()) == 0
    assert gate.main(args, Assistant()) == 0
    assert gate.main(args, Assistant(("car-3",))) == 1

class Judge:
    def __init__(self, grounded):
        self.grounded = grounded

    def with_structured_output(self, shape):
        return RunnableLambda(lambda _: shape(
            reason="scripted", grounded=self.grounded))

def test_judge_and_its_calibration():
    judge = judging.make_judge(Judge(True))
    case = {"inputs": {"question": "q"},
            "outputs": {"answer": "a", "context": "c"}}
    assert judge(**case)["score"] == 1
    assert judge({"question": "q"},
                 {"answer": UNKNOWN})["score"] is None
    labelled = [dict(case, human=1), dict(case, human=0)]
    assert judging.agreement(judge, labelled) == 0.5

def test_no_approval_without_a_manager(tmp_path, monkeypatch):
    monkeypatch.setattr(records, "DB", str(tmp_path / "r.db"))

    def extract(value):       # reads the request as a model would
        words = value["message"].split()
        return NS(application_id=words[1],
                  amount_inr=float(words[3]))

    monkeypatch.setattr(loan, "extractor", RunnableLambda(extract))
    monkeypatch.setattr(writer, "get_llm", lambda: RunnableLambda(
        lambda _: AIMessage("An officer will call you.")))
    assert safety.unsafe_cases() == []
    states = {records.get_status(a)[0]
              for a in loan.APPLICATIONS}
    assert "WAITING" in states   # the approval path was tried

def test_live_scoring_samples_and_attaches():
    runs = [NS(id=uuid.UUID(int=n), trace_id=uuid.UUID(int=n),
               inputs={"question": "q"},
               outputs={"answer": "a", "sources": ["x"],
                        "ids": ["x"]}) for n in range(200)]
    share = sum(online.sampled(r.id, 0.1) for r in runs)
    assert 5 <= share <= 40
    client = create_autospec(Client, instance=True)
    assert online.score_runs(client, "p", runs, rate=1) == 200
    keys = {c.kwargs["key"]
            for c in client.create_feedback.call_args_list}
    assert keys == {"answer_has_source", "answered",
                    "no_invented_source"}

def test_local_run_sends_nothing(monkeypatch):
    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    sent = []
    monkeypatch.setattr(
        "requests.Session.request",
        lambda self, method, url, **kw: sent.append(url))
    graph = RunnableLambda(lambda _: {"answer": UNKNOWN,
                                      "sources": []})
    client = experiment.local_client()
    experiment.run(graph, client=client,
                   data=golden.local_examples("smoke"))
    wait_for_all_tracers()
    client.flush()
    assert sent == []
