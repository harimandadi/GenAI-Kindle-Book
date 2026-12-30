"""Chapter 15 checks. No account, key or network needed."""
import uuid
from types import SimpleNamespace as NS
from unittest.mock import create_autospec
import pytest
from langsmith import Client
import ch15_01_golden as golden
import ch15_02_feedback as feedback
import ch15_03_review_queue as review
import ch15_04_grow_dataset as grow
from ch12_08_agentic_rag import UNKNOWN

def fake_client(**values):
    """Checks every call against the real SDK signatures."""
    client = create_autospec(Client, instance=True)
    for name, value in values.items():
        getattr(client, name).return_value = value
    return client

def run_of(answer="x", error=None, question="q"):
    return NS(id=uuid.uuid4(), error=error,
              inputs={"question": question},
              outputs={"answer": answer})

def test_golden_set_is_sound():
    rows = golden.records()
    assert len({r["id"] for r in rows}) == len(rows)
    assert any(not r["metadata"]["answerable"] for r in rows)
    assert len(golden.local_examples("smoke")) == 4

def test_push_adds_only_what_is_missing():
    old = golden.records()[0]["id"]
    client = fake_client(has_dataset=True,
                         list_examples=[NS(id=old)])
    assert golden.push(client) == len(golden.ROWS) - 1
    client.create_dataset.assert_not_called()

class Graph:
    def invoke(self, inputs, config):
        return {"answer": "2 percent", "sources": ["home-4"]}

def test_feedback_is_owned_and_redacted():
    client = fake_client()
    reply = feedback.ask(Graph(), "late fee?", "C-1")
    owners = {reply["run_id"]: "C-1"}
    with pytest.raises(feedback.NotYourRun):
        feedback.record_feedback(
            client, "p", owners, "C-2", reply["run_id"], True)
    feedback.record_feedback(
        client, "p", owners, "C-1", reply["run_id"], False,
        "mail me at ravi@example.com")
    sent = client.create_feedback.call_args.kwargs
    assert sent["score"] == 0
    assert sent["comment"] == "mail me at <email>"

def test_queue_is_created_once():
    client = fake_client(list_annotation_queues=iter([]),
                         list_feedback_configs=[],
                         create_annotation_queue=NS(id="q1"))
    assert review.ensure_queue(client) == "q1"
    assert client.create_feedback_config.call_count == 2
    client = fake_client(
        list_annotation_queues=iter([NS(id="q1")]))
    assert review.ensure_queue(client) == "q1"
    client.create_annotation_queue.assert_not_called()

def test_worst_answers_are_reviewed_first():
    fine, lost, bad = run_of(), run_of(UNKNOWN), run_of()
    chosen = review.pick([fine, lost, bad], {bad.id: 0},
                         sample=0)
    assert [run_id for run_id, _ in chosen] == [bad.id, lost.id]

def test_only_reviewed_failures_become_examples():
    client = fake_client(list_examples=[])
    pairs = [
        (run_of(question="Fee for ravi@example.com?"),
         {"source": "home-4", "fact": "2 percent"}),
        (run_of(question="Unfinished?"), {}),
    ]
    assert grow.add_reviewed(client, pairs) == 1
    row = client.create_examples.call_args.kwargs["examples"][0]
    assert row["inputs"]["question"] == "Fee for <email>?"
