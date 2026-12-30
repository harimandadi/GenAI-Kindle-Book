"""Exact numbers come from a table, not from similar text."""
import csv
import sqlite3
from typing import Literal
from ch12_01_etl import DOCS

def load_fees(folder=DOCS):
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.execute("CREATE TABLE fees(product, fee, value, unit)")
    with open(folder / "fees.csv", newline="") as f:
        rows = [tuple(r.values()) for r in csv.DictReader(f)]
    db.executemany("INSERT INTO fees VALUES (?, ?, ?, ?)", rows)
    return db

def lookup_fee(db, product: Literal["home", "car"],
               fee: Literal["processing", "late_emi"]):
    """A fixed query: the model supplies values, never SQL."""
    row = db.execute(
        "SELECT value, unit FROM fees WHERE product=? AND fee=?",
        (product, fee)).fetchone()
    if row is None:
        return "No such fee."
    return f"{product} {fee}: {row[0]} {row[1]} (fees.csv)"

if __name__ == "__main__":
    print(lookup_fee(load_fees(), "car", "late_emi"))
