"""Record what the user thought of one answer."""
import uuid
from ch15_01_golden import clean

class NotYourRun(Exception):
    pass

def ask(graph, question, user_id, callbacks=()):
    """Answer, and return the run ID that feedback needs."""
    run_id = uuid.uuid4()
    result = graph.invoke({"question": question}, {
        "run_id": run_id,
        "run_name": "policy_question",
        "callbacks": list(callbacks),
        "metadata": {"user_id": user_id},
    })
    return {"run_id": run_id, "answer": result["answer"],
            "sources": result["sources"]}

def record_feedback(client, project_id, owners, user_id,
                    run_id, helpful, comment=""):
    """owners maps run ID to user, saved by your application."""
    if owners.get(run_id) != user_id:
        raise NotYourRun("feedback only on your own answers")
    client.create_feedback(
        run_id=run_id,
        trace_id=run_id,       # a root run is its own trace
        session_id=project_id,
        key="user_helpful",
        score=1 if helpful else 0,
        comment=clean(comment[:500]) or None,
        feedback_id=uuid.uuid5(run_id, user_id),  # one vote
    )
