"""Send the answers that need a human to a review queue."""
import random
from ch12_08_agentic_rag import UNKNOWN
from ch14_03_redact import safe_client

NAME = "loan-answer-review"
RUBRIC = [
    {"feedback_key": "correct",
     "description": "Is the answer right, per the policy?",
     "value_descriptions": {"Pass": "Matches the policy",
                            "Fail": "Wrong or unsupported"},
     "is_required": True},
    {"feedback_key": "right_answer",
     "description": "If it failed, what should it say?",
     "is_required": False},
]
CONFIGS = {
    "correct": {"type": "categorical", "categories": [
        {"value": 1, "label": "Pass"},
        {"value": 0, "label": "Fail"}]},
    "right_answer": {"type": "freeform"},
}

def ensure_queue(client):
    """Create the feedback keys and the queue if missing."""
    found = next(iter(client.list_annotation_queues(
        name=NAME)), None)
    if found:
        return found.id
    have = {c.feedback_key for c in
            client.list_feedback_configs(
                feedback_key=list(CONFIGS))}
    for key, config in CONFIGS.items():
        if key not in have:
            client.create_feedback_config(
                key, feedback_config=config)
    return client.create_annotation_queue(
        name=NAME,
        rubric_instructions="Judge against the policy text. "
                            "Do not copy customer data.",
        rubric_items=RUBRIC,
    ).id

def why_review(run, rating=None, sample=0.05, rng=random):
    """A reason to review this run, or None."""
    if rating == 0:
        return "user said not helpful"
    if run.error:
        return "error"
    if (run.outputs or {}).get("answer") == UNKNOWN:
        return "no answer found"
    if rng.random() < sample:
        return "random sample"
    return None

def pick(runs, ratings, limit=20, **options):
    """Run IDs for the queue, worst reasons first."""
    order = ["user said not helpful", "error",
             "no answer found", "random sample"]
    chosen = []
    for run in runs:
        reason = why_review(run, ratings.get(run.id), **options)
        if reason:
            chosen.append((order.index(reason), run.id, reason))
    chosen.sort(key=lambda c: c[0])
    return [(run_id, why) for _, run_id, why in chosen[:limit]]

def ratings_for(client, run_ids):
    return {f.run_id: f.score for f in client.list_feedback(
        run_ids=run_ids, feedback_key=["user_helpful"])}

if __name__ == "__main__":
    import os
    from datetime import datetime, timedelta, timezone
    from dotenv import load_dotenv
    load_dotenv()
    client = safe_client()
    runs = list(client.list_runs(
        project_name=os.environ["LANGSMITH_PROJECT"],
        is_root=True, limit=100,
        start_time=datetime.now(timezone.utc)
        - timedelta(days=1)))
    ratings = ratings_for(client, [r.id for r in runs]) \
        if runs else {}
    chosen = pick(runs, ratings)
    if chosen:
        client.add_runs_to_annotation_queue(
            ensure_queue(client),
            run_ids=[run_id for run_id, _ in chosen])
    for run_id, why in chosen:
        print(run_id, why)
