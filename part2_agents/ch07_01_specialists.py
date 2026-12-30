"""Three specialists. Each has one job and only its own tool."""
from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware
from langchain.agents.structured_output import ToolStrategy
from langchain.tools import tool
from pydantic import BaseModel
from llm_factory import get_llm
from ch06_01_workflow import check_rules

# Stands in for your loan database (trusted data)
APPLICATIONS = {"APP-2026-001": {
    "amount_inr": 500000,
    "documents": ["identity proof", "address proof",
                  "income proof", "property papers"]}}
REQUIRED = ["identity proof", "address proof",
            "income proof", "property papers"]

def missing(application_id):
    app = APPLICATIONS.get(application_id)
    if app is None:
        return REQUIRED
    return [d for d in REQUIRED if d not in app["documents"]]

def eligibility(application_id):
    app = APPLICATIONS.get(application_id)
    if app is None:
        return "REFER: unknown application"
    return check_rules(application_id, app["amount_inr"])

@tool
def list_missing_documents(application_id: str) -> str:
    """List the required documents that are not on file."""
    return ", ".join(missing(application_id)) or "none"

@tool
def search_policy(question: str) -> str:
    """Find loan policy rules that answer a question."""
    # Imported here: the Chapter 3 index is built on first use
    from ch03_05_vectorstores_faiss_chroma import faiss_retriever
    docs = faiss_retriever.invoke(question)
    return "\n---\n".join(d.page_content for d in docs)

@tool
def check_eligibility(application_id: str) -> str:
    """Check an application against the loan rules."""
    return eligibility(application_id)

class DocumentReport(BaseModel):
    missing: list[str]

class EligibilityReport(BaseModel):
    eligible: bool
    reason: str

# name: (tool, instructions, fixed reply shape or None for text)
SPECIALISTS = {
    "documents": (list_missing_documents,
                  "You check loan documents. Use your tool.",
                  DocumentReport),
    "policy": (search_policy,
               "You answer only from the policy text you find.",
               None),
    "eligibility": (check_eligibility,
                    "You report the rule result exactly.",
                    EligibilityReport),
}

def run_specialist(name, task):
    """Run one specialist with a clean context; return its answer."""
    only_tool, prompt, shape = SPECIALISTS[name]
    agent = create_agent(
        model=get_llm(), tools=[only_tool], system_prompt=prompt,
        response_format=ToolStrategy(shape) if shape else None,
        middleware=[ModelCallLimitMiddleware(
            run_limit=3, exit_behavior="end")])
    result = agent.invoke(
        {"messages": [{"role": "user", "content": task}]})
    if shape is None:
        return result["messages"][-1].text
    # No report (for example, the limit was hit) raises KeyError
    return result["structured_response"].model_dump_json()

def safe_run(name, task):
    """A failing specialist reports it instead of ending the run."""
    try:
        return run_specialist(name, task)
    except Exception as error:  # log this in production
        return f"CHECK FAILED: {name} ({type(error).__name__})"
