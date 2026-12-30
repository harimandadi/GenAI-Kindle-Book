"""The golden set: questions with the result we expect."""
import uuid
from datetime import datetime, timezone
from langsmith import schemas
from langsmith.anonymizer import create_anonymizer
from ch12_08_agentic_rag import UNKNOWN
from ch14_03_redact import RULES, safe_client

NAME = "loan-policy-golden"
SPACE = uuid.uuid5(uuid.NAMESPACE_DNS, NAME)
clean = create_anonymizer(RULES)

# question, source that must be cited, fact, split
ROWS = [
    ("What is the late fee on a home loan?",
     "home-4", "2 percent", "smoke"),
    ("What is the late EMI fee for a car loan?",
     "car-3", "3 percent", "smoke"),
    ("What CIBIL score do I need for a home loan?",
     "home-1", "700", "smoke"),
    ("What is the largest home loan you can propose?",
     "home-2", "500000", "full"),
    ("Can I repay my home loan early?",
     "home-5", "12 months", "full"),
    ("Which papers do I submit for a home loan?",
     "home-6", "identity proof", "full"),
    ("Do you approve home loans automatically?",
     "home-3", "manager", "full"),
    # Not in the documents: the right answer is "not found".
    ("What is the interest rate on a gold loan?",
     None, UNKNOWN, "smoke"),
]

def example_id(question):
    """The same question always gets the same ID."""
    return uuid.uuid5(SPACE, question)

def records():
    return [{
        "id": example_id(question),
        "inputs": {"question": question},
        "outputs": {"source": source, "fact": fact},
        "metadata": {"answerable": source is not None},
        "split": split,
    } for question, source, fact, split in ROWS]

def local_examples(split=None):
    """Examples in memory, for runs without an account."""
    dataset_id = uuid.uuid5(SPACE, "dataset")
    now = datetime.now(timezone.utc)
    return [schemas.Example(
        id=r["id"], inputs=r["inputs"], outputs=r["outputs"],
        metadata=r["metadata"], dataset_id=dataset_id,
        created_at=now)
        for r in records()
        if split in (None, r["split"])]

def push(client, name=NAME):
    """Create the dataset once; add only examples it lacks."""
    if not client.has_dataset(dataset_name=name):
        client.create_dataset(
            name, description="Loan policy questions")
    have = {e.id for e in client.list_examples(
        dataset_name=name)}
    new = [r for r in records() if r["id"] not in have]
    if new:
        client.create_examples(dataset_name=name, examples=new)
    return len(new)

if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    print("added", push(safe_client()))
