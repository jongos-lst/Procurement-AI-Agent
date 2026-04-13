from langchain_chroma import Chroma
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document
from app.config import settings

_vectorstore: Chroma | None = None


def get_embeddings():
    return HuggingFaceEmbeddings(model_name=settings.embedding_model)


def get_vectorstore() -> Chroma:
    global _vectorstore
    if _vectorstore is None:
        _vectorstore = Chroma(
            collection_name="vendor_knowledge",
            embedding_function=get_embeddings(),
            persist_directory=settings.chroma_persist_dir,
        )
    return _vectorstore


NO_RESULTS_MSG = "No relevant information found in knowledge base."


def search_knowledge(query: str, k: int = 4) -> str:
    vectorstore = get_vectorstore()
    try:
        docs = vectorstore.similarity_search(query, k=k)
    except Exception:
        return NO_RESULTS_MSG
    if not docs:
        return NO_RESULTS_MSG
    return "\n---\n".join(d.page_content for d in docs)


def ingest_text(text: str, source: str) -> int:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=500,
        chunk_overlap=50,
        separators=["\n## ", "\n### ", "\n\n", "\n", " "],
    )
    chunks = splitter.split_text(text)
    documents = [
        Document(page_content=c, metadata={"source": source})
        for c in chunks
    ]
    if documents:
        get_vectorstore().add_documents(documents)
    return len(documents)


def _results_mention_vendor(result: str, vendor_name: str) -> bool:
    result_lower = result.lower()
    name_lower = vendor_name.lower()

    if name_lower in result_lower:
        return True

    skip_words = {"the", "and", "or", "pro", "plus", "max", "air", "tab", "galaxy"}
    parts = [p for p in name_lower.split() if len(p) > 2 and p not in skip_words]
    if not parts:
        return False

    brand = parts[0]
    if brand in result_lower:
        return True

    matches = sum(1 for p in parts if p in result_lower)
    return matches >= 1


def search_or_scrape(query: str, vendor_name: str | None = None, k: int = 4) -> str:
    result = search_knowledge(query, k=k)

    if not vendor_name:
        return result

    if result != NO_RESULTS_MSG and _results_mention_vendor(result, vendor_name):
        return result

    from app.services.web_scraper import scrape_vendor_info

    content = scrape_vendor_info(vendor_name, query)
    if content:
        source = f"web_scrape_{vendor_name.lower().replace(' ', '_')}"
        ingest_text(content, source=source)
        return search_knowledge(query, k=k)

    return result
