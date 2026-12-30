# file: llm_factory.py
import os
from dotenv import load_dotenv

load_dotenv()
PROVIDER = os.getenv("LLM_PROVIDER", "ollama")

def _ollama_url():
    # LangChain's Ollama classes use the URL without /v1
    url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1/")
    return url.rstrip("/").removesuffix("/v1")

def _gateway():
    """Every call goes to the gateway with this app's own key."""
    return {"base_url": os.environ["LLM_GATEWAY_URL"],
            "api_key": os.environ["LLM_GATEWAY_KEY"]}

def get_llm(name=None):
    if PROVIDER == "gateway":
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            model=name or os.getenv("GATEWAY_MODEL", "bank-chat"),
            temperature=0.0, timeout=60, max_retries=0, **_gateway())
    if PROVIDER == "ollama":
        from langchain_ollama import ChatOllama
        return ChatOllama(
            model=os.getenv("OLLAMA_MODEL", "llama3.2"),
            base_url=_ollama_url(), temperature=0.0,
            client_kwargs={"timeout": 30},
        )
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(
        model=os.getenv("OPENAI_MODEL", "gpt-6-luna"),
        reasoning_effort="none", temperature=0.0, timeout=30,
    )

def get_embeddings():
    if PROVIDER == "gateway":
        from langchain_openai import OpenAIEmbeddings
        return OpenAIEmbeddings(
            model="bank-embed", check_embedding_ctx_length=False,
            **_gateway())
    if PROVIDER == "ollama":
        from langchain_ollama import OllamaEmbeddings
        return OllamaEmbeddings(model="nomic-embed-text", base_url=_ollama_url())
    from langchain_openai import OpenAIEmbeddings
    return OpenAIEmbeddings(model="text-embedding-3-small")
