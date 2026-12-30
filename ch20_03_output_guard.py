"""Check an answer before the customer sees it."""
import re
from langsmith.anonymizer import create_anonymizer
from ch12_08_agentic_rag import UNKNOWN
from ch14_03_redact import RULES
from ch20_01_input_guard import blocked

SAFE = "Please speak to a loan officer about this."
PROMISES = (r"\b(is|has been|been) (pre-?)?(approved|sanctioned)\b"
            r"|\bguaranteed (approval|loan|sanction)\b"
            r"|\bI (have )?(approved|sanctioned|waived)\b")
redact = create_anonymizer(RULES)

def strip_active_content(text):
    """Remove images, links and HTML that could leak data."""
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"<[^>]{1,200}>", "", text)
    return re.sub(r"https?://\S+", "[link removed]", text)

def check_answer(answer, sources, secret=None):
    """Return the answer and sources that may be shown."""
    def stop(reason, text=SAFE):
        blocked("output", reason)
        return {"answer": text, "sources": []}
    if secret and secret in answer:
        return stop("secret_leak")
    if re.search(PROMISES, answer, re.IGNORECASE):
        return stop("promise")
    if answer != UNKNOWN and not sources:
        return stop("no_source", UNKNOWN)
    safe = redact({"t": strip_active_content(answer)})["t"]
    return {"answer": safe, "sources": sources}
