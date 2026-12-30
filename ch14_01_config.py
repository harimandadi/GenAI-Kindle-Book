"""Check the tracing settings before the application starts."""
import os

def tracing_status(env=None):
    env = os.environ if env is None else env
    on = env.get("LANGSMITH_TRACING", "").lower() == "true"
    problems = []
    if on and not env.get("LANGSMITH_API_KEY"):
        problems.append("tracing is on but the API key is missing")
    if on and not env.get("LANGSMITH_PROJECT"):
        problems.append("no project name: traces go to 'default'")
    rate = env.get("LANGSMITH_TRACING_SAMPLING_RATE", "1")
    try:
        if not 0 <= float(rate) <= 1:
            problems.append("sampling rate must be between 0 and 1")
    except ValueError:
        problems.append("sampling rate is not a number")
    return {"tracing": on,
            "project": env.get("LANGSMITH_PROJECT", "default"),
            "problems": problems}

if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    print(tracing_status())
