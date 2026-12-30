"""Load PDF policies page by page, keeping the page number."""
from pathlib import Path
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader
from ch12_01_etl import clean, label

PDFS = Path(__file__).parent / "bank_pdfs"

def load_pdf(path):
    """Return the chunks and the pages that had no text."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=300, chunk_overlap=40)
    chunks, empty = [], []
    for page_no, page in enumerate(PdfReader(path).pages, 1):
        text = clean(page.extract_text() or "")
        if not text.strip():      # probably a scanned image
            empty.append(page_no)
            continue
        for n, piece in enumerate(splitter.split_text(text), 1):
            doc = Document(piece, metadata={
                "section": f"page {page_no}"})
            chunk = label(doc, path.name, n)
            product = chunk.metadata["product"]
            chunk.metadata["id"] = f"{product}-p{page_no}-{n}"
            chunks.append(chunk)
    return chunks, empty

def build_pdf_chunks(folder=PDFS):
    found = []
    for path in sorted(Path(folder).glob("*.pdf")):
        chunks, empty = load_pdf(path)
        if empty:
            print(f"{path.name}: pages {empty} need OCR")
        found += chunks
    return found

if __name__ == "__main__":
    for c in build_pdf_chunks():
        print(c.metadata["id"], "|", c.page_content[:60])
