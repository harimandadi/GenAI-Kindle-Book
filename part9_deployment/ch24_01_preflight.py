"""Check an environment's settings before anything is deployed.
Names the problem, never prints a value."""
import os
import sys
from urllib.parse import urlsplit

ENVIRONMENTS = ("development", "test", "staging", "production")
PROJECT_ENDS = {"staging": "-staging", "production": "-prod"}
PLACEHOLDERS = ("replace", "your-", "changeme")

def problems(env):
    name = env.get("APP_ENV", "development")
    if name not in ENVIRONMENTS:
        return [f"APP_ENV must be one of {', '.join(ENVIRONMENTS)}"]
    if name not in PROJECT_ENDS:
        return []                    # laptop and CI: no rules
    found = [f"{key} still holds a placeholder"
             for key, value in env.items()
             if key.startswith(("LANG", "LLM", "JWT", "DATABASE",
                                "OPENAI", "DB_"))
             and any(p in value.lower() for p in PLACEHOLDERS)]

    url = urlsplit(env.get("DATABASE_URL", ""))
    if not url.hostname:
        found.append("DATABASE_URL is missing")
    elif (url.hostname not in ("localhost", "127.0.0.1")
          and "sslmode=require" not in url.query):
        found.append("DATABASE_URL must use sslmode=require")

    if len(env.get("LANGGRAPH_AES_KEY", "")) not in (16, 24, 32):
        found.append("LANGGRAPH_AES_KEY must be 16, 24 or 32 long")

    needed = {"openai": ["OPENAI_API_KEY"],
              "gateway": ["LLM_GATEWAY_URL", "LLM_GATEWAY_KEY"]}
    provider = env.get("LLM_PROVIDER", "")
    if provider not in needed:
        found.append("LLM_PROVIDER must be openai or gateway")
    found += [f"{key} is missing"
              for key in needed.get(provider, []) if not env.get(key)]

    if env.get("LANGSMITH_TRACING", "").lower() == "true":
        if not env.get("LANGSMITH_API_KEY"):
            found.append("tracing is on but LANGSMITH_API_KEY is missing")
        if not env.get("LANGSMITH_PROJECT", "").endswith(
                PROJECT_ENDS[name]):
            found.append(f"LANGSMITH_PROJECT must end in "
                         f"{PROJECT_ENDS[name]}")

    jwks = env.get("JWKS_URL", "")
    if name == "production" and not jwks.startswith("https://"):
        found.append("production needs an https JWKS_URL")
    elif not jwks and len(env.get("JWT_SECRET", "")) < 32:
        found.append("set JWKS_URL or a 32+ character JWT_SECRET")

    if env.get("METRICS_ENABLED", "true") != "false":
        found.append("set METRICS_ENABLED=false on a public service")
    return found

if __name__ == "__main__":
    if sys.argv[1:]:                 # check a settings file
        from dotenv import dotenv_values
        env = {k: v or "" for k, v in
               dotenv_values(sys.argv[1]).items()}
    else:                            # check what is running
        env = dict(os.environ)
    found = problems(env)
    for line in found:
        print("FAIL:", line)
    if found:
        sys.exit(1)
    print("preflight passed for", env.get("APP_ENV", "development"))
