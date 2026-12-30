"""Keep the index on disk, so a restart does not rebuild it."""
from pathlib import Path
from langchain_chroma import Chroma
from langchain_classic.indexes import SQLRecordManager
from langchain_core.indexing import index
from llm_factory import get_embeddings
from ch12_01_etl import build_chunks
from ch12_02_pdf import build_pdf_chunks
from ch12_05_hybrid import Retriever

SAVED = Path(__file__).parent / "saved_index"

class SavedRetriever(Retriever):
    def vector(self, query, product=None, k=8):
        """Chroma takes a dictionary filter, not a function."""
        where = {"product": product} if product else None
        hits = self.store.similarity_search(
            query, k=k, filter=where)
        return [d.metadata["id"] for d in hits]

def open_index(folder=SAVED, embeddings=None):
    Path(folder).mkdir(exist_ok=True)
    store = Chroma(
        collection_name="bank-policies",
        persist_directory=str(folder),
        embedding_function=embeddings or get_embeddings())
    records = SQLRecordManager(
        "bank-policies",
        db_url=f"sqlite:///{Path(folder) / 'records.db'}")
    records.create_schema()
    chunks = build_chunks() + build_pdf_chunks()
    changes = index(
        chunks, records, store, cleanup="full",
        source_id_key="source", key_encoder="sha256")
    return SavedRetriever(chunks, store), changes

if __name__ == "__main__":
    retriever, changes = open_index()
    print(changes)
    for doc in retriever.hybrid("late EMI fee", "personal"):
        print(doc.metadata["id"], doc.metadata["section"])
