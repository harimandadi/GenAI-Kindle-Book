# file: ch06_03_agentic_loop.py
"""Agentic pattern: act, check the result, revise, or escalate."""
from llm_factory import get_llm

REQUIRED = ["APP-2026-001", "500000", "human approval"]
BANNED = ["guaranteed", "is approved"]
MAX_ROUNDS = 3

def find_problems(letter):
    low = letter.lower()
    problems = [f"add '{w}'" for w in REQUIRED if w.lower() not in low]
    problems += [f"remove '{w}'" for w in BANNED if w in low]
    return problems

def draft_letter(llm):
    goal = ("Write a 3-line status letter for application "
            "APP-2026-001, 500000 INR. State that human approval "
            "is still needed. Do not promise anything.")
    prompt = goal
    for round_no in range(1, MAX_ROUNDS + 1):
        letter = llm.invoke(prompt).text                 # act
        problems = find_problems(letter)                 # check
        if not problems:
            return {"status": "READY_FOR_REVIEW",
                    "rounds": round_no, "letter": letter}
        prompt = (f"{goal}\nPrevious draft:\n{letter}\n"
                  f"Fix: {'; '.join(problems)}")         # revise
    return {"status": "ESCALATE_TO_HUMAN",
            "rounds": MAX_ROUNDS, "letter": letter}

if __name__ == "__main__":
    print(draft_letter(get_llm()))
