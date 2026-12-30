"""Router: classify once, then run one specialist."""
from typing import Literal
from pydantic import BaseModel
from llm_factory import get_llm
from ch07_01_specialists import run_specialist

class Route(BaseModel):
    agent: Literal["documents", "policy", "eligibility"]

def build_router():
    return get_llm().with_structured_output(Route)

def route(question, router):
    choice = router.invoke(
        "Pick the specialist for this question: " + question)
    return choice.agent, run_specialist(choice.agent, question)

if __name__ == "__main__":
    print(route("What is the late EMI fee?", build_router()))
