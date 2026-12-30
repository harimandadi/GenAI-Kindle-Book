"""The agent loop, built by hand, so you can see tool calling."""
from langchain.tools import tool
from langchain_core.messages import SystemMessage
from langgraph.graph import StateGraph, MessagesState, START
from langgraph.prebuilt import ToolNode, tools_condition
from llm_factory import get_llm
from ch06_01_workflow import check_rules

@tool
def check_eligibility(application_id: str, amount: float) -> str:
    """Check an amount in INR against the loan rules."""
    return check_rules(application_id, amount)

TOOLS = [check_eligibility]
SYSTEM = SystemMessage(
    "You help a loan officer. Use the tool for eligibility. "
    "You cannot approve loans.")

def build_graph():
    model = get_llm().bind_tools(TOOLS)

    def call_model(state: MessagesState):
        reply = model.invoke([SYSTEM, *state["messages"]])
        return {"messages": [reply]}

    builder = StateGraph(MessagesState)
    builder.add_node("model", call_model)
    builder.add_node("tools", ToolNode(TOOLS))
    builder.add_edge(START, "model")
    builder.add_conditional_edges("model", tools_condition)
    builder.add_edge("tools", "model")
    return builder.compile()

if __name__ == "__main__":
    result = build_graph().invoke(
        {"messages": [("user", "Is APP-2026-001 eligible "
                               "for 400000 INR?")]},
        {"recursion_limit": 8})
    for message in result["messages"]:
        message.pretty_print()
