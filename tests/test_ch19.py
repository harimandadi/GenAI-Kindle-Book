"""Chapter 19 checks. Database ones need TEST_DATABASE_URL."""
import asyncio
import os
import sqlite3
import uuid
from types import SimpleNamespace as NS
import httpx
import pytest
from ch19_02_guard import RateLimit, TooMany
from ch19_03_audit import PostgresAudit, SqliteAudit, verify
from ch19_05_erasure import erase, erase_traces
from test_ch18 import database, needs_db, note_graph, thread  # noqa

os.environ.setdefault("JWT_SECRET", "test-secret-" + "x" * 30)
import ch19_01_server_auth as server          # noqa: E402

def who(identity, role="customer"):
    return NS(user=NS(identity=identity), permissions=[role])

def run(handler, ctx, value):
    return asyncio.run(handler(ctx, value))

def test_bucket_refills():
    now = [0.0]
    limit = RateLimit(2, clock=lambda: now[0])
    limit.spend("a")
    limit.spend("a")
    with pytest.raises(TooMany) as refused:
        limit.spend("a")
    assert refused.value.seconds == 31
    now[0] = 30.0
    limit.spend("a")

def test_audit_detects_a_change(tmp_path):
    audit = SqliteAudit(str(tmp_path / "a.db"))
    for action in ("loan.approve", "loan.APPROVED"):
        audit.add("MGR-7", action, "APP-2026-001", "r1")
    assert verify(audit.rows())
    with sqlite3.connect(audit.path) as db:
        db.execute("UPDATE audit SET actor = 'MGR-9' WHERE n = 1")
    assert not verify(audit.rows())

def test_customer_gets_only_own_threads():
    value = {"metadata": {"owner": "C-2"}}
    assert run(server.own_threads, who("C-1"), value) == {
        "owner": "C-1"}
    assert value["metadata"]["owner"] == "C-1"

def test_customer_cannot_approve():
    policy = str(uuid.uuid5(server.GRAPHS, "policy_qa"))
    loan = str(uuid.uuid5(server.GRAPHS, "loan_review"))
    resume = {"assistant_id": loan, "kwargs": {
        "command": {"resume": {"approved": True}}}}
    assert run(server.guard_runs, who("C-1"), resume) is False
    assert run(server.guard_runs, who("C-1"),
               {"assistant_id": loan, "kwargs": {}}) is False
    assert run(server.guard_runs, who("C-1"), {
        "assistant_id": policy, "kwargs": {}}) == {"owner": "C-1"}
    assert run(server.no_state_edits, who("C-1"), {}) is False
    assert run(server.deny_by_default, who("C-1"), {}) is False
    boss = who("MGR-7", "manager")
    assert run(server.guard_runs, boss, resume) is True

def test_erase_asks_langsmith_by_user():
    seen = []

    def answer(request):
        seen.append((request.url.path, request.read()))
        return httpx.Response(200, json={})
    with httpx.Client(base_url="http://test",
                      transport=httpx.MockTransport(answer)) as http:
        erase_traces(http, "p1", "C-1")
    assert seen[0][0] == "/api/v1/runs/delete"
    assert b'"user_id"' in seen[0][1]

@needs_db
def test_what_encryption_covers(database, monkeypatch):
    from ch18_01_postgres import checkpointer
    monkeypatch.setenv("LANGGRAPH_AES_KEY", "k" * 32)
    pool, _ = database
    saver = checkpointer(pool)
    from typing import TypedDict
    from langgraph.graph import StateGraph, START

    class State(TypedDict):
        text: str
        items: list
    builder = StateGraph(State)
    builder.add_node("add", lambda s: {"items": ["IN-A-LIST"]})
    builder.add_edge(START, "add")
    graph = builder.compile(checkpointer=saver)
    graph.invoke({"text": "PLAIN-STRING"}, thread("C-1:e"))
    with pool.connection() as db:
        rows = db.execute("SELECT checkpoint::text AS c "
                          "FROM checkpoints").fetchall()
        blobs = db.execute("SELECT blob FROM checkpoint_blobs "
                           "WHERE blob IS NOT NULL").fetchall()
    assert not any(b"IN-A-LIST" in bytes(b["blob"]) for b in blobs)
    # the limit: a plain string stays readable in the JSON column
    assert any("PLAIN-STRING" in row["c"] for row in rows)

@needs_db
def test_erasure_removes_only_that_customer(database):
    pool, saver = database
    graph = note_graph(saver)
    for name in ("C-1:c1", "C-10:c1"):
        graph.invoke({"text": "x"}, thread(name))
    audit = PostgresAudit(pool)
    ok = httpx.MockTransport(lambda r: httpx.Response(200))
    with httpx.Client(base_url="http://t", transport=ok) as http:
        assert erase("C-1", pool, saver, audit, http, "p",
                     "MGR-7") == 1
    assert graph.get_state(thread("C-10:c1")).values
    assert verify(audit.rows())
