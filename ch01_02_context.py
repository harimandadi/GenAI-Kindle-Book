"""Context engineering: send what this question needs, no more."""
from llm_factory import get_llm

INSTRUCTIONS = (
    "You are a banking loan assistant. Answer in two lines. "
    "Use only the facts given. If a fact is missing, say so.")
RULES = {  # fictional policy lines
    "limit": "Approval can be proposed up to 500000 INR.",
    "late": "A late EMI fee is 2 percent of the overdue EMI."}
MAX_HISTORY = 4

def select_rules(question):
    """Pick only the rules this question is about."""
    words = question.lower()
    return [text for key, text in RULES.items() if key in words]

def build_context(question, application, history):
    facts = select_rules(question)
    facts.append(f"Application {application['id']}: "
                 f"{application['amount_inr']} INR requested.")
    system = INSTRUCTIONS + "\nFacts:\n- " + "\n- ".join(facts)
    return [("system", system), *history[-MAX_HISTORY:],
            ("user", question)]

if __name__ == "__main__":
    application = {"id": "APP-2026-001", "amount_inr": 500000,
                   "email": "ravi@example.com"}  # never sent
    messages = build_context(
        "Is this within the loan limit?", application, [])
    print(get_llm().invoke(messages).text)
