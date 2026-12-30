"""First graph: two steps, no model, so you can see the flow."""
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from ch06_01_workflow import check_rules

class LoanState(TypedDict):
    application_id: str
    amount_inr: float
    outcome: str
    note: str

def check(state: LoanState):
    return {"outcome": check_rules(state["application_id"],
                                   state["amount_inr"])}

def write_note(state: LoanState):
    return {"note": f"{state['application_id']}: {state['outcome']}"}

def build_graph():
    builder = StateGraph(LoanState)
    builder.add_node("check", check)
    builder.add_node("write_note", write_note)
    builder.add_edge(START, "check")
    builder.add_edge("check", "write_note")
    builder.add_edge("write_note", END)
    return builder.compile()

if __name__ == "__main__":
    result = build_graph().invoke(
        {"application_id": "APP-2026-001", "amount_inr": 500000})
    print(result["note"])
