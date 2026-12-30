# file: ch02_lcel_structured_output.py
from pydantic import BaseModel, Field, ValidationError
from typing import Literal
from langchain_core.prompts import ChatPromptTemplate
from llm_factory import get_llm

class LoanSummary(BaseModel):
    application_id: str = Field(description="Intake ID, e.g. APP-2026-001")
    loan_id: str = Field(description="Assigned loan ID, e.g. LN-101")
    customer_name: str = Field(description="Applicant full name")
    amount_inr: float = Field(description="Requested loan amount")
    risk_level: Literal["LOW", "MEDIUM", "HIGH"] = Field(description="Strict enum")

prompt = ChatPromptTemplate.from_messages([
    ("system", "Extract loan details strictly from the message."),
    ("user", "{message}"),
])

llm = get_llm()
chain = prompt | llm.with_structured_output(LoanSummary)

if __name__ == "__main__":
    result = chain.invoke({
        "message": (
            "Application APP-2026-001 mapped to loan LN-101. "
            "Applicant Ravi requests 500000 INR home loan. Risk: LOW."
        )
    })
    print(result.model_dump_json(indent=2))

# Validation Example (Bad Data Rejected Automatically):
# try:
#     LoanSummary(application_id="APP-1", loan_id="LN-1", customer_name="Ravi",
#                 amount_inr="five lakh", risk_level="CRITICAL")
# except ValidationError as err:
#     print("Rejected bad payload:", err.error_count(), "error(s)")
