"""Routing: the path depends on what the code finds."""
import operator
from typing import Annotated, TypedDict
from langgraph.graph import StateGraph, START, END
from ch06_01_workflow import check_rules

class LoanState(TypedDict):
    application_id: str
    amount_inr: float
    outcome: str
    trail: Annotated[list, operator.add]  # reducer: append

def check(state: LoanState):
    outcome = check_rules(state["application_id"],
                          state["amount_inr"])
    return {"outcome": outcome, "trail": ["checked"]}

def send_to_manager(state: LoanState):
    return {"trail": ["sent to manager"]}

def refer(state: LoanState):
    return {"trail": ["referred"]}

def choose_path(state: LoanState):
    if state["outcome"].startswith("ELIGIBLE"):
        return "send_to_manager"
    return "refer"

def build_graph():
    builder = StateGraph(LoanState)
    builder.add_node("check", check)
    builder.add_node("send_to_manager", send_to_manager)
    builder.add_node("refer", refer)
    builder.add_edge(START, "check")
    builder.add_conditional_edges(
        "check", choose_path, ["send_to_manager", "refer"])
    builder.add_edge("send_to_manager", END)
    builder.add_edge("refer", END)
    return builder.compile()

if __name__ == "__main__":
    graph = build_graph()
    for amount in (400000, 900000):
        result = graph.invoke({"application_id": "APP-2026-001",
                               "amount_inr": amount})
        print(amount, result["trail"])
