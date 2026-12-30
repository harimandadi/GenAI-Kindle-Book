# file: ch03_02_document_loaders.py
from pathlib import Path
from langchain_community.document_loaders import (
    TextLoader, PyPDFLoader, CSVLoader, WebBaseLoader
)

POLICY = str(Path(__file__).with_name("loan_policy.txt"))

policy_docs = TextLoader(POLICY, encoding="utf-8").load()
print(f"Loaded {len(policy_docs)} doc(s). Source:", policy_docs[0].metadata["source"])

# Other common enterprise loaders:
# pdf_docs = PyPDFLoader("home_loan_terms.pdf").load()
# csv_docs = CSVLoader("loan_applications.csv").load()
# web_docs = WebBaseLoader("https://example.com/policy").load()
