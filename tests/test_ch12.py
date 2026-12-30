import shutil
from types import SimpleNamespace as NS
import pytest
from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda
from langgraph.checkpoint.memory import InMemorySaver
import ch12_01_etl as etl
import ch12_02_pdf as pdf
import ch12_04_persistent as saved
import ch12_03_index as indexing
import ch12_05_hybrid as hybrid
import ch12_06_rerank as ranking
import ch12_07_evaluate as evaluate
import ch12_08_agentic_rag as rag
import ch12_09_deep_agent as deep
from conftest import FakeLLM

EMB = DeterministicFakeEmbedding(size=32)

class Scripted:
    """Returns the next scripted reply, structured or plain."""
    def __init__(self, *replies):
        self.replies = list(replies)
    def with_structured_output(self, shape):
        return RunnableLambda(lambda _: shape(**self.replies.pop(0)))
    def invoke(self, prompt):
        return AIMessage(self.replies.pop(0))

@pytest.fixture(scope="module")
def retriever():
    return hybrid.build_retriever(EMB)

def test_etl_redacts_and_labels():
    chunks = etl.build_chunks()
    text = " ".join(c.page_content for c in chunks)
    assert "@" not in text and "[EMAIL]" in text
    assert all(c.metadata["id"] and c.metadata["section"]
               for c in chunks)

def test_only_changes_are_indexed(tmp_path):
    folder = tmp_path / "docs"
    shutil.copytree(etl.DOCS, folder)
    store, records = indexing.new_index(EMB)
    first = indexing.refresh(store, records, folder)
    again = indexing.refresh(store, records, folder)
    assert again["num_skipped"] == first["num_added"]
    (folder / "car_loan.md").unlink()
    gone = indexing.refresh(store, records, folder)
    assert gone["num_deleted"] == 4

def test_product_filter(retriever):
    docs = retriever.hybrid("late EMI fee", "car")
    assert {d.metadata["product"] for d in docs} == {"car"}

def test_keyword_search_quality(retriever):
    result = evaluate.compare(retriever)
    assert result["keyword"]["hit@k"] >= 0.8

@pytest.mark.parametrize("reply, expected", [
    ({"ids": ["home-2", "made-up"]}, ["home-2"]),
    ({"ids": []}, ["home-1", "home-2"])])
def test_rerank_keeps_only_real_ids(retriever, reply, expected):
    docs = [retriever.chunks["home-1"], retriever.chunks["home-2"]]
    out = ranking.rerank("q", docs, Scripted(reply))
    assert [d.metadata["id"] for d in out] == expected

def plan(query="late EMI fee", product="home"):
    return {"query": query, "product": product}

RANK = {"ids": ["home-4"]}
GOOD = {"text": "2 percent", "sources": ["home-4"]}

def ask(retriever, *replies):
    graph = rag.build_graph(retriever, Scripted(*replies))
    return graph.invoke({"question": "late EMI fee"})

def test_answer_keeps_real_citations(retriever):
    out = ask(retriever, plan(), RANK, {"relevant": True}, GOOD)
    assert out["sources"] == ["home-4"]

def test_agent_filters_by_product(retriever):
    out = ask(retriever, plan(), RANK, {"relevant": True}, GOOD)
    assert all(i.startswith("home-") for i in out["ids"])

def test_follow_up_uses_the_new_product(retriever):
    model = Scripted(
        plan(), RANK, {"relevant": True}, GOOD,
        plan("late EMI fee on a car loan", "car"),
        {"ids": ["car-3"]}, {"relevant": True},
        {"text": "3 percent", "sources": ["car-3"]})
    graph = rag.build_graph(retriever, model, InMemorySaver())
    chat = {"configurable": {"thread_id": "t1"}}
    graph.invoke({"question": "Home loan late fee?"}, chat)
    out = graph.invoke({"question": "And for a car loan?"}, chat)
    assert out["sources"] == ["car-3"] and out["tries"] == 1
    assert len(out["history"]) == 2

def test_invented_citation_is_refused(retriever):
    out = ask(retriever, plan(), RANK, {"relevant": True},
              {"text": "No fee!", "sources": ["home-99"]})
    assert out["answer"] == rag.UNKNOWN

def test_retry_is_limited(retriever):
    out = ask(retriever, plan(), RANK, {"relevant": False},
              "new query", RANK, {"relevant": False})
    assert out["answer"] == rag.UNKNOWN
    assert out["tries"] == rag.MAX_TRIES

def test_pdf_pages_are_labelled():
    chunks = pdf.build_pdf_chunks()
    assert [c.metadata["id"] for c in chunks] == [
        "personal-p1-1", "personal-p2-1"]
    assert chunks[1].metadata["section"] == "page 2"

def test_saved_index_survives_a_restart(tmp_path):
    _, first = saved.open_index(tmp_path, EMB)
    retriever, again = saved.open_index(tmp_path, EMB)
    assert again["num_added"] == 0
    assert again["num_skipped"] == first["num_added"]
    docs = retriever.hybrid("late EMI fee", "personal")
    assert {d.metadata["product"] for d in docs} == {"personal"}

def call(name, **args):
    return AIMessage("", tool_calls=[
        {"name": name, "args": args, "id": name}])

def test_deep_agent_saves_and_delegates(monkeypatch, retriever):
    monkeypatch.setattr(deep.uuid, "uuid4",
                        lambda: NS(hex="batch1"))
    path = "/retrieved/batch1/home-4.md"
    model = FakeLLM(messages=iter([
        call("search_policy", query="late fee", product="home"),
        call("task", subagent_type="passage-analyst",
             description=f"Read {path}"),
        call("read_file", file_path=path),     # the analyst
        AIMessage("2 percent (home-4)"),       # the analyst
        AIMessage("Home late fee: 2 percent (home-4).")]))
    agent = deep.build_agent(retriever, model)
    out = agent.invoke({"messages": [("user", "late fee?")]})
    assert path in out["files"]
    assert out["messages"][-1].text.endswith("(home-4).")
