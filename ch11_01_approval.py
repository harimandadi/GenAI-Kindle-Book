"""Pause the graph until a loan manager decides."""
from typing import Literal, TypedDict
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import StateGraph, START, END
from langgraph.types import Command, interrupt
from loan_records import read_decision

APPROVED = {}   # application_id -> approver

class ApprovalState(TypedDict):
    application_id: str
    amount_inr: float
    approver: str
    error: str
    status: str

def ask_manager(state: ApprovalState) -> Command[
        Literal["ask_manager", "record", "reject"]]:
    answer = interrupt({"application_id": state["application_id"],
                        "amount_inr": state["amount_inr"],
                        "error": state.get("error", "")})
    decision = read_decision(answer)
    if decision is None:  # unusable reply: ask again
        return Command(goto="ask_manager",
                       update={"error": "Invalid reply."})
    approved, approver = decision
    return Command(goto="record" if approved else "reject",
                   update={"approver": approver})

def record(state: ApprovalState):
    # Safe to repeat: the same application is stored once
    APPROVED.setdefault(state["application_id"], state["approver"])
    return {"status": "APPROVED"}

def reject(state: ApprovalState):
    return {"status": "REJECTED"}

def build_graph(checkpointer=None):
    builder = StateGraph(ApprovalState)
    builder.add_node("ask_manager", ask_manager)
    builder.add_node("record", record)
    builder.add_node("reject", reject)
    builder.add_edge(START, "ask_manager")
    builder.add_edge("record", END)
    builder.add_edge("reject", END)
    return builder.compile(
        checkpointer=checkpointer or InMemorySaver())

if __name__ == "__main__":
    graph = build_graph()
    config = {"configurable": {"thread_id": "APP-2026-001"}}
    paused = graph.invoke({"application_id": "APP-2026-001",
                           "amount_inr": 500000}, config)
    print(paused["__interrupt__"][0].value)
    ok = input("approve? (y/n): ").strip().lower() == "y"
    done = graph.invoke(Command(resume={
        "approved": ok, "approver": "MGR-7"}), config)
    print(done["status"])
