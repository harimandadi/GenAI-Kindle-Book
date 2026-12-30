"""The model reads the outline and walks down the tree."""
import re
from pydantic import BaseModel
from llm_factory import get_llm
from ch13_01_tree_index import build_forest

class Pick(BaseModel):
    ids: list[str]

def choose(model, question, nodes):
    menu = "\n".join(f"[{n.id}] {n.title}" for n in nodes)
    picked = model.with_structured_output(Pick).invoke(
        "Choose up to 2 sections likely to hold the answer. "
        f"Return none if none fit.\nQuestion: {question}\n{menu}")
    by_id = {n.id: n for n in nodes}
    return [by_id[i] for i in picked.ids if i in by_id][:2]

def search(question, forest=None, model=None, max_depth=3):
    """Return the chosen sections and the path taken."""
    model = model or get_llm()
    level, found, path = forest or build_forest(), [], []
    for _ in range(max_depth):
        chosen = choose(model, question, level)
        path += [n.id for n in chosen]
        found += [n for n in chosen if n.text]
        level = [c for n in chosen for c in n.children]
        if not level:
            break
    return found, path

COMMON = set("a an the is are i my me of on to for in and or if it "
             "what how can do does much loan".split())

def words(text):
    return set(re.findall(r"[a-z0-9]+", text.lower())) - COMMON

def keyword_search(question, forest, product="", k=2):
    """Fallback: rank sections by the words they share."""
    stack, scored = list(forest), []
    while stack:
        node = stack.pop(0)
        stack += node.children
        shared = words(question) & words(f"{node.title} {node.text}")
        if node.text and shared and node.id.startswith(product):
            scored.append((len(shared), node))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [node for _, node in scored[:k]]

if __name__ == "__main__":
    nodes, path = search("What is the late fee on a car loan?")
    print("path:", path)
    for node in nodes:
        print(node.id, node.text)
