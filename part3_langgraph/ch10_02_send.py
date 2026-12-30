"""One worker per document, decided while the graph runs."""
import operator
from typing import Annotated, TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.types import Send
from ch07_01_specialists import REQUIRED

class FileState(TypedDict):
    documents: list
    results: Annotated[list, operator.add]
    summary: str

def assign(state: FileState):
    return [Send("verify", {"document": d})
            for d in state["documents"]]

def verify(task: dict):
    # A real system would call OCR or a verification service
    known = task["document"] in REQUIRED
    return {"results": [(task["document"], known)]}

def summarise(state: FileState):
    bad = [name for name, ok in state["results"] if not ok]
    return {"summary": f"{len(state['results'])} checked, "
                       f"{len(bad)} unknown"}

def build_graph():
    builder = StateGraph(FileState)
    builder.add_node("verify", verify)
    builder.add_node("summarise", summarise)
    builder.add_conditional_edges(START, assign, ["verify"])
    builder.add_edge("verify", "summarise")
    builder.add_edge("summarise", END)
    return builder.compile()

if __name__ == "__main__":
    result = build_graph().invoke({"documents": [
        "identity proof", "income proof", "gym card"]})
    print(result["summary"])
