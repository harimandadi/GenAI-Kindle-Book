"""Measure retrieval before you change it."""
from ch12_05_hybrid import build_retriever

GOLDEN = [  # question, product, section that must be found
    ("minimum CIBIL score", "home", "Eligibility"),
    ("late EMI fee", "car", "Repayment > Late payment"),
    ("can I pay the loan early", "home", "Repayment > Prepayment"),
    ("largest home loan amount", "home", "Loan limit"),
    ("papers I must submit", "home", "Documents"),
]

def score(search, k=3):
    """hit@k: found at all. MRR: how near the top."""
    hits, reciprocal = 0, 0.0
    for question, product, wanted in GOLDEN:
        docs = search(question, product)[:k]
        sections = [d.metadata["section"] for d in docs]
        if wanted in sections:
            hits += 1
            reciprocal += 1 / (sections.index(wanted) + 1)
    n = len(GOLDEN)
    return {"hit@k": hits / n, "mrr": round(reciprocal / n, 2)}

def compare(retriever):
    def by(method):
        return lambda q, p: [retriever.chunks[i]
                             for i in method(q, p)]
    return {"keyword": score(by(retriever.keyword)),
            "vector": score(by(retriever.vector)),
            "hybrid": score(retriever.hybrid)}

if __name__ == "__main__":
    for name, result in compare(build_retriever()).items():
        print(name, result)
