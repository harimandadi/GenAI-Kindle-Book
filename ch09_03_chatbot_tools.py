"""The chatbot gets tools and streams its reply as it is written."""
from langchain.tools import tool, ToolRuntime
from langchain_core.messages import AIMessageChunk, SystemMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import StateGraph, MessagesState, START
from langgraph.prebuilt import ToolNode, tools_condition
from llm_factory import get_llm
from ch05_04_long_term_memory import Customer
from ch07_01_specialists import eligibility, missing
from loan_records import owns

SYSTEM = SystemMessage(
    "You are a loan assistant. Use tools for facts about an "
    "application. Never guess. You cannot approve loans.")

@tool
def check_application(application_id: str,
                      runtime: ToolRuntime[Customer]) -> str:
    """Check the eligibility rules and documents of a loan."""
    if not owns(runtime.context.customer_id, application_id):
        return "No access to that application."
    gaps = ", ".join(missing(application_id)) or "none"
    return f"{eligibility(application_id)}; missing: {gaps}"

TOOLS = [check_application]

def build_chatbot(checkpointer=None):
    model = get_llm().bind_tools(TOOLS)

    def chat(state: MessagesState):
        reply = model.invoke([SYSTEM, *state["messages"]])
        return {"messages": [reply]}

    builder = StateGraph(MessagesState, context_schema=Customer)
    builder.add_node("chat", chat)
    builder.add_node("tools", ToolNode(TOOLS))
    builder.add_edge(START, "chat")
    builder.add_conditional_edges("chat", tools_condition)
    builder.add_edge("tools", "chat")
    return builder.compile(
        checkpointer=checkpointer or InMemorySaver())

def stream_reply(bot, customer_id, text):
    """Yield the reply a piece at a time."""
    config = {"configurable": {"thread_id": f"{customer_id}:chat"},
              "recursion_limit": 8}
    for chunk, meta in bot.stream(
            {"messages": [("user", text)]}, config,
            context=Customer(customer_id), stream_mode="messages"):
        from_model = isinstance(chunk, AIMessageChunk)
        if from_model and meta["langgraph_node"] == "chat":
            yield chunk.text

if __name__ == "__main__":
    bot = build_chatbot()
    while (text := input("You: ").strip()) not in ("", "quit"):
        print("Bot: ", end="")
        for piece in stream_reply(bot, "C-1", text):
            print(piece, end="", flush=True)
        print()
