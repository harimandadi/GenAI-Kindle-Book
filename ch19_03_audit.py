"""An append-only audit trail with a hash chain."""
import hashlib
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone

FIELDS = ("at", "actor", "action", "subject", "detail", "previous")
ADD = ("INSERT INTO audit({}, hash) VALUES ({})")

def seal(row):
    text = json.dumps([row[name] for name in FIELDS])
    return hashlib.sha256(text.encode()).hexdigest()

def new_row(actor, action, subject, detail, previous):
    at = datetime.now(timezone.utc).isoformat()
    row = dict(zip(FIELDS, (at, actor, action, subject,
                            detail, previous)))
    return row, seal(row)

def verify(rows):
    """True if no row was changed or removed from the middle."""
    previous = ""
    for row in rows:
        if row["previous"] != previous or seal(row) != row["hash"]:
            return False
        previous = row["hash"]
    return True

class SqliteAudit:
    def __init__(self, path):
        self.path = path
        with closing(self.open()) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS audit(n INTEGER PRIMARY "
                "KEY, at, actor, action, subject, detail, previous, "
                "hash)")

    def open(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        return db

    def add(self, actor, action, subject, detail):
        with closing(self.open()) as db, db:
            db.execute("BEGIN IMMEDIATE")      # one writer at a time
            last = db.execute("SELECT hash FROM audit "
                              "ORDER BY n DESC LIMIT 1").fetchone()
            row, mark = new_row(actor, action, subject, detail,
                                last["hash"] if last else "")
            db.execute(ADD.format(", ".join(FIELDS),
                                  ", ".join("?" * 7)),
                       (*row.values(), mark))

    def rows(self):
        with closing(self.open()) as db:
            return [dict(r) for r in db.execute(
                "SELECT * FROM audit ORDER BY n")]

class PostgresAudit:
    def __init__(self, pool):
        self.pool = pool

    def add(self, actor, action, subject, detail):
        with self.pool.connection() as db, db.transaction():
            db.execute("SELECT pg_advisory_xact_lock("
                       "hashtext('audit'))")
            last = db.execute("SELECT hash FROM audit "
                              "ORDER BY n DESC LIMIT 1").fetchone()
            row, mark = new_row(actor, action, subject, detail,
                                last["hash"] if last else "")
            db.execute(ADD.format(", ".join(FIELDS),
                                  ", ".join(["%s"] * 7)),
                       (*row.values(), mark))

    def rows(self):
        with self.pool.connection() as db:
            return db.execute(
                "SELECT * FROM audit ORDER BY n").fetchall()
