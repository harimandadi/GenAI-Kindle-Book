"""Turn reviewed failures into new golden examples."""
from ch15_01_golden import NAME, clean, example_id

def from_review(run, review):
    """review: {"source": ..., "fact": ...} from a person."""
    if not review.get("fact"):
        return None          # no expected result, no example
    question = clean(run.inputs["question"])
    return {
        "id": example_id(question),
        "inputs": {"question": question},
        "outputs": {"source": review.get("source"),
                    "fact": review["fact"]},
        "metadata": {"answerable": bool(review.get("source")),
                     "from_run": str(run.id)},
        "split": "full",
    }

def add_reviewed(client, pairs, name=NAME):
    """pairs: (run, review). Skip repeats and unfinished ones."""
    have = {e.id for e in client.list_examples(
        dataset_name=name)}
    new = {}
    for run, review in pairs:
        row = from_review(run, review)
        if row and row["id"] not in have:
            new[row["id"]] = row
    if new:
        client.create_examples(
            dataset_name=name, examples=list(new.values()))
    return len(new)
