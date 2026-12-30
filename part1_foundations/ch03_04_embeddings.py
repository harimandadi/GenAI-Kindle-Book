# file: ch03_04_embeddings.py
from llm_factory import get_embeddings

# LLM_PROVIDER in .env picks the model:
#   ollama -> nomic-embed-text ($0 local)
#   openai -> text-embedding-3-small (cloud)
emb = get_embeddings()

# Open-source alternative (runs locally after first download):
# from langchain_huggingface import HuggingFaceEmbeddings
# emb = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")

vector = emb.embed_query("What is the late EMI fee for LN-101?")
print("Vector dimensions:", len(vector))
