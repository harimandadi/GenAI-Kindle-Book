"""Hybrid search: keywords and meaning, joined by rank."""
import re
from rank_bm25 import BM25Okapi
from ch12_01_etl import build_chunks
from ch12_03_index import new_index, refresh

def tokens(text):
    return re.findall(r"[a-z0-9]+", text.lower())

class Retriever:
    def __init__(self, chunks, store):
        self.chunks = {c.metadata["id"]: c for c in chunks}
        self.ids = list(self.chunks)
        self.bm25 = BM25Okapi(
            [tokens(self.chunks[i].page_content) for i in self.ids])
        self.store = store

    def allowed(self, product):
        return [i for i in self.ids if product in
                (None, self.chunks[i].metadata["product"])]

    def keyword(self, query, product=None, k=8):
        scores = dict(zip(self.ids, self.bm25.get_scores(
            tokens(query))))
        found = [i for i in self.allowed(product) if scores[i] > 0]
        return sorted(found, key=scores.get, reverse=True)[:k]

    def vector(self, query, product=None, k=8):
        allowed = set(self.allowed(product))
        hits = self.store.similarity_search(
            query, k=k,
            filter=lambda d: d.metadata["id"] in allowed)
        return [d.metadata["id"] for d in hits]

    def hybrid(self, query, product=None, k=4):
        """Reciprocal rank fusion of both result lists."""
        score = {}
        for ranking in (self.keyword(query, product),
                        self.vector(query, product)):
            for rank, i in enumerate(ranking, 1):
                score[i] = score.get(i, 0) + 1 / (60 + rank)
        best = sorted(score, key=score.get, reverse=True)[:k]
        return [self.chunks[i] for i in best]

def build_retriever(embeddings=None):
    store, records = new_index(embeddings)
    refresh(store, records)
    return Retriever(build_chunks(), store)

if __name__ == "__main__":
    for doc in build_retriever().hybrid("late EMI fee", "home"):
        print(doc.metadata["id"], doc.metadata["section"])
