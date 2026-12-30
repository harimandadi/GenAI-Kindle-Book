"""Trace the agentic RAG graph with names, tags and metadata."""
import uuid
from langsmith import tracing_context
from ch12_08_agentic_rag import build_graph
from ch14_03_redact import safe_client

def run_config(application_id, thread_id):
    return {
        "run_name": "policy_question",
        "tags": ["rag", "loan-assistant"],
        "metadata": {
            "thread_id": thread_id,  # groups turns in one thread
            "application_id": application_id,
            "app_version": "1.4.0",
        },
        "configurable": {"thread_id": thread_id},
    }

def ask(graph, question, application_id, thread_id, client=None):
    with tracing_context(
            client=client or safe_client(), enabled=True,
            project_name="loan-assistant-dev"):
        return graph.invoke(
            {"question": question},
            run_config(application_id, thread_id))

if __name__ == "__main__":
    from dotenv import load_dotenv
    from langgraph.checkpoint.memory import InMemorySaver
    load_dotenv()
    graph = build_graph(checkpointer=InMemorySaver())
    out = ask(graph, "What is the late fee on a home loan?",
              "APP-2026-001", str(uuid.uuid4()))
    print(out["answer"], out["sources"])
