"""Graphs for Agent Server. It adds persistence itself, so no
checkpointer is passed here."""
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
import loan_records as records
from ch07_01_specialists import APPLICATIONS
from ch12_08_agentic_rag import build_graph

def policy_qa():             # a factory: built when first used
    return build_graph()

class Report(TypedDict, total=False):
    waiting: list

def list_waiting(state: Report):
    return {"waiting": [
        case for case in APPLICATIONS
        if records.get_status(case)[0] == "WAITING"]}

builder = StateGraph(Report)
builder.add_node("list_waiting", list_waiting)
builder.add_edge(START, "list_waiting")
builder.add_edge("list_waiting", END)
waiting_report = builder.compile()
