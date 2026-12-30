"""Small model for easy turns, large model for hard ones."""
from langchain.agents import create_agent
from langchain.agents.middleware import (
    ModelFallbackMiddleware, wrap_model_call)
from llm_factory import get_llm

HARD = ("compare", "why", "explain", "dispute", "foreclos",
        "restructur")

def is_hard(messages):
    asked = [m.text for m in messages if m.type == "human"]
    text = asked[-1].lower() if asked else ""
    return len(text) > 200 or any(word in text for word in HARD)

def route_by_difficulty(small, large, hard=is_hard):
    @wrap_model_call
    def pick_model(request, handler):
        model = large if hard(request.messages) else small
        return handler(request.override(model=model))
    return pick_model

def build_routed_agent(small, large, backup, tools=()):
    return create_agent(
        small, tools=list(tools),
        middleware=[
            route_by_difficulty(small, large),  # choose first
            ModelFallbackMiddleware(backup),    # then protect it
        ])

if __name__ == "__main__":
    agent = build_routed_agent(     # gateway aliases
        get_llm("bank-chat"), get_llm("bank-chat"),
        get_llm("bank-chat-backup"))
    result = agent.invoke(
        {"messages": [("user", "Explain foreclosure charges")]})
    print(result["messages"][-1].text)
