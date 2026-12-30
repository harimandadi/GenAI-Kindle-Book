"""Part 3 project: one loan case, from request to decision."""
import operator
import sys
from typing import Annotated, Literal, TypedDict
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.errors import NodeError
from langgraph.graph import StateGraph, START, END
from langgraph.types import Command, RetryPolicy, interrupt
import ch10_05_recovery as bureau
import loan_records as records
from ch02_lcel_structured_output import chain as extractor
from ch07_01_specialists import APPLICATIONS
from ch10_01_parallel import check_documents, check_rules_node
from ch10_03_evaluator import build_graph as build_writer

DB = "loan_cases.db"

class LoanState(TypedDict, total=False):
    application_id: str
    message: str        # the customer's own words
    amount_inr: float   # from our records, not from the message
    findings: Annotated[list, operator.add]
    approver: str
    reason: str
    error: str
    status: str
    letter: str

def intake(state: LoanState):
    case = state["application_id"]
    app = APPLICATIONS.get(case)
    if app is None:
        return {"reason": "unknown application"}
    if state.get("message"):
        loan = extractor.invoke({"message": state["message"]})
        if (loan.application_id, loan.amount_inr) != (
                case, app["amount_inr"]):
            return {"reason": "request differs from our record"}
    return {"amount_inr": app["amount_inr"]}

def after_intake(state: LoanState):
    if state.get("reason"):
        return "refer"
    return ["documents", "rules"]   # both run in parallel

def checked(state: LoanState):
    return {}                       # the two checks join here

def all_passed(state: LoanState):
    return all(passed for _, passed, _ in state["findings"])

def credit(state: LoanState):
    score = bureau.fetch_score(state["application_id"])
    return {"findings": [["credit", score >= 700, f"score {score}"]]}

def credit_failed(state: LoanState, error: NodeError) -> Command[
        Literal["refer"]]:
    bureau.park(state, error)       # dead letter list
    return Command(goto="refer",
                   update={"reason": "credit bureau unavailable"})

def manager(state: LoanState) -> Command[
        Literal["manager", "record", "refer"]]:
    case = state["application_id"]
    records.set_status(case, "WAITING", "for a loan manager")
    answer = interrupt({
        "application_id": case, "amount_inr": state["amount_inr"],
        "findings": state["findings"],
        "error": state.get("error", "")})
    decision = records.read_decision(answer)
    if decision is None:
        return Command(goto="manager",
                       update={"error": "Invalid reply."})
    approved, approver = decision
    if not approved:
        return Command(goto="refer",
                       update={"reason": "manager rejected"})
    return Command(goto="record", update={"approver": approver})

def record(state: LoanState) -> Command[
        Literal["letter", "refer"]]:
    case, amount = state["application_id"], state["amount_inr"]
    if not records.still_valid(case, amount):
        return Command(goto="refer", update={
            "reason": "record changed while waiting"})
    records.record_approval(case, amount)
    return Command(goto="letter")

def letter(state: LoanState):
    try:
        note = build_writer().invoke({"facts": (
            "review is complete; an officer will call to sign")})
        text = "" if note["problem"] else note["draft"]
    except Exception:   # the decision stands without the model
        text = ""
    text = text or "A loan officer will contact you."
    records.set_status(state["application_id"], "APPROVED", text)
    return {"status": "APPROVED", "letter": text}

def refer(state: LoanState):
    reason = state.get("reason") or "; ".join(
        f"{name}: {detail}"
        for name, passed, detail in state["findings"] if not passed)
    records.set_status(state["application_id"], "REFERRED", reason)
    return {"status": "REFERRED", "reason": reason}

def build_graph(checkpointer=None, wait=1.0):
    builder = StateGraph(LoanState)
    builder.add_node("intake", intake)
    builder.add_node("documents", check_documents)
    builder.add_node("rules", check_rules_node)
    builder.add_node("checked", checked)
    builder.add_node(
        "credit", credit, error_handler=credit_failed,
        retry_policy=RetryPolicy(
            max_attempts=3, initial_interval=wait,
            retry_on=bureau.BureauDown))
    for node in (manager, record, letter, refer):
        builder.add_node(node.__name__, node)
    builder.add_edge(START, "intake")
    builder.add_conditional_edges(
        "intake", after_intake, ["documents", "rules", "refer"])
    builder.add_edge(["documents", "rules"], "checked")
    builder.add_conditional_edges(
        "checked",
        lambda s: "credit" if all_passed(s) else "refer",
        ["credit", "refer"])
    builder.add_conditional_edges(
        "credit",
        lambda s: "manager" if all_passed(s) else "refer",
        ["manager", "refer"])
    builder.add_edge("letter", END)
    builder.add_edge("refer", END)
    return builder.compile(checkpointer=checkpointer)

def config_for(application_id):
    return {"configurable": {"thread_id": application_id}}

def start(graph, application_id, message=""):
    """Start a case, or continue the one that already exists."""
    config = config_for(application_id)
    saved = graph.get_state(config)
    if saved.interrupts:
        return {"__interrupt__": saved.interrupts}
    if saved.next:                       # stopped half-way
        return graph.invoke(None, config)
    if saved.values.get("status"):
        return saved.values              # never run twice
    return graph.invoke({"application_id": application_id,
                         "message": message}, config)

def decide(graph, application_id, approved, approver):
    """The manager's screen calls this."""
    config = config_for(application_id)
    if not graph.get_state(config).interrupts:
        return None                      # nothing is waiting
    return graph.invoke(Command(resume={
        "approved": approved, "approver": approver}), config)

# For LangGraph Studio: the local server adds its own persistence
graph = build_graph()

if __name__ == "__main__":
    case = sys.argv[1] if len(sys.argv) > 1 else "APP-2026-001"
    with SqliteSaver.from_conn_string(DB) as saver:
        app = build_graph(saver)
        result = start(app, case)
        if result.get("__interrupt__"):
            print(result["__interrupt__"][0].value)
            ok = input("approve? (y/n): ").strip().lower() == "y"
            result = decide(app, case, ok, "MGR-7")
        print(result["status"], result.get("reason", ""))
