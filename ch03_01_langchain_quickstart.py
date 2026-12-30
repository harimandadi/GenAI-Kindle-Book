# file: ch03_01_langchain_quickstart.py
from dotenv import load_dotenv
from llm_factory import get_llm
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

# Loads OPENAI_API_KEY, LANGSMITH_API_KEY, LANGSMITH_TRACING, LANGSMITH_PROJECT
# automatically from .env without overwriting existing shell env vars!
load_dotenv()

llm = get_llm()
prompt = ChatPromptTemplate.from_messages([
    ("system", "You are an expert AI Engineer. Answer concisely."),
    ("user", "{input}"),
])
chain = prompt | llm | StrOutputParser()
print(chain.invoke({"input": "What is LangSmith?"}))
