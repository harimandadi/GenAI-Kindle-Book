"""State design: what goes in, what comes out, what stays inside."""
from typing import Annotated, TypedDict
from langgraph.graph import StateGraph, START, END
from ch07_01_specialists import REQUIRED

def merge_documents(old, new):
    """Custom reducer: keep each document once, in order."""
    return list(dict.fromkeys([*old, *new]))

class Intake(TypedDict):        # what the caller sends
    application_id: str
    documents: Annotated[list, merge_documents]

class Report(TypedDict):        # what the caller gets back
    application_id: str
    missing: list

class LoanState(Intake, Report):
    checked_by: str             # internal working field

def check_documents(state: LoanState):
    missing = [d for d in REQUIRED if d not in state["documents"]]
    return {"missing": missing, "checked_by": "rules-v1"}

def build_graph():
    builder = StateGraph(LoanState, input_schema=Intake,
                         output_schema=Report)
    builder.add_node("check_documents", check_documents)
    builder.add_edge(START, "check_documents")
    builder.add_edge("check_documents", END)
    return builder.compile()

if __name__ == "__main__":
    print(build_graph().invoke({
        "application_id": "APP-2026-001",
        "documents": ["identity proof", "income proof"]}))
