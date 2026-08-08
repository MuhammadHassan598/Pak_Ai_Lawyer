"""Build the permanent, trusted legal knowledge base from data/admin_sources/."""
from pathlib import Path

from app import EMBEDDING_MODEL, chunk_text, create_embeddings, save_store
from pypdf import PdfReader

SOURCE_DIR = Path(__file__).parent / "data" / "admin_sources"
SOURCE_DIR.mkdir(parents=True, exist_ok=True)
SUPPORTED = {".txt", ".md", ".pdf"}


def extract_text(path):
    if path.suffix.lower() == ".pdf":
        return " ".join(page.extract_text() or "" for page in PdfReader(str(path)).pages)
    return path.read_text(encoding="utf-8", errors="ignore")


def main():
    files = [p for p in SOURCE_DIR.iterdir() if p.is_file() and p.suffix.lower() in SUPPORTED]
    if not files:
        print(f"No source files found. Add trusted files to: {SOURCE_DIR}")
        return
    records = []
    for path in files:
        chunks = chunk_text(extract_text(path))
        if not chunks:
            print(f"Skipped {path.name}: no readable text.")
            continue
        print(f"Embedding {path.name}: {len(chunks)} passages …")
        embeddings = create_embeddings(chunks, show_progress=True)
        records.extend({"id": f"admin-{path.name}-{i}", "document": path.name, "text": chunk,
                        "embedding": embedding, "embedding_model": EMBEDDING_MODEL}
                       for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)))
        print(f"Embedded {path.name}: {len(chunks)} passages")
    save_store(records)
    print(f"Knowledge base updated: {len(records)} passages.")


if __name__ == "__main__":
    main()
