# file: ch01_openai_ollama_starter.py
import os
from dotenv import load_dotenv
from openai import OpenAI, APIConnectionError, RateLimitError

load_dotenv()
PROVIDER = os.getenv("LLM_PROVIDER", "ollama")

if PROVIDER == "ollama":
    client = OpenAI(
        base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1/"),
        api_key="ollama", timeout=30.0   # Placeholder required by OpenAI SDK
    )
    MODEL = os.getenv("OLLAMA_MODEL", "llama3.2")
    PARAMS = {"temperature": 0.0, "max_tokens": 200}
else:
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"), timeout=30.0)
    MODEL = os.getenv("OPENAI_MODEL", "gpt-6-luna")
    # gpt-6 needs reasoning_effort="none" to accept temperature=0
    PARAMS = {"temperature": 0.0, "max_completion_tokens": 200,
              "reasoning_effort": "none"}

application_id = "APP-2026-001"
try:
    stream = client.chat.completions.create(
        model=MODEL, stream=True, **PARAMS,
        messages=[
            {"role": "system", "content": "Be a concise banking assistant."},
            {"role": "user", "content": f"Application {application_id}: Explain EMI in 2 lines."},
        ],
    )
    for chunk in stream:
        delta = chunk.choices[0].delta.content
        if delta:
            print(delta, end="", flush=True)
except (APIConnectionError, RateLimitError) as err:
    print(f"\n[ERROR] {application_id} call failed: {err}")
