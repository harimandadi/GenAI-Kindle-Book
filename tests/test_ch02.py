# file: tests/test_ch02.py
import runpy
import pytest
from pydantic import ValidationError
from langchain_core.runnables import RunnableLambda
import llm_factory
from conftest import ROOT

GOOD = dict(application_id="APP-2026-001", loan_id="LN-101",
            customer_name="Ravi", amount_inr=500000, risk_level="LOW")

class Extractor:
    def with_structured_output(self, schema):
        return RunnableLambda(lambda _: schema(**GOOD))

@pytest.fixture
def chapter(monkeypatch):
    monkeypatch.setattr(llm_factory, "get_llm", Extractor)
    return runpy.run_path(str(ROOT / "part1_foundations" / "ch02_lcel_structured_output.py"),
                          run_name="__main__")

def test_returns_typed_record(chapter):
    assert chapter["result"].loan_id == "LN-101"

def test_rejects_bad_values(chapter):
    bad = {**GOOD, "amount_inr": "five lakh", "risk_level": "CRITICAL"}
    with pytest.raises(ValidationError):
        chapter["LoanSummary"](**bad)

@pytest.mark.xfail(strict=True, reason="add Field(gt=0) to fix")
def test_rejects_negative_amount(chapter):
    with pytest.raises(ValidationError):
        chapter["LoanSummary"](**{**GOOD, "amount_inr": -1})
