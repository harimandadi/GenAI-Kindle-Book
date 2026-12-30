"""Run one version of the assistant over the dataset."""
import json
import math
from langchain_core.callbacks import BaseCallbackHandler
from langsmith import Client, schemas
from ch12_08_agentic_rag import build_graph
from ch14_03_redact import safe_client
from ch15_01_golden import NAME, local_examples
from ch16_01_evaluators import EVALUATORS

class Usage(BaseCallbackHandler):
    """Count model calls and tokens for one question."""
    def __init__(self):
        self.calls, self.tokens = 0, 0

    def on_chat_model_start(self, *args, **kwargs):
        self.calls += 1

    def on_llm_end(self, response, **kwargs):
        for row in response.generations:
            for item in row:
                used = getattr(item.message, "usage_metadata",
                               None) or {}
                self.tokens += used.get("total_tokens", 0)

def make_target(graph):
    def target(inputs):
        usage = Usage()
        state = graph.invoke(
            {"question": inputs["question"]},
            {"callbacks": [usage]})
        return {"answer": state["answer"],
                "sources": state["sources"],
                "retrieved": state.get("ids", []),
                "context": state.get("context", ""),
                "model_calls": usage.calls,
                "tokens": usage.tokens}
    return target

def local_client():
    """A client for runs that must not leave this machine."""
    return Client(
        api_key="not-used", info=schemas.LangSmithInfo(),
        # With LANGSMITH_TRACING=true in .env, the graph would
        # still send traces. Keep none of them.
        tracing_sampling_rate=0)

def run(graph, data=None, evaluators=EVALUATORS, upload=False,
        client=None, name="loan-policy", repetitions=1):
    """upload=False keeps everything on your machine."""
    if upload:
        client = client or safe_client()    # redacted
        data = data or NAME
    else:
        client = client or local_client()
        data = data or local_examples()
    return client.evaluate(
        make_target(graph), data=data, evaluators=evaluators,
        experiment_prefix=name, upload_results=upload,
        num_repetitions=repetitions, max_concurrency=0)

def rows_of(results):
    rows = []
    for item in results:
        run_, outputs = item["run"], item["run"].outputs or {}
        rows.append({
            "question": item["example"].inputs["question"],
            "error": bool(run_.error),
            "scores": {e.key: e.score for e in
                       item["evaluation_results"]["results"]
                       if e.score is not None},
            "seconds": (run_.end_time
                        - run_.start_time).total_seconds(),
            "model_calls": outputs.get("model_calls", 0),
            "tokens": outputs.get("tokens", 0),
        })
    return rows

def summarize(rows):
    keys = sorted({k for r in rows for k in r["scores"]})
    times = sorted(r["seconds"] for r in rows)
    n = len(rows)
    result = {"examples": n,
              "errors": sum(r["error"] for r in rows)}
    for key in keys:
        got = [r["scores"][key] for r in rows
               if key in r["scores"]]
        result[key] = round(sum(got) / len(got), 3)
    result["p95_seconds"] = round(
        times[math.ceil(0.95 * n) - 1], 3)
    for name in ("model_calls", "tokens"):
        result[f"avg_{name}"] = round(
            sum(r[name] for r in rows) / n, 1)
    return result

if __name__ == "__main__":
    rows = rows_of(run(build_graph()))
    print(json.dumps(summarize(rows), indent=2))
