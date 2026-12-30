"""Tools for one case. The case comes from the app, not the model."""
import re
from dataclasses import dataclass
from langchain.tools import ToolRuntime, tool
from ch07_01_specialists import eligibility, missing
from ch20_03_output_guard import PROMISES, strip_active_content

FOOTER = "This memo is not a decision."

@dataclass
class Case:
    officer_id: str
    application_id: str     # chosen by the officer on screen

@tool
def check_documents(runtime: ToolRuntime[Case]) -> str:
    """List the documents missing from the open case."""
    found = missing(runtime.context.application_id)
    return ", ".join(found) or "complete"

@tool
def check_rules(runtime: ToolRuntime[Case]) -> str:
    """Apply the eligibility rules to the open case."""
    return eligibility(runtime.context.application_id)

def policy_tool(retriever):
    @tool
    def search_policy(query: str, product: str) -> str:
        """Search loan policy. product is 'home' or 'car'."""
        found = retriever.hybrid(query[:500], product, k=3)
        return "\n".join(
            f"[{d.metadata['id']}] {d.page_content}"
            for d in found) or "nothing found"
    return search_policy

def memo_tool(save):
    @tool
    def save_memo(text: str, runtime: ToolRuntime[Case]) -> str:
        """Save the finished review memo for the open case."""
        if re.search(PROMISES, text, re.IGNORECASE):
            return "Refused: a memo cannot promise a decision."
        if not re.search(r"\[[\w.#-]+\]", text):
            return "Refused: cite a source id like [home-fees#1]."
        if not text.rstrip().endswith(FOOTER):
            return f"Refused: the last line must be '{FOOTER}'"
        save(runtime.context.application_id,
             runtime.context.officer_id,
             strip_active_content(text))
        return "Saved."
    return save_memo
