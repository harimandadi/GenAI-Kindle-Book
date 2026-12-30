"""Build the services from the settings and serve the API."""
import sqlite3
import uvicorn
from langgraph.checkpoint.sqlite import SqliteSaver
from ch11_04_loan_graph import DB, build_graph as build_cases
from ch12_08_agentic_rag import build_graph as build_policy
from ch17_01_settings import load_settings
from ch17_03_api import Services, create_app
from ch18_01_postgres import checkpointer, open_pool
from ch18_02_locks import MemoryLocks, PostgresLocks
from ch18_03_records_pg import use_postgres
from ch19_02_guard import RateLimit
from ch19_03_audit import PostgresAudit, SqliteAudit

def build_services(settings):
    if settings.database_url:            # shared by all replicas
        pool = open_pool(settings.database_url)
        use_postgres(pool)
        saver = checkpointer(pool)
        lock_pool = open_pool(settings.database_url, 40)
        locks = PostgresLocks(lock_pool)
        closers = [pool.close, lock_pool.close]
        audit = PostgresAudit(pool)

        def database():
            with pool.connection() as db:
                db.execute("SELECT 1")
        checks = [database]
    else:                                # one laptop
        saver = SqliteSaver(
            sqlite3.connect(DB, check_same_thread=False))
        locks, checks, closers = MemoryLocks(), [], []
        audit = SqliteAudit("audit.db")
    return Services(
        settings=settings,
        policy=build_policy(checkpointer=saver),
        cases=build_cases(saver),
        locks=locks, audit=audit, checks=checks,
        closers=closers,
        limiter=RateLimit(settings.rate_per_minute))

def app():
    """uvicorn ch17_05_run:app --factory"""
    return create_app(build_services(load_settings()))

if __name__ == "__main__":
    uvicorn.run(app(), host="127.0.0.1", port=8000)
