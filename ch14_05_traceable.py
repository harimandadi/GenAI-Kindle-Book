"""Trace your own Python functions with @traceable."""
from langsmith import traceable, tracing_context
from ch12_05_hybrid import build_retriever
from ch14_03_redact import safe_client

def only_ids(docs):
    """Log where the text came from, not the whole text."""
    return {"ids": [d.metadata["id"] for d in docs]}

def without_contact(inputs):
    return {k: v for k, v in inputs.items() if k != "email"}

@traceable(run_type="retriever", name="policy_search",
           process_inputs=lambda i: {"query": i["query"],
                                     "product": i["product"]},
           process_outputs=only_ids)
def policy_search(retriever, query, product):
    return retriever.hybrid(query, product)

@traceable(run_type="tool", name="emi_limit_check",
           process_inputs=without_contact)
def within_limit(amount_inr, limit_inr, email=""):
    return {"allowed": 0 < amount_inr <= limit_inr}

@traceable(name="eligibility_answer",
           process_inputs=lambda i: {"amount_inr": i["amount_inr"]})
def check_request(retriever, amount_inr):
    docs = policy_search(retriever, "home loan limit", "home")
    result = within_limit(amount_inr, 500000)
    return {**result, "sources": [d.metadata["id"] for d in docs]}

if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    with tracing_context(client=safe_client()):
        print(check_request(build_retriever(), 450000))
