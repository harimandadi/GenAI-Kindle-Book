"""See what tracing would send, without a LangSmith account."""
import json
import requests
from langsmith import Client, traceable, tracing_context

class Recorder(requests.Session):
    """A stand-in for the network: it keeps every request."""
    def __init__(self):
        super().__init__()
        self.sent = []

    def request(self, method, url, **kwargs):
        if kwargs.get("data"):
            self.sent.append(json.loads(kwargs["data"]))
        reply = requests.Response()
        reply.status_code, reply._content = 200, b"{}"
        return reply

def recording_client(**options):
    recorder = Recorder()
    client = Client(
        api_url="http://recorder.invalid", api_key="not-a-key",
        session=recorder, auto_batch_tracing=False, **options)
    return client, recorder

def runs(recorder):
    """Join the 'start' and 'end' messages of each run."""
    merged = {}
    for body in recorder.sent:
        run = merged.setdefault(body["id"], {})
        run.update({k: v for k, v in body.items() if v})
    return merged

def tree(recorder):
    everything = runs(recorder)

    def lines(parent=None, depth=0):
        for key, run in everything.items():
            if run.get("parent_run_id") == parent:
                yield (f"{'  ' * depth}{run['name']} "
                       f"[{run['run_type']}]")
                yield from lines(key, depth + 1)
    return "\n".join(lines())

if __name__ == "__main__":
    @traceable(run_type="tool")
    def monthly_interest(amount):
        return round(amount * 0.01)

    @traceable
    def explain_interest(amount):
        return f"Interest: {monthly_interest(amount)} INR"

    client, recorder = recording_client()
    with tracing_context(client=client, enabled=True):
        explain_interest(500000)
    print(tree(recorder))
