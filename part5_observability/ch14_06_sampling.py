"""Decide which requests are traced."""
from langsmith import tracing_context
from ch14_03_redact import safe_client

def should_trace(request):
    if not request.get("trace_consent", True):
        return False           # the customer said no
    if request.get("tenant") == "restricted-bank":
        return False           # contract forbids it
    return True

def handle(request, work, client=None):
    with tracing_context(
            enabled=should_trace(request),
            client=client or safe_client()):
        return work(request["question"])

if __name__ == "__main__":
    # Trace about 1 request in 10, chosen at random:
    client = safe_client(tracing_sampling_rate=0.1)
    print(handle({"question": "late fee?"}, str.upper, client))
