"""Look back at a run, then branch from an earlier point."""
from langgraph.checkpoint.memory import InMemorySaver
from ch08_02_routing import build_graph

def build_saved_graph():
    return build_graph().builder.compile(
        checkpointer=InMemorySaver())

def history(graph, config):
    """Oldest first: which node was about to run, at each save."""
    saved = list(graph.get_state_history(config))
    return list(reversed(saved))

def what_if(graph, config, amount):
    """Fork before 'check' with a different amount."""
    before = next(s for s in graph.get_state_history(config)
                  if s.next == ("check",))
    fork = graph.update_state(before.config,
                              {"amount_inr": amount})
    return graph.invoke(None, fork)

if __name__ == "__main__":
    graph = build_saved_graph()
    config = {"configurable": {"thread_id": "APP-2026-001"}}
    graph.invoke({"application_id": "APP-2026-001",
                  "amount_inr": 900000}, config)
    for snapshot in history(graph, config):
        print(snapshot.metadata["step"], snapshot.next)
    print("what if 400000:",
          what_if(graph, config, 400000)["outcome"])
