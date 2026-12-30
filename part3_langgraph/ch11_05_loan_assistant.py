"""The connected assistant: chat, a queue, the case, the manager."""
from langchain.tools import tool, ToolRuntime
from langgraph.checkpoint.sqlite import SqliteSaver
import loan_records as records
from ch05_04_long_term_memory import Customer
from ch11_03_chatbot_approval import build_chatbot, talk
from ch11_04_loan_graph import DB, build_graph, decide, start

@tool
def submit_request(application_id: str, message: str,
                   runtime: ToolRuntime[Customer]) -> str:
    """Send a loan request, in the customer's words, for review."""
    if not records.owns(runtime.context.customer_id, application_id):
        return "No access to that application."
    records.run("INSERT OR REPLACE INTO requests VALUES (?, ?)",
                application_id, message)
    return "Received. It is waiting for review."

@tool
def application_status(application_id: str,
                       runtime: ToolRuntime[Customer]) -> str:
    """Tell the customer where an application stands."""
    if not records.owns(runtime.context.customer_id, application_id):
        return "No access to that application."
    state, note = records.get_status(application_id)
    if state == "REFERRED":  # internal reasons stay inside
        note = "A loan officer will contact you."
    return f"{state}. {note}"

def process_queue(cases):
    """A worker: runs outside the chat, one case at a time."""
    rows, _ = records.run("SELECT id, message FROM requests")
    for application_id, message in rows:
        start(cases, application_id, message)
        records.run("DELETE FROM requests WHERE id = ?",
                    application_id)
    return len(rows)

def build_assistant(checkpointer):
    return build_chatbot(checkpointer,
                         [submit_request, application_status])

if __name__ == "__main__":
    print("Chat, or type /work, /approve ID, /reject ID, quit")
    with SqliteSaver.from_conn_string(DB) as saver:
        cases, bot = build_graph(saver), build_assistant(saver)
        while (text := input("> ").strip()) not in ("", "quit"):
            command, _, case = text.partition(" ")
            if command == "/work":
                print("Processed:", process_queue(cases))
            elif command in ("/approve", "/reject"):
                done = decide(cases, case,
                              command == "/approve", "MGR-7")
                print(done["status"] if done else "Nothing waiting")
            else:
                print("Bot:", talk(bot, "C-1", text))
