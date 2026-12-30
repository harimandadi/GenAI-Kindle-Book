# file: ch03_03_text_splitters.py
from langchain_text_splitters import (
    RecursiveCharacterTextSplitter,
    CharacterTextSplitter,
    HTMLHeaderTextSplitter,
    RecursiveJsonSplitter,
)
from ch03_02_document_loaders import policy_docs

# 1. RecursiveCharacterTextSplitter (Production Default)
recursive = RecursiveCharacterTextSplitter(chunk_size=300, chunk_overlap=50)
chunks = recursive.split_documents(policy_docs)

# 2. CharacterTextSplitter (Single fixed separator)
char_splitter = CharacterTextSplitter(separator="\n\n", chunk_size=500, chunk_overlap=50)

# 3. HTMLHeaderTextSplitter (Keeps section headers as metadata)
headers = [("h1", "Header 1"), ("h2", "Header 2"), ("h3", "Header 3")]
html_splitter = HTMLHeaderTextSplitter(headers_to_split_on=headers)
html_docs = html_splitter.split_text("<h1>Loans</h1><h2>Home Loan</h2><p>Min CIBIL: 700</p>")

# 4. RecursiveJsonSplitter (Great for banking API JSON)
json_splitter = RecursiveJsonSplitter(max_chunk_size=300)
json_chunks = json_splitter.split_json(
    json_data={"application_id": "APP-2026-001", "loan": {"id": "LN-101", "amount": 500000}}
)
