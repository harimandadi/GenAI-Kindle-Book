"""After a deployment: is the new version alive, ready and closed?"""
import os
import sys
import time
import httpx

def wait_until_ready(client, seconds=240, pause=5):
    end = time.monotonic() + seconds
    while True:
        try:
            if client.get("/readyz").status_code == 200:
                return True
        except httpx.HTTPError:
            pass                      # still starting
        if time.monotonic() >= end:
            return False
        time.sleep(pause)

def checks(client, token=""):
    """Yield (name, passed). Without a token, nothing costs money."""
    yield "alive", client.get("/healthz").status_code == 200
    yield "ready", client.get("/readyz").status_code == 200
    reply = client.get("/v1/applications/APP-2026-001")
    yield "rejects callers without a token", reply.status_code == 401
    for path in ("/metrics", "/docs"):
        yield f"{path} is not public", (
            client.get(path).status_code == 404)
    if token:                         # one real question
        reply = client.post(
            "/v1/questions",
            headers={"Authorization": f"Bearer {token}"},
            json={"text": "What is the late EMI fee?",
                  "conversation_id": f"smoke-{int(time.time())}"})
        yield "answers a question", (
            reply.status_code == 200
            and bool(reply.json().get("answer")))

def run(client, token=""):
    if not wait_until_ready(client):
        print("FAIL: not ready in time")
        return False
    passed = True
    for name, ok in checks(client, token):
        print("PASS" if ok else "FAIL", "-", name)
        passed = passed and ok
    return passed

if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python ch26_01_smoke.py https://your-app")
    with httpx.Client(base_url=sys.argv[1], timeout=60) as client:
        ok = run(client, os.getenv("SMOKE_TOKEN", ""))
    sys.exit(0 if ok else 1)
