"""Watch each step as it runs, and keep the state afterwards."""
from langgraph.checkpoint.memory import InMemorySaver
from ch08_02_routing import build_graph

def build_saved_graph():
    builder = build_graph().builder  # same nodes and edges
    return builder.compile(checkpointer=InMemorySaver())

def run(graph, amount, thread_id):
    config = {"configurable": {"thread_id": thread_id}}
    request = {"application_id": "APP-2026-001",
               "amount_inr": amount}
    for update in graph.stream(request, config,
                               stream_mode="updates"):
        for node, change in update.items():
            print(f"{node}: {change['trail']}")
    return graph.get_state(config).values

if __name__ == "__main__":
    graph = build_saved_graph()
    values = run(graph, 400000, "APP-2026-001")
    print(values["outcome"])
    print(graph.get_graph().draw_mermaid())
