import json
import logging
import time

from langchain_chroma import Chroma
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document
from app.config import settings

logger = logging.getLogger(__name__)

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


def search_vendor_knowledge(
    query: str,
    vendor_name: str,
    k: int = 4,
) -> str:
    """Search knowledge base filtered to a specific vendor."""
    vectorstore = get_vectorstore()
    try:
        docs = vectorstore.similarity_search(
            query,
            k=k,
            filter={"vendor_name": vendor_name.lower()},
        )
    except Exception:
        return NO_RESULTS_MSG
    if not docs:
        return NO_RESULTS_MSG
    return "\n---\n".join(d.page_content for d in docs)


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
    from app.services.web_scraper import sanitize_text
    text = sanitize_text(text, max_length=50000)
    if not text:
        return 0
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


def has_fresh_vendor_data(vendor_name: str) -> bool:
    """Check if the knowledge base has recent data for this vendor."""
    vs = get_vectorstore()
    try:
        existing = vs.get(
            where={"vendor_name": vendor_name.lower()},
            limit=1,
        )
        if not existing or not existing["ids"]:
            return False
        metadata = existing.get("metadatas", [{}])
        if metadata:
            ingested_at = metadata[0].get("ingested_at", 0)
            hours_old = (time.time() - ingested_at) / 3600
            fresh = hours_old < settings.rag_freshness_hours
            logger.debug("Vendor '%s' data is %.1f hours old (fresh=%s)", vendor_name, hours_old, fresh)
            return fresh
        return False
    except Exception as e:
        logger.debug("Freshness check failed for '%s': %s", vendor_name, e)
        return False


def ingest_vendor_data(
    text: str,
    vendor_name: str,
    category: str = "",
    source_url: str = "",
    confidence: float = 0.0,
    scraped_data=None,
) -> int:
    """Ingest vendor text + structured profile into ChromaDB.

    Stores two types of documents:
    - Text chunks (chunk_type="text") for semantic search
    - A single profile doc (chunk_type="profile") with the full ScrapedVendorData
      JSON as page_content, enabling lossless retrieval of all structured fields.
    """
    from app.services.web_scraper import sanitize_text

    text = sanitize_text(text, max_length=50000)
    if not text:
        return 0

    vs = get_vectorstore()

    # Delete existing chunks for this vendor (dedup)
    try:
        existing = vs.get(where={"vendor_name": vendor_name.lower()})
        if existing and existing["ids"]:
            vs.delete(ids=existing["ids"])
            logger.info("Deleted %d old chunks for '%s'", len(existing["ids"]), vendor_name)
    except Exception as e:
        logger.debug("No existing chunks to delete for '%s': %s", vendor_name, e)

    now = time.time()
    source_key = f"web_scrape_{vendor_name.lower().replace(' ', '_')}"
    base_metadata = {
        "source": source_key,
        "vendor_name": vendor_name.lower(),
        "category": category.lower(),
        "source_url": source_url,
        "confidence": confidence,
        "ingested_at": now,
    }

    documents: list[Document] = []

    # 1. Structured profile document — full ScrapedVendorData as JSON
    if scraped_data is not None:
        profile_json = json.dumps(
            scraped_data.model_dump() if hasattr(scraped_data, "model_dump") else dict(scraped_data)
        )
        documents.append(Document(
            page_content=profile_json,
            metadata={**base_metadata, "chunk_type": "profile"},
        ))

    # 2. Text chunks for semantic search
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=500,
        chunk_overlap=50,
        separators=["\n## ", "\n### ", "\n\n", "\n", " "],
    )
    chunks = splitter.split_text(text)
    for c in chunks:
        documents.append(Document(
            page_content=c,
            metadata={**base_metadata, "chunk_type": "text"},
        ))

    if documents:
        vs.add_documents(documents)
        logger.info("Ingested %d docs for '%s' (1 profile + %d text chunks, confidence=%.2f)",
                     len(documents), vendor_name, len(chunks), confidence)
    return len(documents)


def get_vendor_profile(vendor_name: str):
    """Retrieve the structured ScrapedVendorData profile from ChromaDB.

    Returns the full ScrapedVendorData if a fresh profile document exists,
    otherwise None.
    """
    from app.services.web_scraper import ScrapedVendorData

    vs = get_vectorstore()
    try:
        results = vs.get(
            where={"$and": [
                {"vendor_name": vendor_name.lower()},
                {"chunk_type": "profile"},
            ]},
            limit=1,
        )
        if not results or not results["ids"]:
            return None

        # Check freshness
        metadata = results["metadatas"][0] if results.get("metadatas") else {}
        ingested_at = metadata.get("ingested_at", 0)
        hours_old = (time.time() - ingested_at) / 3600
        if hours_old > settings.rag_freshness_hours:
            logger.debug("Profile for '%s' is %.1f hours old — stale", vendor_name, hours_old)
            return None

        profile_json = results["documents"][0]
        data = json.loads(profile_json)
        return ScrapedVendorData(**data)
    except Exception as e:
        logger.debug("Failed to retrieve profile for '%s': %s", vendor_name, e)
        return None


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


def search_or_scrape(query: str, vendor_name: str | None = None, k: int = 4, category: str = "") -> str:
    result = search_knowledge(query, k=k)

    if not vendor_name:
        return result

    if result != NO_RESULTS_MSG and _results_mention_vendor(result, vendor_name):
        return result

    from app.services.web_scraper import scrape_vendor_info

    content = scrape_vendor_info(vendor_name, category or query)
    if content:
        source = f"web_scrape_{vendor_name.lower().replace(' ', '_')}"
        ingest_text(content, source=source)
        return search_knowledge(query, k=k)

    return result
