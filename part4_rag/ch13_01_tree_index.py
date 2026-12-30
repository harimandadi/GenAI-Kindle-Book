"""A tree index: the document's own headings, no vectors."""
from dataclasses import dataclass, field
from pathlib import Path
from ch12_01_etl import DOCS, clean

@dataclass
class Node:
    id: str
    title: str
    text: str = ""
    children: list = field(default_factory=list)

def build_tree(path):
    """Turn markdown headings into a tree of sections."""
    root = Node(path.stem, path.stem.replace("_", " "))
    stack, count = [(1, root)], 0
    for line in clean(path.read_text("utf-8")).splitlines():
        level = len(line) - len(line.lstrip("#"))
        if level == 1:
            root.title = line.lstrip("# ")
        elif level > 1:
            count += 1
            node = Node(f"{path.stem}.{count}", line.lstrip("# "))
            while stack[-1][0] >= level:
                stack.pop()
            stack[-1][1].children.append(node)
            stack.append((level, node))
        elif line.strip():
            stack[-1][1].text += line.strip() + " "
    return root

def build_forest(folder=DOCS):
    return [build_tree(p) for p in sorted(Path(folder).glob("*.md"))]

def outline(node, depth=0):
    yield f"{'  ' * depth}[{node.id}] {node.title}"
    for child in node.children:
        yield from outline(child, depth + 1)

if __name__ == "__main__":
    for tree in build_forest():
        print(*outline(tree), sep="\n")
