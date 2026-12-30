# file: tests/test_ch03.py
import runpy
import sys
from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_core.messages import AIMessage
import llm_factory
from conftest import FakeLLM

def test_rag_pipeline(monkeypatch, tmp_path):
    monkeypatch.setattr(llm_factory, "get_embeddings",
                        lambda: DeterministicFakeEmbedding(size=32))
    monkeypatch.setattr(
        llm_factory, "get_llm",
        lambda: FakeLLM(messages=iter([AIMessage("ok")])))
    monkeypatch.chdir(tmp_path)  # keep test vectors out of the repo
    for name in [m for m in sys.modules if m.startswith("ch03_")]:
        del sys.modules[name]

    app = runpy.run_module("ch03_06_simple_rag_app")
    sources = app["response"]["context"]
    assert 1 <= len(sources) <= 3
    assert all(d.metadata["source"].endswith("loan_policy.txt")
               for d in sources)
    assert all(len(d.page_content) <= 300 for d in sources)
