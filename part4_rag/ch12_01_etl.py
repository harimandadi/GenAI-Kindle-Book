"""ETL for RAG: load, clean, split and label bank documents."""
import hashlib
import re
from pathlib import Path
from langchain_core.documents import Document
from langchain_text_splitters import (
    MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter)

DOCS = Path(__file__).parent / "bank_docs"
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
CARD = re.compile(r"\b(?:\d[ -]?){13,16}\b")
HEADERS = [("#", "title"), ("##", "section"), ("###", "topic")]

def clean(text):
    """Remove personal data before anything is stored."""
    text = EMAIL.sub("[EMAIL]", text)
    return CARD.sub("[CARD]", text)

def split_file(path):
    by_heading = MarkdownHeaderTextSplitter(HEADERS)
    by_size = RecursiveCharacterTextSplitter(
        chunk_size=300, chunk_overlap=40)
    text = clean(path.read_text(encoding="utf-8"))
    return by_size.split_documents(by_heading.split_text(text))

def label(chunk, source, number):
    """Metadata drives filtering, citations and updates."""
    parts = [chunk.metadata.get(k) for k in ("section", "topic")]
    section = " > ".join(p for p in parts if p) or "Overview"
    product = source.split("_")[0]          # home or car
    text = f"{product} loan, {section}: {chunk.page_content}"
    digest = hashlib.sha256(text.encode()).hexdigest()[:12]
    return Document(page_content=text, metadata={
        "id": f"{product}-{number}", "source": source,
        "product": product, "section": section, "hash": digest})

def build_chunks(folder=DOCS):
    chunks = []
    for path in sorted(Path(folder).glob("*.md")):
        for number, chunk in enumerate(split_file(path), 1):
            chunks.append(label(chunk, path.name, number))
    return chunks

if __name__ == "__main__":
    for c in build_chunks():
        print(c.metadata["id"], "|", c.metadata["section"])
