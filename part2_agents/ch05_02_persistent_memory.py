# file: ch05_02_persistent_memory.py
import sys
from langgraph.checkpoint.sqlite import SqliteSaver
from ch05_01_short_term_memory import build_agent, ask

DB = "loan_memory.db"

if __name__ == "__main__":
    text = " ".join(sys.argv[1:]) or "What is my application ID?"
    with SqliteSaver.from_conn_string(DB) as saver:
        print(ask(build_agent(saver), text, "ravi-1"))
