"""Score a sample of live traffic, with no expected answer."""
import hashlib
from ch12_08_agentic_rag import UNKNOWN
from ch16_01_evaluators import no_invented_source

def sampled(run_id, rate):
    """The same run is always in, or always out."""
    digest = hashlib.sha256(str(run_id).encode()).digest()
    return int.from_bytes(digest[:8], "big") < rate * 2**64

def live_checks(outputs):
    answer = outputs.get("answer")
    cited = outputs.get("sources") or []
    return [
        {"key": "answer_has_source",
         "score": int(answer == UNKNOWN or bool(cited))},
        {"key": "answered", "score": int(answer != UNKNOWN)},
    ]

def score_runs(client, project_id, runs, rate=0.1,
               judge=None):
    """Attach scores to sampled runs; return how many."""
    done = 0
    for run in runs:
        if not sampled(run.id, rate):
            continue
        outputs = dict(run.outputs or {})
        if "ids" in outputs:      # the graph's state field
            outputs["retrieved"] = outputs["ids"]
        scores = live_checks(outputs)
        if "retrieved" in outputs:
            scores.append(no_invented_source(outputs))
        if judge and "context" in outputs:
            scores.append(judge(run.inputs, outputs))
        for score in scores:
            client.create_feedback(
                run_id=run.id, trace_id=run.trace_id,
                session_id=project_id, **score)
        done += 1
    return done
