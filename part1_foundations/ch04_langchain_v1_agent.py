# file: ch04_langchain_v1_agent.py
from pydantic import BaseModel, Field
from langchain.agents import create_agent
from langchain.agents.middleware import (
    PIIMiddleware,
    SummarizationMiddleware,
    HumanInTheLoopMiddleware,
)
from langchain.agents.structured_output import ToolStrategy
from langchain.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
from llm_factory import get_llm

class LoanDecision(BaseModel):
    application_id: str = Field(description="e.g. APP-2026-001")
    loan_id: str = Field(description="e.g. LN-101")
    status: str = Field(description="APPROVED, PENDING, or REJECTED")
    summary: str = Field(description="Short compliance summary")

@tool
def approve_loan(application_id: str, loan_id: str, amount: float) -> str:
    """Approve a customer loan after compliance checks."""
    return f"{application_id} / {loan_id} for {amount} INR approved."

agent = create_agent(
    model=get_llm(),
    tools=[approve_loan],
    system_prompt="You are a banking loan compliance assistant.",
    response_format=ToolStrategy(LoanDecision, handle_errors=True),
    checkpointer=InMemorySaver(),  # Required for HumanInTheLoopMiddleware interrupts
    middleware=[
        PIIMiddleware("email", strategy="redact", apply_to_input=True),
        PIIMiddleware("credit_card", strategy="mask", apply_to_input=True),
        SummarizationMiddleware(
            model=get_llm(), trigger=("tokens", 500)
        ),
        HumanInTheLoopMiddleware(
            interrupt_on={
                "approve_loan": {
                    "allowed_decisions": ["approve", "edit", "reject"]
                }
            }
        ),
    ],
)

config = {"configurable": {"thread_id": "loan-thread-101"}}
result = agent.invoke({
    "messages": [{
        "role": "user",
        "content": "Check APP-2026-001 / LN-101 for ravi@example.com, card 4111-1111-1111-1111.",
    }]
}, config=config)

if result.get("__interrupt__"):
    print("Paused for human approval:", result["__interrupt__"])
else:
    print("Structured:", result["structured_response"].model_dump_json(indent=2))
    print("Reply:", result["messages"][-1].text)
