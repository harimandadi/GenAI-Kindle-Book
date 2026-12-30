"""Chapter 18 checks. Set TEST_DATABASE_URL to an EMPTY test
database to run the Postgres ones; they are skipped otherwise."""
import os
from typing import TypedDict
import pytest
from langgraph.graph import StateGraph, START
from ch18_02_locks import Busy, MemoryLocks, PostgresLocks
from ch18_04_jobs import prune_chats, run_once, waiting_approvals
from ch18_05_server_cron import utc_cron

URL = os.environ.get("TEST_DATABASE_URL")
needs_db = pytest.mark.skipif(not URL, reason="no test database")

@pytest.fixture
def database():
    from ch18_01_postgres import checkpointer, open_pool
    from ch18_03_records_pg import create_tables
    with open_pool(URL, 4) as pool:
        saver = checkpointer(pool)
        saver.setup()
        create_tables(pool)
        with pool.connection() as db:
            db.execute(
                "TRUNCATE checkpoints, checkpoint_blobs, "
                "checkpoint_writes, status, approvals, letters, "
                "audit")
        yield pool, saver

class Note(TypedDict):
    text: str

def note_graph(saver):
    builder = StateGraph(Note)
    builder.add_node("keep", lambda state: {})
    builder.add_edge(START, "keep")
    return builder.compile(checkpointer=saver)

def thread(name):
    return {"configurable": {"thread_id": name}}

def test_lock_is_exclusive():
    locks = MemoryLocks()
    with locks.hold("a"):
        with pytest.raises(Busy):
            with locks.hold("a"):
                pass
        assert run_once(locks, "x", lambda: 1) == 1
    with locks.hold("job:x"):
        assert run_once(locks, "x", lambda: 1) == "skipped"

def test_cron_is_utc():
    assert utc_cron(9, 0) == "30 3 * * *"      # India, UTC+05:30

@needs_db
def test_state_survives_a_restart(database):
    pool, saver = database
    note_graph(saver).invoke({"text": "hello"}, thread("t1"))
    again = note_graph(saver).get_state(thread("t1"))
    assert again.values["text"] == "hello"

@needs_db
def test_lock_works_across_connections(database):
    pool, _ = database
    first, second = PostgresLocks(pool), PostgresLocks(pool)
    with first.hold("C-1:c1"):
        with pytest.raises(Busy):
            with second.hold("C-1:c1"):
                pass
    with second.hold("C-1:c1"):
        pass

@needs_db
def test_records_in_postgres(database, monkeypatch):
    import loan_records as records
    from ch18_03_records_pg import use_postgres
    pool, _ = database
    for name in ("set_status", "get_status", "record_approval",
                 "approved_amount", "release_letter"):
        monkeypatch.setattr(records, name, getattr(records, name))
    use_postgres(pool)
    records.set_status("APP-2026-001", "WAITING", "manager")
    assert records.get_status("APP-2026-001") == (
        "WAITING", "manager")
    assert waiting_approvals(pool) == ["APP-2026-001"]
    records.record_approval("APP-2026-001", 500000)
    assert records.approved_amount("APP-2026-001") == 500000
    assert records.release_letter("APP-2026-001") is True
    assert records.release_letter("APP-2026-001") is False

@needs_db
def test_prune_keeps_loan_cases(database):
    pool, saver = database
    graph = note_graph(saver)
    for name in ("C-1:c1", "APP-2026-001"):
        graph.invoke({"text": "x"}, thread(name))
    assert prune_chats(pool, saver, days=30) == 0
    assert prune_chats(pool, saver, days=-1) == 1
    assert not graph.get_state(thread("C-1:c1")).values
    assert graph.get_state(thread("APP-2026-001")).values
