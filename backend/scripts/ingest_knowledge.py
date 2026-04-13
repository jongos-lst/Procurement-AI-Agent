"""Script to ingest knowledge base documents into ChromaDB.

The Procurement AI Agent starts with an empty knowledge base.
Run this script to pre-load vendor data if you have it.

Usage:
    python -m scripts.ingest_knowledge

Place .md files in backend/app/data/knowledge/ before running.
"""
from pathlib import Path


def main():
    knowledge_dir = Path(__file__).parent.parent / "app" / "data" / "knowledge"
    if not knowledge_dir.exists():
        print(f"No knowledge directory found at {knowledge_dir}")
        print("The agent will build its knowledge base via web scraping.")
        return

    md_files = list(knowledge_dir.glob("*.md"))
    if not md_files:
        print("No .md files found in knowledge directory.")
        print("The agent will build its knowledge base via web scraping.")
        return

    from app.services.rag import ingest_text

    total = 0
    for md_file in md_files:
        text = md_file.read_text()
        chunks = ingest_text(text, source=md_file.name)
        total += chunks
        print(f"  Ingested {chunks} chunks from {md_file.name}")

    print(f"\nTotal: {total} chunks from {len(md_files)} files")


if __name__ == "__main__":
    main()
