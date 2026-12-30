"""One loan assistant: Chapters 2 to 7 working together."""
import sys
from langchain.agents import create_agent
from langchain.agents.middleware import (
    HumanInTheLoopMiddleware, ModelCallLimitMiddleware,
    PIIMiddleware, ToolCallLimitMiddleware, wrap_model_call)
from langchain.tools import tool
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.store.memory import InMemoryStore
from langgraph.types import Command
from llm_factory import get_llm
from ch02_lcel_structured_output import chain as extractor
from ch05_04_long_term_memory import (
    Customer, get_language, save_language)
from ch07_02_supervisor import (
    approve_loan, ask_document_agent, ask_eligibility_agent,
    ask_policy_agent)

DB = "loan_assistant.db"
KEEP_TURNS = 3

@tool
def capture_request(message: str) -> str:
    """Turn a new loan request into a typed record."""
    return extractor.invoke({"message": message}).model_dump_json()

@wrap_model_call
def recent_turns(request, handler):
    """Send the last few turns, each with its tool calls."""
    starts = [i for i, m in enumerate(request.messages)
              if isinstance(m, HumanMessage)]
    if len(starts) > KEEP_TURNS:
        first = starts[-KEEP_TURNS]
        request = request.override(messages=request.messages[first:])
    return handler(request)

def build_assistant(checkpointer, store):
    return create_agent(
        model=get_llm(),
        tools=[capture_request, ask_document_agent, ask_policy_agent,
               ask_eligibility_agent, approve_loan,
               save_language, get_language],
        system_prompt=(
            "You are a loan assistant. Check documents and eligibility "
            "before approve_loan. If a result starts with CHECK FAILED, "
            "say so and do not approve. Reply in the saved language."),
        context_schema=Customer,
        checkpointer=checkpointer, store=store,
        middleware=[
            PIIMiddleware("email", strategy="redact"),
            PIIMiddleware("credit_card", strategy="mask"),
            recent_turns,
            ModelCallLimitMiddleware(run_limit=10, exit_behavior="end"),
            ToolCallLimitMiddleware(run_limit=8),
            HumanInTheLoopMiddleware(interrupt_on={"approve_loan": {
                "allowed_decisions": ["approve", "reject"]}}),
        ])

def config_for(customer_id, chat):
    """Code builds the thread ID, so a user cannot pick another's."""
    return {"configurable": {"thread_id": f"{customer_id}:{chat}"}}

def send(agent, payload, customer_id, chat):
    if isinstance(payload, str):
        payload = {"messages": [{"role": "user", "content": payload}]}
    return agent.invoke(payload, config_for(customer_id, chat),
                        context=Customer(customer_id))

def decision(approved):
    answer = ({"type": "approve"} if approved
              else {"type": "reject", "message": "Rejected."})
    return Command(resume={"decisions": [answer]})

if __name__ == "__main__":
    text = " ".join(sys.argv[1:]) or "Process APP-2026-001."
    with SqliteSaver.from_conn_string(DB) as saver:
        agent = build_assistant(saver, InMemoryStore())
        config = config_for("C-1", "loan")
        waiting = agent.get_state(config).interrupts  # from last run?
        result = ({"__interrupt__": waiting} if waiting
                  else send(agent, text, "C-1", "loan"))
        while result.get("__interrupt__"):
            request = result["__interrupt__"][0].value
            print("Needs approval:", request["action_requests"][0]["args"])
            ok = input("approve? (y/n): ").strip().lower() == "y"
            result = send(agent, decision(ok), "C-1", "loan")
        print(result["messages"][-1].text)
