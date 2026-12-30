"""A person corrects extracted data; bad input is asked again."""
from typing import TypedDict
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import StateGraph, START, END
from langgraph.types import Command, interrupt

class ReviewState(TypedDict):
    amount_inr: float
    error: str

def review_amount(state: ReviewState):
    answer = interrupt({"check_amount": state["amount_inr"],
                        "error": state.get("error", "")})
    try:
        amount = float(answer)
    except (TypeError, ValueError):
        return {"error": "Enter a number."}
    if not 0 < amount <= 10_000_000:
        return {"error": "Amount is out of range."}
    return {"amount_inr": amount, "error": ""}

def ask_again(state: ReviewState):
    return "review_amount" if state["error"] else END

def build_graph():
    builder = StateGraph(ReviewState)
    builder.add_node("review_amount", review_amount)
    builder.add_edge(START, "review_amount")
    builder.add_conditional_edges("review_amount", ask_again,
                                  ["review_amount", END])
    return builder.compile(checkpointer=InMemorySaver())

if __name__ == "__main__":
    graph = build_graph()
    config = {"configurable": {"thread_id": "review-1"}}
    result = graph.invoke({"amount_inr": 5000000}, config)
    while result.get("__interrupt__"):
        print(result["__interrupt__"][0].value)
        result = graph.invoke(
            Command(resume=input("Correct amount: ")), config)
    print("Saved amount:", result["amount_inr"])
