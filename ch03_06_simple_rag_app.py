# file: ch03_06_simple_rag_app.py
from llm_factory import get_llm
from langchain_core.prompts import ChatPromptTemplate
# langchain-classic bridges legacy chains in v1; LCEL / LangGraph is the forward path.
from langchain_classic.chains.combine_documents import create_stuff_documents_chain
from langchain_classic.chains import create_retrieval_chain
from ch03_05_vectorstores_faiss_chroma import faiss_retriever

llm = get_llm()
prompt = ChatPromptTemplate.from_template("""
Answer the following question based ONLY on the provided context:
<context>
{context}
</context>
Question: {input}
""")

document_chain = create_stuff_documents_chain(llm, prompt)
retrieval_chain = create_retrieval_chain(faiss_retriever, document_chain)

response = retrieval_chain.invoke({
    "input": "What is the minimum CIBIL score for a home loan?"
})
print("Answer:", response["answer"])
print("Sources used:", len(response["context"]))
