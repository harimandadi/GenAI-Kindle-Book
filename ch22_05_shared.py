"""What the MCP server shares with the web service."""
from dataclasses import dataclass
from typing import Any
import loan_records as records
from ch18_01_postgres import open_pool
from ch18_03_records_pg import create_tables, use_postgres
from ch19_02_guard import RateLimit
from ch19_03_audit import PostgresAudit, SqliteAudit

REQUESTS = ("CREATE TABLE IF NOT EXISTS requests"
            "(id text PRIMARY KEY, message text)")

@dataclass
class Shared:
    save_request: Any      # (application_id, message)
    pending: Any           # requests waiting for an officer
    audit: Any             # who asked for what (Chapter 19)
    limiter: Any           # calls per user (Chapter 19)
    close: Any = lambda: None

def local(settings, audit_path="audit.db"):
    """One laptop: the same files the web service uses."""
    def save(application_id, message):
        records.run("INSERT OR REPLACE INTO requests VALUES (?, ?)",
                    application_id, message)

    def pending():
        return records.run("SELECT id, message FROM requests")[0]

    return Shared(save, pending, SqliteAudit(audit_path),
                  RateLimit(settings.rate_per_minute))

def connect(settings):
    """With DATABASE_URL, everything lives in Postgres."""
    if not settings.database_url:
        return local(settings)
    pool = open_pool(settings.database_url)
    create_tables(pool)
    use_postgres(pool)      # status is now read from Postgres
    with pool.connection() as db:
        db.execute(REQUESTS)

    def save(application_id, message):
        with pool.connection() as db:
            db.execute(
                "INSERT INTO requests VALUES (%s, %s) "
                "ON CONFLICT (id) DO UPDATE SET "
                "message = excluded.message",
                (application_id, message))

    def pending():
        with pool.connection() as db:
            rows = db.execute("SELECT id, message FROM requests "
                              "ORDER BY id").fetchall()
        return [(row["id"], row["message"]) for row in rows]

    return Shared(save, pending, PostgresAudit(pool),
                  RateLimit(settings.rate_per_minute), pool.close)
