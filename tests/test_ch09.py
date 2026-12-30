import json
import re
from types import SimpleNamespace as NS
from langchain_core.messages import AIMessage, AIMessageChunk
from langchain_core.outputs import ChatGenerationChunk
import ch09_01_state as state
import ch09_02_chatbot as chat
import ch09_03_chatbot_tools as tools
import ch09_04_time_travel as travel
from conftest import FakeLLM, SEEN

APP = "APP-2026-001"

class StreamingFake(FakeLLM):
    """Also streams tool calls, as a real model does."""
    def _stream(self, messages, *args, **kwargs):
        reply = next(self.messages)
        calls = [{"name": c["name"], "id": c["id"], "index": i,
                  "args": json.dumps(c["args"])}
                 for i, c in enumerate(reply.tool_calls)]
        words = re.split(r"(\s)", reply.content)
        for i, word in enumerate(words):
            yield ChatGenerationChunk(message=AIMessageChunk(
                word, tool_call_chunks=calls if i == 0 else []))

def use(monkeypatch, module, *replies):
    model = FakeLLM(messages=iter(replies))
    monkeypatch.setattr(module, "get_llm", lambda: model)

def test_output_hides_internal_fields():
    out = state.build_graph().invoke(
        {"application_id": APP, "documents": ["income proof"]})
    assert set(out) == {"application_id", "missing"}
    assert "identity proof" in out["missing"]

def test_custom_reducer_removes_duplicates():
    assert state.merge_documents(["a"], ["a", "b"]) == ["a", "b"]

def test_chatbot_remembers_only_its_own_thread(monkeypatch):
    use(monkeypatch, chat, *[AIMessage("ok")] * 3)
    bot = chat.build_chatbot()
    chat.ask(bot, "C-1", "My name is Ravi")
    SEEN.clear()
    chat.ask(bot, "C-1", "What is my name?")
    assert "My name is Ravi" in SEEN
    SEEN.clear()
    chat.ask(bot, "C-2", "What is my name?")
    assert "My name is Ravi" not in SEEN

def test_tool_chatbot_streams_only_model_text(monkeypatch):
    call = AIMessage("", tool_calls=[{
        "name": "check_application", "id": "c1",
        "args": {"application_id": APP}}])
    model = StreamingFake(
        messages=iter([call, AIMessage("It is eligible")]))
    monkeypatch.setattr(tools, "get_llm", lambda: model)
    bot = tools.build_chatbot()
    text = "".join(tools.stream_reply(bot, "C-1", "Check it"))
    assert text == "It is eligible"

def test_tool_refuses_another_customer():
    who = NS(context=tools.Customer("C-2"))
    out = tools.check_application.func(APP, who)
    assert out.startswith("No access")

def test_fork_keeps_the_original_history():
    graph = travel.build_saved_graph()
    config = {"configurable": {"thread_id": "t"}}
    graph.invoke({"application_id": APP,
                  "amount_inr": 900000}, config)
    count = len(travel.history(graph, config))
    out = travel.what_if(graph, config, 400000)
    assert out["outcome"].startswith("ELIGIBLE")
    assert len(travel.history(graph, config)) > count
