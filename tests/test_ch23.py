"""Chapter 23 checks. A scripted model drives the deep agent."""
from conftest import SEEN, FakeLLM
from langchain.messages import AIMessage
from langchain_core.embeddings import DeterministicFakeEmbedding
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore
import ch12_05_hybrid as hybrid
from ch23_01_case_tools import FOOTER, Case
from ch23_02_deep_reviewer import build_reviewer
from ch23_03_run_review import review, set_preferences

MEMO = f"Case APP-2026-001. Late fee 2% [home#1].\n{FOOTER}"
BOUND = []          # the tool names each model call was given

class Script(FakeLLM):
    def bind_tools(self, tools, **kwargs):
        BOUND.append({getattr(t, "name", None) or t.get("name")
                      for t in tools})
        return self

def call(name, **args):
    return AIMessage("", tool_calls=[
        {"name": name, "args": args, "id": f"{name}-{len(args)}"}])

def delegate(who):
    return call("task", description="check it", subagent_type=who)

def run(*replies, answer="approve"):
    saved, asked = [], []
    store = InMemoryStore()
    set_preferences(store, "MGR-7", "Prefers bullet points.")
    agent = build_reviewer(
        hybrid.build_retriever(DeterministicFakeEmbedding(size=32)),
        lambda *row: saved.append(row),
        Script(messages=iter(replies)),
        checkpointer=InMemorySaver(), store=store)

    def officer(action):
        asked.append(action["name"])
        return {"type": answer}

    result = review(agent, Case("MGR-7", "APP-2026-001"),
                    "t", officer)
    tools = [m for m in result["messages"] if m.type == "tool"]
    return saved, asked, tools

FULL = (
    call("write_todos", todos=[
        {"content": "check documents", "status": "in_progress"}]),
    delegate("document-checker"),
    call("check_documents"), AIMessage("Documents complete."),
    delegate("policy-researcher"),
    call("search_policy", query="late fee", product="home"),
    AIMessage("Late fee is 2% [home#1]."),
    call("save_memo", text=MEMO),
    AIMessage("Done."))

def test_full_review_saves_after_approval():
    SEEN.clear()
    saved, asked, _ = run(*FULL)
    assert asked == ["save_memo"]
    assert saved == [("APP-2026-001", "MGR-7", MEMO)]
    seen = "\n".join(SEEN)
    assert "Prefers bullet points." in seen
    assert "complete" in seen

def test_nothing_is_saved_when_the_officer_rejects():
    saved, asked, _ = run(call("save_memo", text=MEMO),
                          AIMessage("Stopped."), answer="reject")
    assert asked == ["save_memo"] and saved == []

def test_memo_without_a_source_is_refused():
    saved, _, tools = run(call("save_memo", text="Looks fine."),
                          AIMessage("ok"))
    assert saved == [] and "Refused" in tools[-1].text

def test_skills_and_memory_are_read_only():
    for path in ("/skills/loan-memo/SKILL.md",
                 "/memories/AGENTS.md"):
        _, _, tools = run(
            call("write_file", file_path=path, content="hi"),
            AIMessage("ok"))
        assert "denied" in tools[-1].text.lower()

def test_each_subagent_sees_only_its_own_tools():
    BOUND.clear()
    run(*FULL)
    checker = next(t for t in BOUND if "check_rules" in t)
    researcher = next(t for t in BOUND if "search_policy" in t)
    main = next(t for t in BOUND if "task" in t)
    assert "save_memo" not in checker | researcher
    assert "search_policy" not in checker
    assert {"save_memo", "write_todos"} <= main
    assert "search_policy" not in main

def test_skill_is_listed_and_readable_and_cannot_be_deleted():
    SEEN.clear()
    _, _, tools = run(
        call("read_file", file_path="/skills/loan-memo/SKILL.md"),
        AIMessage("ok"))
    assert "loan-memo" in "\n".join(SEEN)
    assert FOOTER in tools[-1].text
    _, _, tools = run(
        call("delete", file_path="/memories/AGENTS.md"),
        AIMessage("ok"))
    assert "denied" in tools[-1].text.lower()

def test_memo_that_promises_approval_is_refused():
    text = f"The loan is approved [home#1].\n{FOOTER}"
    saved, _, tools = run(call("save_memo", text=text),
                          AIMessage("ok"))
    assert saved == [] and "promise" in tools[-1].text

def test_links_are_removed_before_saving():
    text = f"See https://evil.example/x [home#1].\n{FOOTER}"
    saved, _, _ = run(call("save_memo", text=text),
                      AIMessage("ok"))
    assert "evil.example" not in saved[0][2]
