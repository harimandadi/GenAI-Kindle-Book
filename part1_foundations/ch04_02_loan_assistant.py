# file: ch04_02_loan_assistant.py
from langchain.agents import create_agent
from langchain.agents.middleware import (
    HumanInTheLoopMiddleware, PIIMiddleware)
from langchain.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command
from llm_factory import get_llm
from ch02_lcel_structured_output import chain as extractor
from ch03_05_vectorstores_faiss_chroma import faiss_retriever

# Stands in for your loan database
APPLICATIONS = {"APP-2026-001": {
    "loan_id": "LN-101", "amount_inr": 500000, "cibil": 742}}

@tool
def capture_request(message: str) -> str:
    """Turn a loan request into a typed record."""
    return extractor.invoke({"message": message}).model_dump_json()

@tool
def lookup_policy(question: str) -> str:
    """Find loan policy rules that answer a question."""
    docs = faiss_retriever.invoke(question)
    return "\n---\n".join(d.page_content for d in docs)

@tool
def approve_loan(application_id: str) -> str:
    """Approve a loan application. A human confirms first."""
    app = APPLICATIONS.get(application_id)
    if app is None:
        return "Not approved: unknown application."
    if app["cibil"] < 700 or app["amount_inr"] > 500000:
        return "Not approved: outside policy limits."
    return (f"{application_id} / {app['loan_id']} approved "
            f"for {app['amount_inr']} INR.")

def build_agent():
    return create_agent(
        model=get_llm(),
        tools=[capture_request, lookup_policy, approve_loan],
        system_prompt=(
            "You are a loan assistant. First call capture_request, "
            "then lookup_policy, then approve_loan if the rules allow."),
        checkpointer=InMemorySaver(),
        middleware=[
            PIIMiddleware("email", strategy="redact"),
            PIIMiddleware("credit_card", strategy="mask"),
            HumanInTheLoopMiddleware(interrupt_on={"approve_loan": {
                "allowed_decisions": ["approve", "reject"]}}),
        ],
    )

if __name__ == "__main__":
    agent = build_agent()
    config = {"configurable": {"thread_id": "APP-2026-001"}}
    result = agent.invoke({"messages": [{"role": "user", "content":
        "Application APP-2026-001, loan LN-101: Ravi requests a "
        "500000 INR home loan. Risk: LOW."}]}, config=config)
    while result.get("__interrupt__"):
        actions = result["__interrupt__"][0].value["action_requests"]
        decisions = []
        for action in actions:
            print("Needs approval:", action["name"], action["args"])
            ok = input("approve? (y/n): ").strip().lower() == "y"
            decisions.append({"type": "approve"} if ok else
                             {"type": "reject", "message": "Rejected."})
        result = agent.invoke(
            Command(resume={"decisions": decisions}), config=config)
    print(result["messages"][-1].text)
