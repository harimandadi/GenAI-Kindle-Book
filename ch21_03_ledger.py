"""What did each team spend today, and may it spend more?"""
import sqlite3
from contextlib import closing
from datetime import date
from langchain_core.callbacks import BaseCallbackHandler
from prometheus_client import Counter

TOKENS = Counter("llm_tokens_total", "Tokens", ["tenant", "kind"])
COST = Counter("llm_cost_usd_total", "Estimated cost", ["tenant"])
# (input, cached input, output) USD per million tokens.
# MADE-UP numbers: replace with the rates on your contract.
PRICES = {"default": (1.00, 0.10, 4.00)}

class OverBudget(Exception):
    pass

def cost_of(usage, model="default"):
    fresh_rate, cached_rate, out_rate = PRICES.get(
        model, PRICES["default"])
    cached = usage.get("input_token_details", {}).get(
        "cache_read", 0)
    return ((usage["input_tokens"] - cached) * fresh_rate
            + cached * cached_rate
            + usage["output_tokens"] * out_rate) / 1_000_000

class Meter(BaseCallbackHandler):
    """Adds up every model call made inside one request."""
    def __init__(self, tenant):
        self.tenant, self.usd = tenant, 0.0

    def on_llm_end(self, response, **kwargs):
        message = getattr(response.generations[0][0],
                          "message", None)
        usage = getattr(message, "usage_metadata", None)
        if not usage:
            return
        spent = cost_of(usage, message.response_metadata.get(
            "model_name", "default"))
        self.usd += spent
        COST.labels(self.tenant).inc(spent)
        for kind in ("input", "output"):
            TOKENS.labels(self.tenant, kind).inc(
                usage[f"{kind}_tokens"])

class Ledger:
    """Daily spend per tenant. Reserve first, settle after."""
    def __init__(self, path, budgets, today=None):
        self.path, self.budgets = path, budgets
        self.today = today or (lambda: date.today().isoformat())
        with closing(self.connect()) as db:
            db.execute("CREATE TABLE IF NOT EXISTS spend("
                       "tenant, day, usd REAL, "
                       "PRIMARY KEY(tenant, day))")

    def connect(self):
        return sqlite3.connect(
            self.path, isolation_level=None, timeout=10)

    def add(self, db, tenant, day, usd):
        db.execute("INSERT INTO spend VALUES (?, ?, ?) "
                   "ON CONFLICT(tenant, day) "
                   "DO UPDATE SET usd = usd + excluded.usd",
                   (tenant, day, usd))

    def spent(self, db, tenant, day):
        row = db.execute("SELECT usd FROM spend WHERE tenant = ? "
                         "AND day = ?", (tenant, day)).fetchone()
        return row[0] if row else 0.0

    def reserve(self, tenant, estimate):
        day = self.today()
        with closing(self.connect()) as db:
            db.execute("BEGIN IMMEDIATE")   # one writer at a time
            total = self.spent(db, tenant, day) + estimate
            if total > self.budgets.get(tenant, 0):
                db.execute("ROLLBACK")
                raise OverBudget(tenant)
            self.add(db, tenant, day, estimate)
            db.execute("COMMIT")
        return day

    def settle(self, tenant, day, estimate, actual):
        with closing(self.connect()) as db:
            self.add(db, tenant, day, actual - estimate)

def metered(ledger, tenant, estimate, run):
    """run(config) is your graph or agent call."""
    day = ledger.reserve(tenant, estimate)
    meter = Meter(tenant)
    try:
        return run({"callbacks": [meter]})
    finally:
        ledger.settle(tenant, day, estimate, meter.usd)
