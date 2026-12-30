# file: ch03_05_vectorstores_faiss_chroma.py
from langchain_community.vectorstores import FAISS
from langchain_chroma import Chroma
from ch03_03_text_splitters import chunks
from ch03_04_embeddings import emb
from llm_factory import PROVIDER
from ch03_02_document_loaders import POLICY

# --- A. FAISS Vector Store ---
faiss_db = FAISS.from_documents(chunks, emb)
hits = faiss_db.similarity_search("minimum CIBIL score", k=3)
print("FAISS top hit:", hits[0].page_content[:120])
faiss_retriever = faiss_db.as_retriever(search_kwargs={"k": 3})

# --- B. Chroma DB Vector Store (Persistent + Metadata Filter) ---
chroma_db = Chroma.from_documents(
    documents=chunks, embedding=emb,
    persist_directory="./chroma_loan_db", # One collection per provider: vector sizes differ
    collection_name=f"loan_policy_{PROVIDER}",
    ids=[f"policy-{i}" for i in range(len(chunks))],  # no duplicates
)
# Filter strictly by source metadata — ideal for multi-tenant banking RAG
filtered_hits = chroma_db.similarity_search(
    "late EMI fee", k=2,
    filter={"source": POLICY}
)
chroma_retriever = chroma_db.as_retriever(search_kwargs={"k": 3})
