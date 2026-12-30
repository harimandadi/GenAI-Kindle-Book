"""Retry a flaky service; park what still fails (dead letters)."""
from typing import TypedDict
from langgraph.errors import NodeError
from langgraph.graph import StateGraph, START, END
from langgraph.types import RetryPolicy

DEAD_LETTERS = []   # use a database table or queue in production

class BureauDown(Exception):
    pass

def fetch_score(application_id):
    """Stands in for a credit bureau call."""
    return 742

class ScoreState(TypedDict):
    application_id: str
    cibil: int
    status: str

def credit_check(state: ScoreState):
    score = fetch_score(state["application_id"])
    return {"cibil": score, "status": "SCORED"}

def park(state: ScoreState, error: NodeError):
    DEAD_LETTERS.append({
        "application_id": state["application_id"],
        "node": error.node, "error": type(error.error).__name__})
    return {"status": "PARKED for manual follow-up"}

def build_graph(wait=1.0):
    builder = StateGraph(ScoreState)
    builder.add_node(
        "credit_check", credit_check,
        retry_policy=RetryPolicy(
            max_attempts=3, initial_interval=wait,
            retry_on=BureauDown),
        error_handler=park)
    builder.add_edge(START, "credit_check")
    builder.add_edge("credit_check", END)
    return builder.compile()

if __name__ == "__main__":
    result = build_graph().invoke(
        {"application_id": "APP-2026-001"})
    print(result["status"], result.get("cibil", ""))
