# file: ch06_01_workflow.py
"""Workflow: your code decides every step."""
from llm_factory import get_llm
from ch02_lcel_structured_output import chain as extractor

RECORDS = {"APP-2026-001": {"cibil": 742}}  # trusted data
LIMIT_INR = 500_000

def check_rules(application_id, amount):
    record = RECORDS.get(application_id)
    if record is None:
        return "REFER: unknown application"
    if record["cibil"] < 700:
        return "REFER: CIBIL below 700"
    if not 0 < amount <= LIMIT_INR:
        return "REFER: amount outside limit"
    return "ELIGIBLE: send to loan manager"

def run_workflow(message, extractor, writer):
    loan = extractor.invoke({"message": message})           # 1 LLM
    outcome = check_rules(loan.application_id,
                          loan.amount_inr)                  # 2 code
    note = writer.invoke(
        f"Write one line for the officer: {outcome}").text  # 3 LLM
    return {"outcome": outcome, "note": note}

if __name__ == "__main__":
    print(run_workflow(
        "Application APP-2026-001, loan LN-101. Ravi requests "
        "500000 INR. Risk: LOW.", extractor, get_llm()))
