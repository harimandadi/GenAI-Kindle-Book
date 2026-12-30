"""One virtual key per team, each with its own limits."""
import os
import httpx

TENANTS = {    # example limits: set yours from real traffic
    "loan-api": {"max_budget": 50, "budget_duration": "30d",
                 "rpm_limit": 120, "tpm_limit": 100_000},
    "officer-desk": {"max_budget": 20, "budget_duration": "30d",
                     "rpm_limit": 30, "tpm_limit": 40_000},
    "nightly-evals": {"max_budget": 5, "budget_duration": "1d",
                      "rpm_limit": 60, "tpm_limit": 60_000},
}
MODELS = ["bank-chat", "bank-chat-backup", "bank-embed"]

def create_keys(client, tenants=TENANTS):
    keys = {}
    for name, limits in tenants.items():
        reply = client.post("/key/generate", json={
            "key_alias": name, "models": MODELS,
            "metadata": {"team": name}, **limits})
        reply.raise_for_status()
        keys[name] = reply.json()["key"]
    return keys

def admin_client(**options):
    return httpx.Client(
        base_url=os.environ["LLM_ADMIN_URL"],   # no /v1 here
        headers={"Authorization":
                 f"Bearer {os.environ['LITELLM_MASTER_KEY']}"},
        timeout=30, **options)

if __name__ == "__main__":
    with admin_client() as client:
        for name, key in create_keys(client).items():
            # send straight to a secret store, never to a log
            print(name, "created, ends", key[-4:])
