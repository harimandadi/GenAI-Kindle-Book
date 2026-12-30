"""Index once, then update only what changed."""
from langchain_core.indexing import InMemoryRecordManager, index
from langchain_core.vectorstores import InMemoryVectorStore
from llm_factory import get_embeddings
from ch12_01_etl import DOCS, build_chunks

def new_index(embeddings=None):
    store = InMemoryVectorStore(embeddings or get_embeddings())
    records = InMemoryRecordManager(namespace="bank-policies")
    records.create_schema()
    return store, records

def refresh(store, records, folder=DOCS):
    """Add new chunks, skip unchanged ones, delete removed ones."""
    return index(
        build_chunks(folder), records, store,
        cleanup="full", source_id_key="source",
        key_encoder="sha256")

if __name__ == "__main__":
    store, records = new_index()
    print("first run: ", refresh(store, records))
    print("second run:", refresh(store, records))
