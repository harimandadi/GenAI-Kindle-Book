"""Parallel router: ask several specialists, combine the answers."""
from typing import Literal
from langchain_core.runnables import RunnableLambda
from pydantic import BaseModel
from llm_factory import get_llm
from ch07_01_specialists import safe_run

class Routes(BaseModel):
    agents: list[Literal["documents", "policy", "eligibility"]]

def build_router():
    return get_llm().with_structured_output(Routes)

def ask_many(question, router, writer):
    chosen = router.invoke(
        "Pick every specialist needed for: " + question)
    names = list(dict.fromkeys(chosen.agents))  # no repeats
    answers = RunnableLambda(
        lambda name: safe_run(name, question)).batch(names)
    report = "\n".join(f"{n}: {a}" for n, a in zip(names, answers))
    return writer.invoke(
        f"Question: {question}\nFindings:\n{report}\n"
        "Answer briefly. Say so if a check failed.").text

if __name__ == "__main__":
    print(ask_many(
        "For APP-2026-001, which documents are missing and is it "
        "eligible?", build_router(), get_llm()))
