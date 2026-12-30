"""Chapter 14 checks. No account, key or network is needed."""
import json
from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_core.runnables import RunnableLambda
from langsmith import traceable, tracing_context
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import (
    InMemorySpanExporter)
import ch12_05_hybrid as hybrid
import ch12_08_agentic_rag as rag
import ch14_01_config as config
import ch14_02_recorder as rec
import ch14_03_redact as redact
import ch14_04_trace_rag as traced
import ch14_05_traceable as own
import ch14_06_sampling as sampling
import ch14_07_otel as otel
from test_ch12 import GOOD, RANK, Scripted, plan

def retriever():
    return hybrid.build_retriever(DeterministicFakeEmbedding(size=32))

def test_config_reports_a_missing_key():
    status = config.tracing_status({"LANGSMITH_TRACING": "true"})
    assert status["tracing"] and len(status["problems"]) == 2
    assert config.tracing_status({})["tracing"] is False

def test_rag_trace_has_one_root_and_thread_ids():
    client, recorder = rec.recording_client()
    model = Scripted(plan(), RANK, {"relevant": True}, GOOD)
    graph = rag.build_graph(retriever(), model)
    traced.ask(graph, "late fee?", "APP-2026-001", "t-1", client)
    found = list(rec.runs(recorder).values())
    roots = [r for r in found if not r.get("parent_run_id")]
    assert [r["name"] for r in roots] == ["policy_question"]
    assert {r["extra"]["metadata"]["thread_id"]
            for r in found} == {"t-1"}
    names = {r["name"] for r in found}
    assert {"prepare", "retrieve", "grade", "generate"} <= names

def test_own_functions_appear_nested():
    client, recorder = rec.recording_client()
    with tracing_context(client=client, enabled=True):
        own.check_request(retriever(), 450000)
    assert rec.tree(recorder).splitlines() == [
        "eligibility_answer [chain]",
        "  policy_search [retriever]",
        "  emi_limit_check [tool]"]
    search = next(r for r in rec.runs(recorder).values()
                  if r["name"] == "policy_search")
    assert set(search["outputs"]) == {"ids"}

def test_personal_data_is_not_sent():
    client, recorder = rec.recording_client(
        anonymizer=redact.create_anonymizer(redact.RULES))

    def fail(text):
        raise ValueError("no record for " + text)

    with tracing_context(client=client, enabled=True):
        try:
            RunnableLambda(fail).invoke(
                "ravi@example.com 9876543210",
                config={"metadata": {"by": "m@bank.example"}})
        except ValueError:
            pass
    sent = json.dumps(recorder.sent)
    for secret in ("ravi@", "9876543210", "m@bank"):
        assert secret not in sent
    assert "<email>" in sent

def test_tags_are_not_redacted():
    """A known gap: never put personal data in a tag."""
    client, recorder = rec.recording_client(
        anonymizer=redact.create_anonymizer(redact.RULES))
    with tracing_context(client=client, enabled=True):
        RunnableLambda(str).invoke(
            "x", config={"tags": ["ravi@example.com"]})
    assert "ravi@example.com" in json.dumps(recorder.sent)

def test_no_consent_means_no_trace():
    client, recorder = rec.recording_client()
    ask = traceable(str.upper)
    sampling.handle({"question": "q", "trace_consent": False},
                    ask, client)
    assert recorder.sent == []
    sampling.handle({"question": "q"}, ask, client)
    assert recorder.sent

def test_otel_span_records_counts():
    memory = InMemorySpanExporter()
    tracer, _ = otel.make_tracer(SimpleSpanProcessor(memory))
    otel.load_rates(tracer, [{"value": 2}, {"value": None}])
    span = memory.get_finished_spans()[0]
    assert span.attributes["rows.read"] == 2
    assert span.attributes["rows.loaded"] == 1

def test_otel_points_at_the_otel_path():
    exporter = otel.langsmith_exporter({"LANGSMITH_API_KEY": "k"})
    assert exporter._endpoint.endswith("/otel/v1/traces")


def test_context_reaches_child_runs():
    client, recorder = rec.recording_client()

    @traceable
    def child():
        return 1

    @traceable
    def parent():
        return child()

    with tracing_context(client=client, enabled=True):
        parent(langsmith_extra={"metadata": {"user_id": "U-1"}})
    found = [r["extra"]["metadata"] for r in rec.runs(recorder).values()]
    assert [m["user_id"] for m in found] == ["U-1", "U-1"]
