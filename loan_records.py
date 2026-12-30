"""Trusted records shared by the chatbot and the loan graph."""
import sqlite3
from contextlib import closing
from ch07_01_specialists import APPLICATIONS, eligibility, missing

DB = "loan_records.db"
OWNERS = {"APP-2026-001": "C-1"}   # from your customer system
MANAGERS = {"MGR-7"}               # from your login system
SCHEMA = """
CREATE TABLE IF NOT EXISTS requests(id TEXT PRIMARY KEY, message);
CREATE TABLE IF NOT EXISTS status(id TEXT PRIMARY KEY, state, note);
CREATE TABLE IF NOT EXISTS approvals(id TEXT PRIMARY KEY, amount);
CREATE TABLE IF NOT EXISTS letters(id TEXT PRIMARY KEY);
"""

def run(sql, *values):
    """Run one statement; return (rows, number of rows changed)."""
    with closing(sqlite3.connect(DB)) as db, db:
        db.executescript(SCHEMA)
        cursor = db.execute(sql, values)
        return cursor.fetchall(), cursor.rowcount

def owns(customer_id, application_id):
    return OWNERS.get(application_id) == customer_id

def read_decision(answer):
    """(approved, approver), or None if the reply is unusable."""
    if not isinstance(answer, dict):
        return None
    approved, approver = answer.get("approved"), answer.get("approver")
    if type(approved) is not bool or approver not in MANAGERS:
        return None
    return approved, approver

def still_valid(application_id, amount):
    """Check the rules again, just before acting."""
    app = APPLICATIONS.get(application_id)
    return (app is not None and app["amount_inr"] == amount
            and not missing(application_id)
            and eligibility(application_id).startswith("ELIGIBLE"))

def set_status(application_id, state, note):
    run("INSERT OR REPLACE INTO status VALUES (?, ?, ?)",
        application_id, state, note)

def get_status(application_id):
    rows, _ = run("SELECT state, note FROM status WHERE id = ?",
                  application_id)
    return rows[0] if rows else ("NOT STARTED", "")

def record_approval(application_id, amount):
    run("INSERT OR IGNORE INTO approvals VALUES (?, ?)",
        application_id, amount)

def approved_amount(application_id):
    rows, _ = run("SELECT amount FROM approvals WHERE id = ?",
                  application_id)
    return rows[0][0] if rows else None

def release_letter(application_id):
    """True the first time only."""
    _, changed = run("INSERT OR IGNORE INTO letters VALUES (?)",
                     application_id)
    return changed == 1
