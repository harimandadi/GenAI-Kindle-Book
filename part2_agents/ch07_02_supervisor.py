"""Supervisor: one agent delegates to three specialists."""
from langchain.agents import create_agent
from langchain.agents.middleware import (
    HumanInTheLoopMiddleware, ModelCallLimitMiddleware,
    PIIMiddleware, ToolCallLimitMiddleware)
from langchain.tools import tool, ToolRuntime
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command
from llm_factory import get_llm
from ch07_01_specialists import safe_run, missing, eligibility

@tool
def ask_document_agent(application_id: str) -> str:
    """Ask which documents are missing for an application."""
    return safe_run(
        "documents", f"Which documents are missing for {application_id}?")

@tool
def ask_policy_agent(question: str) -> str:
    """Ask a question about the loan policy."""
    return safe_run("policy", question)

@tool
def ask_eligibility_agent(application_id: str) -> str:
    """Ask whether an application passes the loan rules."""
    return safe_run(
        "eligibility", f"Check application {application_id}.")

def failed_checks(messages):
    """Checks whose most recent attempt failed."""
    latest = {m.name: m.text for m in messages
              if m.type == "tool"
              and m.name in ("ask_document_agent",
                             "ask_eligibility_agent")}
    return [n for n, t in latest.items()
            if t.startswith("CHECK FAILED")]

@tool
def approve_loan(application_id: str, runtime: ToolRuntime) -> str:
    """Approve a loan application. A human confirms first."""
    # Code re-checks: a specialist's words never approve a loan
    if failed_checks(runtime.state["messages"]):
        return "Not approved: a check failed. Run it again."
    if missing(application_id):
        return "Not approved: documents are missing."
    if not eligibility(application_id).startswith("ELIGIBLE"):
        return "Not approved: outside policy limits."
    return f"{application_id} approved."

def build_supervisor():
    return create_agent(
        model=get_llm(),
        tools=[ask_document_agent, ask_policy_agent,
               ask_eligibility_agent, approve_loan],
        system_prompt=(
            "You supervise loan processing. Ask the document agent, "
            "then the eligibility agent. Ask the policy agent about "
            "rules. Call approve_loan only if documents are complete "
            "and the application is eligible. If a result starts with "
            "CHECK FAILED, tell the officer and do not approve."),
        checkpointer=InMemorySaver(),
        middleware=[
            PIIMiddleware("email", strategy="redact"),
            PIIMiddleware("credit_card", strategy="mask"),
            ModelCallLimitMiddleware(run_limit=8, exit_behavior="end"),
            ToolCallLimitMiddleware(run_limit=6),
            HumanInTheLoopMiddleware(interrupt_on={"approve_loan": {
                "allowed_decisions": ["approve", "reject"]}}),
        ])

if __name__ == "__main__":
    agent = build_supervisor()
    config = {"configurable": {"thread_id": "APP-2026-001"}}
    result = agent.invoke({"messages": [{"role": "user",
        "content": "Process application APP-2026-001."}]}, config)
    while result.get("__interrupt__"):
        decisions = []
        for action in result["__interrupt__"][0].value["action_requests"]:
            print("Needs approval:", action["name"], action["args"])
            ok = input("approve? (y/n): ").strip().lower() == "y"
            decisions.append({"type": "approve"} if ok else
                             {"type": "reject", "message": "Rejected."})
        result = agent.invoke(
            Command(resume={"decisions": decisions}), config)
    print(result["messages"][-1].text)
