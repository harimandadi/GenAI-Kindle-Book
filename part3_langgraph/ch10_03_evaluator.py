"""Write, check in code, rewrite: a loop with a hard stop."""
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from llm_factory import get_llm

BANNED = ("guarantee", "approved", "definitely")
MAX_TRIES = 3

class LetterState(TypedDict):
    facts: str
    draft: str
    problem: str
    tries: int

def review(draft):
    found = [w for w in BANNED if w in draft.lower()]
    return f"remove: {', '.join(found)}" if found else ""

def build_graph():
    model = get_llm()

    def write(state: LetterState):
        prompt = ("Write a two-line status note to a loan "
                  f"applicant. Facts: {state['facts']}")
        if state.get("problem"):
            prompt += f"\nFix this: {state['problem']}"
        draft = model.invoke(prompt).text
        return {"draft": draft, "problem": review(draft),
                "tries": state.get("tries", 0) + 1}

    def next_step(state: LetterState):
        if not state["problem"] or state["tries"] >= MAX_TRIES:
            return END
        return "write"

    builder = StateGraph(LetterState)
    builder.add_node("write", write)
    builder.add_edge(START, "write")
    builder.add_conditional_edges("write", next_step,
                                  ["write", END])
    return builder.compile()

if __name__ == "__main__":
    result = build_graph().invoke(
        {"facts": "documents complete, waiting for manager"})
    if result["problem"]:
        print("Send to a person:", result["problem"])
    else:
        print(result["draft"])
