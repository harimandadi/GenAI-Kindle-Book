"""Chapter 21 checks. No model, network or account is needed."""
import json
import httpx
import pytest
from conftest import FakeLLM
from langchain.messages import AIMessage
from langchain_core.embeddings import DeterministicFakeEmbedding
from langgraph.checkpoint.memory import InMemorySaver
import ch12_05_hybrid as hybrid
import ch12_08_agentic_rag as rag
import llm_factory
from ch21_02_tenant_keys import TENANTS, create_keys
from ch21_03_ledger import Ledger, OverBudget, cost_of, metered
from ch21_04_routing import build_routed_agent
from ch21_05_cache import AnswerCache, CachedPolicy
from ch21_06_batch import build_lines, read_results, submit
from test_ch12 import GOOD, RANK, Scripted, plan

def says(text):
    return FakeLLM(messages=iter([AIMessage(text)] * 5))

def test_gateway_provider_uses_the_virtual_key(monkeypatch):
    monkeypatch.setattr(llm_factory, "PROVIDER", "gateway")
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw:4000/v1")
    monkeypatch.setenv("LLM_GATEWAY_KEY", "sk-virtual")
    model = llm_factory.get_llm()
    assert model.model_name == "bank-chat"
    assert model.openai_api_base == "http://gw:4000/v1"
    assert model.openai_api_key.get_secret_value() == "sk-virtual"
    assert model.max_retries == 0

def test_tenant_keys_carry_their_limits():
    sent = []

    def gateway(request):
        sent.append(json.loads(request.content))
        return httpx.Response(200, json={"key": "sk-new-1234"})

    client = httpx.Client(transport=httpx.MockTransport(gateway),
                          base_url="http://gw:4000")
    assert set(create_keys(client)) == set(TENANTS)
    assert all(b["max_budget"] and b["rpm_limit"] for b in sent)

def usage(sent, received):
    return {"input_tokens": sent, "output_tokens": received,
            "total_tokens": sent + received}

def test_ledger_charges_the_real_usage(tmp_path):
    ledger = Ledger(tmp_path / "s.db", {"web": 1.0})
    reply = AIMessage("ok", usage_metadata=usage(1000, 500))
    model = FakeLLM(messages=iter([reply]))
    metered(ledger, "web", 0.5,
            lambda config: model.invoke("hi", config))
    with ledger.connect() as db:
        spent = ledger.spent(db, "web", ledger.today())
    assert spent == pytest.approx(cost_of(usage(1000, 500)))

def test_over_budget_stops_before_the_model(tmp_path):
    ledger = Ledger(tmp_path / "s.db", {"web": 0.01})
    calls = []
    with pytest.raises(OverBudget):
        metered(ledger, "web", 0.02, calls.append)
    assert calls == []

def test_cached_tokens_cost_less():
    cached = {**usage(2000, 0),
              "input_token_details": {"cache_read": 1500}}
    assert cost_of(cached) < cost_of(usage(2000, 0))

def ask(agent, text):
    return agent.invoke(
        {"messages": [("user", text)]})["messages"][-1].text

def test_routing_and_fallback_keep_their_order():
    agent = build_routed_agent(says("small"), says("large"),
                               says("backup"))
    assert ask(agent, "What is the late fee?") == "small"
    assert ask(agent, "Explain this charge") == "large"

    class Down(FakeLLM):
        def _generate(self, *args, **kwargs):
            raise TimeoutError

    agent = build_routed_agent(Down(messages=iter([])),
                               says("large"), says("backup"))
    assert ask(agent, "What is the late fee?") == "backup"

def policy(cache, turns=2):
    model = Scripted(*(plan(), RANK, {"relevant": True}, GOOD)
                     * turns)
    retriever = hybrid.build_retriever(
        DeterministicFakeEmbedding(size=32))
    graph = rag.build_graph(retriever, model, InMemorySaver())
    return CachedPolicy(graph, cache)

def thread(name):
    return {"configurable": {"thread_id": name}}

def test_second_customer_is_served_from_the_cache():
    cached = policy(AnswerCache("v1"), turns=1)   # one answer only
    asked = {"question": "What is the late fee?"}
    first = cached.invoke(asked, thread("a"))
    second = cached.invoke(asked, thread("b"))
    assert second["answer"] == first["answer"]
    history = cached.graph.get_state(thread("b")).values["history"]
    assert history == ["What is the late fee?"]

def test_new_index_or_tenant_means_a_new_answer():
    cache = AnswerCache("v1")
    cache.put("retail", "Late fee?", {"answer": "2%"})
    assert cache.get("retail", "  late  FEE? ")
    assert cache.get("corporate", "Late fee?") is None
    cache.version = "v2"
    assert cache.get("retail", "Late fee?") is None

def test_batch_round_trip(tmp_path):
    lines = build_lines({"A": "one", "B": "two"}, "m", "Sum up")
    assert json.loads(lines[1])["custom_id"] == "B"

    class Files:
        def create(self, file, purpose):
            return type("F", (), {"id": "file-1"})

    class Batches:
        def create(self, **options):
            assert options["completion_window"] == "24h"
            return type("B", (), {"id": "batch-1"})

    client = type("C", (), {"files": Files(), "batches": Batches()})
    assert submit(client, tmp_path / "in.jsonl", lines) == "batch-1"
    body = {"choices": [{"message": {"content": "done"}}]}
    out = "\n".join(json.dumps(r) for r in [
        {"custom_id": "B",
         "response": {"status_code": 200, "body": body}},
        {"custom_id": "A", "error": {"code": "x"}}])
    assert read_results(out) == ({"B": "done"}, ["A"])

def test_guard_and_cache_behind_the_real_api(tmp_path, monkeypatch):
    import ch20_06_guarded_app as guarded
    from test_ch17 import auth, question, service
    with service(tmp_path, monkeypatch) as client:
        services = client.services
        retriever = hybrid.build_retriever(
            DeterministicFakeEmbedding(size=32))
        monkeypatch.setattr(guarded, "load_settings", lambda: None)
        monkeypatch.setattr(guarded, "build_services",
                            lambda settings: services)
        monkeypatch.setattr(guarded, "open_index",
                            lambda: (retriever, None))
        monkeypatch.setattr(rag, "get_llm", lambda: Scripted(
            plan(), RANK, {"relevant": True}, GOOD))  # one turn
        cache = AnswerCache("v1")
        guarded.app(wrap=lambda g: CachedPolicy(g, cache))
        for path, chat in (("/v1/questions", "a"),
                           ("/v1/questions/stream", "b")):
            reply = client.post(
                path, json=question(conversation=chat),
                headers=auth(client))
            assert "sources" in reply.text
