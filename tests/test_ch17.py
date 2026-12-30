"""Chapter 17 checks. No model, network or account is needed."""
import json
import logging
from contextlib import contextmanager
import jwt
import pytest
from fastapi.testclient import TestClient
from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_core.tracers.langchain import wait_for_all_tracers
from langgraph.checkpoint.memory import InMemorySaver
import ch11_04_loan_graph as loan
import ch12_05_hybrid as hybrid
import ch12_08_agentic_rag as rag
import ch14_02_recorder as rec
import ch14_03_redact as redact
import loan_records as records
from ch17_01_settings import load_settings
from ch17_02_identity import make_token, read_token
from ch17_03_api import Services, create_app
from ch17_06_client import ask
from ch18_02_locks import MemoryLocks
from ch19_02_guard import RateLimit
from ch19_03_audit import SqliteAudit
from test_ch12 import GOOD, RANK, Scripted, plan

SECRET = "test-secret-" + "x" * 30
TURN = (plan(), RANK, {"relevant": True}, GOOD)
LOAN = "/v1/applications/APP-2026-001"

@contextmanager
def service(tmp_path, monkeypatch, turns=1, rate=100, **env):
    monkeypatch.setattr(records, "DB", str(tmp_path / "r.db"))

    def no_writer():
        raise RuntimeError("no model in tests")
    monkeypatch.setattr(loan, "build_writer", no_writer)
    retriever = hybrid.build_retriever(
        DeterministicFakeEmbedding(size=32))
    settings = load_settings({"JWT_SECRET": SECRET, **env})
    services = Services(
        settings=settings,
        policy=rag.build_graph(retriever, Scripted(*TURN * turns),
                               InMemorySaver()),
        cases=loan.build_graph(InMemorySaver()),
        locks=MemoryLocks(), limiter=RateLimit(rate),
        audit=SqliteAudit(str(tmp_path / "audit.db")))
    with TestClient(create_app(services)) as client:
        client.services = services
        yield client

def auth(client, user="C-1", role="customer"):
    token = make_token(user, role, client.services.settings)
    return {"Authorization": f"Bearer {token}"}

def question(text="What is the late fee?", conversation="c1"):
    return {"text": text, "conversation_id": conversation}

def test_start_up_refuses_weak_settings():
    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        load_settings({"JWT_SECRET": "short"})
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        load_settings({"JWT_SECRET": SECRET,
                       "APP_ENV": "production"})

def test_token_rules():
    settings = load_settings({"JWT_SECRET": SECRET})
    old = make_token("C-1", "customer", settings, minutes=-1)
    forged = jwt.encode({"sub": "C-1", "role": "manager"},
                        "y" * 40, algorithm="HS256")
    for token in (old, forged, "nonsense"):
        with pytest.raises(jwt.PyJWTError):
            read_token(token, settings)

def test_no_token_is_401(tmp_path, monkeypatch):
    with service(tmp_path, monkeypatch) as client:
        assert client.post("/v1/questions",
                           json=question()).status_code == 401
        assert client.get("/healthz").status_code == 200

def test_question_and_stream(tmp_path, monkeypatch):
    with service(tmp_path, monkeypatch, turns=2) as client:
        reply = client.post("/v1/questions", json=question(),
                            headers=auth(client))
        assert reply.json()["sources"] == ["home-4"]
        token = auth(client)["Authorization"].split()[1]
        got = list(ask(client, token, "late fee?", "c2"))
        assert [name for name, _ in got] == ["progress"] * 4 + [
            "answer"]
        assert got[-1][1]["answer"] == "2 percent"

def test_bad_input_is_rejected(tmp_path, monkeypatch):
    with service(tmp_path, monkeypatch) as client:
        headers = auth(client)
        for body in (question("x" * 501),
                     question(conversation="../etc")):
            assert client.post("/v1/questions", json=body,
                               headers=headers).status_code == 422

def test_one_run_per_conversation(tmp_path, monkeypatch):
    with service(tmp_path, monkeypatch) as client:
        with client.services.locks.hold("C-1:c1"):
            for path in ("/v1/questions", "/v1/questions/stream"):
                reply = client.post(path, json=question(),
                                    headers=auth(client))
                assert reply.status_code == 409
        assert client.post("/v1/questions", json=question(),
                           headers=auth(client)).status_code == 200
        assert not client.services.locks.held      # released

def test_stream_error_hides_details(tmp_path, monkeypatch):
    with service(tmp_path, monkeypatch, turns=0) as client:
        reply = client.post("/v1/questions/stream", json=question(),
                            headers=auth(client))
        assert "event: error" in reply.text
        assert "IndexError" not in reply.text
        assert not client.services.locks.held

def test_loan_review_and_decision(tmp_path, monkeypatch):
    with service(tmp_path, monkeypatch) as client:
        customer = auth(client)
        manager = auth(client, "MGR-7", "manager")
        started = client.post(f"{LOAN}/review", json={},
                              headers=customer)
        assert started.json() == {"status": "WAITING"}
        yes = {"approved": True}
        assert client.post(f"{LOAN}/decision", json=yes,
                           headers=customer).status_code == 403
        assert client.post(f"{LOAN}/decision", json=yes,
                           headers=manager).json() == {
            "status": "APPROVED"}
        assert client.post(f"{LOAN}/decision", json=yes,
                           headers=manager).status_code == 409
        first, second = client.services.audit.rows()
        assert (first["actor"], first["action"]) == (
            "MGR-7", "loan.approve")
        assert second["action"] == "loan.APPROVED"

def test_other_customers_see_nothing(tmp_path, monkeypatch):
    with service(tmp_path, monkeypatch) as client:
        other = auth(client, "C-2")
        assert client.get(LOAN, headers=other).status_code == 404
        assert client.post(f"{LOAN}/review", json={},
                           headers=other).status_code == 404

def test_request_budget(tmp_path, monkeypatch):
    with service(tmp_path, monkeypatch, rate=2) as client:
        headers = auth(client)
        codes = [client.get(LOAN, headers=headers).status_code
                 for _ in range(3)]
        assert codes == [200, 200, 429]

def test_request_id_log_and_metrics(tmp_path, monkeypatch, caplog):
    with service(tmp_path, monkeypatch) as client:
        logger = logging.getLogger("loan")
        logger.addHandler(caplog.handler)
        reply = client.get("/healthz",
                           headers={"X-Request-ID": "abc-12345"})
        assert reply.headers["x-request-id"] == "abc-12345"
        odd = client.get("/healthz",
                         headers={"X-Request-ID": "a b<script>"})
        assert odd.headers["x-request-id"] != "a b<script>"
        assert "loan_requests_total" in client.get("/metrics").text
        logger.removeHandler(caplog.handler)
    assert any(r.fields["route"] == "/healthz"
               for r in caplog.records if hasattr(r, "fields"))

def test_trace_carries_ids_without_personal_data(
        tmp_path, monkeypatch):
    client_, recorder = rec.recording_client(
        anonymizer=redact.create_anonymizer(redact.RULES))
    with service(tmp_path, monkeypatch,
                 LANGSMITH_TRACING="true") as client:
        client.services.trace_client = client_
        reply = client.post(
            "/v1/questions", headers=auth(client),
            json=question("Late fee? Mail ravi@example.com"))
        wait_for_all_tracers()
        sent = json.dumps(recorder.sent)
        root = next(r for r in rec.runs(recorder).values()
                    if r.get("name") == "policy_question")
        metadata = root["extra"]["metadata"]
        assert metadata["user_id"] == "C-1"
        assert metadata["request_id"] == reply.headers[
            "x-request-id"]
        assert "ravi@example.com" not in sent
