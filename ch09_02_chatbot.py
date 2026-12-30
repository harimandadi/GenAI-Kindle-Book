"""A loan help chatbot that remembers the conversation."""
from langchain_core.messages import SystemMessage, trim_messages
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import StateGraph, MessagesState, START, END
from llm_factory import get_llm

SYSTEM = SystemMessage(
    "You are a bank loan help assistant. Be short and clear. "
    "You cannot approve loans or promise approval.")
KEEP = 12  # most recent messages sent to the model

def build_chatbot(checkpointer=None):
    model = get_llm()

    def chat(state: MessagesState):
        recent = trim_messages(
            state["messages"], max_tokens=KEEP, token_counter=len,
            strategy="last", start_on="human")
        return {"messages": [model.invoke([SYSTEM, *recent])]}

    builder = StateGraph(MessagesState)
    builder.add_node("chat", chat)
    builder.add_edge(START, "chat")
    builder.add_edge("chat", END)
    return builder.compile(
        checkpointer=checkpointer or InMemorySaver())

def ask(bot, thread_id, text):
    config = {"configurable": {"thread_id": thread_id}}
    result = bot.invoke({"messages": [("user", text)]}, config)
    return result["messages"][-1].text

if __name__ == "__main__":
    bot = build_chatbot()
    while (text := input("You: ").strip()) not in ("", "quit"):
        print("Bot:", ask(bot, "C-1:help", text))
