# file: ch06_02_agent.py
"""Agent: the model chooses the tools, inside limits you set."""
from langchain.agents import create_agent
from langchain.agents.middleware import (
    ModelCallLimitMiddleware, ToolCallLimitMiddleware)
from langchain.tools import tool
from llm_factory import get_llm
from ch06_01_workflow import RECORDS, check_rules

@tool
def get_credit_score(application_id: str) -> str:
    """Read the CIBIL score for an application."""
    record = RECORDS.get(application_id)
    return str(record["cibil"]) if record else "Unknown application"

@tool
def check_eligibility(application_id: str, amount: float) -> str:
    """Check an amount in INR against the loan rules."""
    return check_rules(application_id, amount)

def build_agent():
    return create_agent(
        model=get_llm(),
        tools=[get_credit_score, check_eligibility],
        system_prompt=("You help a loan officer. Use tools for facts. "
                       "You cannot approve loans."),
        middleware=[
            ModelCallLimitMiddleware(run_limit=4, exit_behavior="end"),
            ToolCallLimitMiddleware(run_limit=3),
        ])

if __name__ == "__main__":
    result = build_agent().invoke({"messages": [{
        "role": "user",
        "content": "Is APP-2026-001 eligible for 400000 INR?"}]})
    for message in result["messages"]:
        message.pretty_print()
