"""Put the guardrails around the Part 6 web service."""
import os
from llm_factory import get_llm
from ch12_04_persistent import open_index
from ch12_08_agentic_rag import build_graph as build_policy
from ch17_01_settings import load_settings
from ch17_03_api import create_app
from ch17_05_run import build_services
from ch20_01_input_guard import REFUSAL, blocked
from ch20_02_model_guard import layered
from ch20_03_output_guard import check_answer
from ch20_04_document_guard import quarantine

def refusal():
    return {"answer": REFUSAL, "sources": []}

class GuardedPolicy:
    """Offers the two calls the API makes: invoke and stream."""
    def __init__(self, graph, model=None):
        self.graph, self.model = graph, model

    def allowed(self, question):
        verdict = layered(question, self.model)
        if not verdict.allowed:
            blocked("input", verdict.reason)
        return verdict.allowed

    def invoke(self, inputs, config=None, **options):
        if not self.allowed(inputs["question"]):
            return refusal()      # the graph never sees it
        result = self.graph.invoke(inputs, config, **options)
        return {**result, **check_answer(result["answer"],
                                         result["sources"])}

    def stream(self, inputs, config=None, **options):
        """For stream_mode="updates" only."""
        if not self.allowed(inputs["question"]):
            yield {"guard": refusal()}
            return
        for step in self.graph.stream(inputs, config, **options):
            for node, update in step.items():
                if "answer" in (update or {}):
                    step[node] = {**update, **check_answer(
                        update["answer"], update["sources"])}
            yield step

def app(wrap=lambda graph: graph):
    """uvicorn ch20_06_guarded_app:app --factory"""
    services = build_services(load_settings())
    retriever, held = quarantine(open_index()[0])
    if held:
        print("Quarantined chunks, review them:", held)
    graph = build_policy(
        retriever, checkpointer=services.policy.checkpointer)
    use_model = os.getenv("GUARD_MODEL_CHECK") == "1"
    services.policy = GuardedPolicy(
        wrap(graph), get_llm() if use_model else None)
    return create_app(services)
