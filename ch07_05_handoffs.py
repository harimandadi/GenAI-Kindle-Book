"""Handoffs: one conversation, the active role changes."""
from langchain.agents import AgentState, create_agent
from langchain.agents.middleware import wrap_model_call
from langchain.messages import ToolMessage
from langchain.tools import tool, ToolRuntime
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command
from llm_factory import get_llm
from ch07_01_specialists import APPLICATIONS, check_eligibility

class LoanState(AgentState):
    step: str
    application_id: str

@tool
def hand_to_eligibility(application_id: str,
                        runtime: ToolRuntime) -> Command:
    """Record a known application ID and hand over."""
    known = application_id in APPLICATIONS
    update = {"messages": [ToolMessage(
        "Handed to eligibility." if known else "Unknown application.",
        tool_call_id=runtime.tool_call_id)]}
    if known:
        update.update(step="eligibility", application_id=application_id)
    return Command(update=update)

STEPS = {
    "intake": ("You collect the application ID.",
               [hand_to_eligibility]),
    "eligibility": ("You check eligibility for {id}.",
                    [check_eligibility]),
}

@wrap_model_call
def apply_step(request, handler):
    prompt, tools = STEPS[request.state.get("step", "intake")]
    return handler(request.override(
        system_prompt=prompt.format(
            id=request.state.get("application_id", "")),
        tools=tools))

def build_agent():
    return create_agent(
        model=get_llm(),
        tools=[hand_to_eligibility, check_eligibility],
        state_schema=LoanState, middleware=[apply_step],
        checkpointer=InMemorySaver())

if __name__ == "__main__":
    agent = build_agent()
    config = {"configurable": {"thread_id": "chat-1"}}
    for text in ["My application is APP-2026-001.", "Am I eligible?"]:
        result = agent.invoke(
            {"messages": [{"role": "user", "content": text}]}, config)
        print(result["messages"][-1].text)
