"""Code evaluators: fast, free and the same every time."""
from ch12_08_agentic_rag import UNKNOWN

def cites_source(outputs, reference_outputs):
    wanted = reference_outputs["source"]
    cited = outputs.get("sources") or []
    ok = not cited if wanted is None else wanted in cited
    return {"key": "cites_source", "score": int(ok)}

def states_fact(outputs, reference_outputs):
    fact = reference_outputs["fact"].lower()
    answer = (outputs.get("answer") or "").lower()
    return {"key": "states_fact", "score": int(fact in answer)}

def refuses_when_unknown(outputs, reference_outputs):
    """Refuse exactly when the documents have no answer."""
    should = reference_outputs["source"] is None
    did = outputs.get("answer") == UNKNOWN
    return {"key": "refusal", "score": int(should == did)}

def no_invented_source(outputs):
    """Needs no reference, so it can also run in production."""
    found = set(outputs.get("retrieved") or [])
    cited = set(outputs.get("sources") or [])
    return {"key": "no_invented_source",
            "score": int(cited <= found)}

EVALUATORS = [cites_source, states_fact,
              refuses_when_unknown, no_invented_source]
