import ch01_02_context as ctx

APP = {"id": "APP-2026-001", "amount_inr": 500000,
       "email": "ravi@example.com"}

def test_only_relevant_rule_is_sent():
    system = ctx.build_context("What is the late fee?", APP, [])[0][1]
    assert "2 percent" in system
    assert "up to 500000" not in system

def test_personal_fields_are_left_out():
    messages = ctx.build_context("Loan limit?", APP, [])
    assert "ravi@example.com" not in str(messages)

def test_history_is_capped():
    history = [("user", f"turn {i}") for i in range(10)]
    messages = ctx.build_context("Loan limit?", APP, history)
    assert len(messages) == ctx.MAX_HISTORY + 2
