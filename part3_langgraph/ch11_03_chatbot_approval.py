"""A chatbot whose sensitive tool has three locks."""
from langchain.tools import tool, ToolRuntime
from langchain_core.messages import SystemMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import StateGraph, MessagesState, START
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.types import Command, interrupt
import loan_records as records
from llm_factory import get_llm
from ch05_04_long_term_memory import Customer
from ch09_03_chatbot_tools import check_application

@tool
def release_sanction_letter(
        application_id: str,
        runtime: ToolRuntime[Customer]) -> str:
    """Release the sanction letter of an approved loan."""
    if not records.owns(runtime.context.customer_id, application_id):
        return "Not released: no access to that application."
    amount = records.approved_amount(application_id)
    if amount is None:
        return "Not released: the loan is not approved."
    if not records.still_valid(application_id, amount):
        return "Not released: the record changed since approval."
    answer = interrupt({"release_letter_for": application_id})
    if answer != "approve":
        return "Not released: the manager rejected it."
    first = records.release_letter(application_id)
    return "Letter released." if first else "Already released."

SYSTEM = SystemMessage(
    "You are a loan assistant. Use tools for facts and actions, "
    "and report their results exactly. You cannot approve loans.")

def build_chatbot(checkpointer=None, extra_tools=()):
    tools = [check_application, release_sanction_letter,
             *extra_tools]
    model = get_llm().bind_tools(tools)

    def chat(state: MessagesState):
        reply = model.invoke([SYSTEM, *state["messages"]])
        return {"messages": [reply]}

    builder = StateGraph(MessagesState, context_schema=Customer)
    builder.add_node("chat", chat)
    builder.add_node("tools", ToolNode(tools))
    builder.add_edge(START, "chat")
    builder.add_conditional_edges("chat", tools_condition)
    builder.add_edge("tools", "chat")
    return builder.compile(
        checkpointer=checkpointer or InMemorySaver())

def talk(bot, customer_id, text):
    """One turn; the manager answers any pause at the terminal."""
    config = {"configurable": {"thread_id": f"{customer_id}:desk"},
              "recursion_limit": 10}
    who = Customer(customer_id)
    result = bot.invoke({"messages": [("user", text)]},
                        config, context=who)
    while result.get("__interrupt__"):
        print("Manager:", result["__interrupt__"][0].value)
        answer = input("approve or reject: ").strip().lower()
        result = bot.invoke(Command(resume=answer), config,
                            context=who)
    return result["messages"][-1].text

if __name__ == "__main__":
    bot = build_chatbot()
    while (text := input("You: ").strip()) not in ("", "quit"):
        print("Bot:", talk(bot, "C-1", text))
