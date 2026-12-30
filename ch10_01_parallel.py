"""Two independent checks run in the same step, then join."""
import operator
from typing import Annotated, TypedDict
from langgraph.graph import StateGraph, START, END
from ch07_01_specialists import eligibility, missing

class CheckState(TypedDict):
    application_id: str
    findings: Annotated[list, operator.add]
    decision: str

def check_documents(state: CheckState):
    gaps = missing(state["application_id"])
    detail = "missing " + ", ".join(gaps) if gaps else "complete"
    return {"findings": [["documents", not gaps, detail]]}

def check_rules_node(state: CheckState):
    outcome = eligibility(state["application_id"])
    passed = outcome.startswith("ELIGIBLE")
    return {"findings": [["rules", passed, outcome]]}

def decide(state: CheckState):
    good = all(passed for _, passed, _ in state["findings"])
    return {"decision": "FORWARD" if good else "REFER"}

def build_graph():
    builder = StateGraph(CheckState)
    builder.add_node("documents", check_documents)
    builder.add_node("rules", check_rules_node)
    builder.add_node("decide", decide)
    builder.add_edge(START, "documents")   # fan out
    builder.add_edge(START, "rules")
    builder.add_edge(["documents", "rules"], "decide")  # fan in
    builder.add_edge("decide", END)
    return builder.compile()

if __name__ == "__main__":
    result = build_graph().invoke(
        {"application_id": "APP-2026-001"})
    for name, passed, detail in sorted(result["findings"]):
        print(name, passed, detail)
    print(result["decision"])
