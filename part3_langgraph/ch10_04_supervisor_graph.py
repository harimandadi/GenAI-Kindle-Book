"""A supervisor graph: one node chooses, workers report back."""
import operator
from typing import Annotated, Literal, TypedDict
from pydantic import BaseModel
from langgraph.graph import StateGraph, START, END
from langgraph.types import Command
from llm_factory import get_llm
from ch07_01_specialists import safe_run

WORKERS = ("documents", "eligibility")

class Route(BaseModel):
    next: Literal["documents", "eligibility", "finish"]

class TeamState(TypedDict):
    application_id: str
    reports: Annotated[list, operator.add]
    done: Annotated[list, operator.add]
    failed: Annotated[list, operator.add]
    outcome: str

def build_graph():
    router = get_llm().with_structured_output(Route)

    def supervisor(state: TeamState) -> Command[
            Literal["documents", "eligibility", "__end__"]]:
        left = [w for w in WORKERS if w not in state.get("done", [])]
        if not left:
            bad = state.get("failed")
            return Command(goto=END, update={"outcome": (
                "REFER: a check failed" if bad else "COMPLETE")})
        choice = router.invoke(
            f"Checks left: {left}. Reports so far: "
            f"{state.get('reports', [])}. Pick the next one.").next
        # Code has the last word: no repeats, no early finish
        return Command(goto=choice if choice in left else left[0])

    def worker(name):
        def run(state: TeamState) -> Command[Literal["supervisor"]]:
            report = safe_run(name,
                              f"Check {state['application_id']}.")
            bad = report.startswith("CHECK FAILED")
            return Command(goto="supervisor", update={
                "reports": [f"{name}: {report}"], "done": [name],
                "failed": [name] if bad else []})
        return run

    builder = StateGraph(TeamState)
    builder.add_node("supervisor", supervisor)
    for name in WORKERS:
        builder.add_node(name, worker(name))
    builder.add_edge(START, "supervisor")
    return builder.compile()

if __name__ == "__main__":
    result = build_graph().invoke(
        {"application_id": "APP-2026-001"},
        {"recursion_limit": 10})
    print(*result["reports"], result["outcome"], sep="\n")
