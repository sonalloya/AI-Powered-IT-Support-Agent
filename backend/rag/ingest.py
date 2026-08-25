"""
backend/rag/ingest.py
=====================
Full knowledge-base ingestion pipeline orchestrator.

Pipeline
--------

    knowledge_base/*.md
            │
            ▼
    document_loader.py  →  list[Document]   (Phase 3B)
            │
            ▼
    chunker.py          →  list[Chunk]       (Phase 3B)
            │
            ▼
    embeddings.py       →  list[list[float]] (Phase 3C)
            │
            ▼
    vector_store.py     →  ChromaDB upsert   (Phase 3C)

Design decisions
----------------
- README.md is excluded from ingestion — it is documentation, not
  knowledge-base content that should be retrieved by the RAG system.
- Ingestion is idempotent: running it multiple times on the same documents
  will upsert existing chunks with their latest content rather than
  creating duplicates.  Chunk IDs are deterministic (from Phase 3B) so
  ChromaDB can reliably identify existing records.
- Progress is logged at INFO level so the operator can see exactly what
  is happening during a potentially slow embedding step.
- All error handling surfaces clear messages rather than raw tracebacks.

Public API
----------
    from backend.rag.ingest import run_ingestion

    stats = run_ingestion()
    print(stats["chunks_indexed"])
"""

import logging
import sys
from pathlib import Path
from typing import Optional

# ── Ensure project root is on sys.path when run as a script ──────────────────
_THIS_FILE    = Path(__file__).resolve()
_PROJECT_ROOT = _THIS_FILE.parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from backend.rag.document_loader import load_documents, Document
from backend.rag.chunker import chunk_all_documents, Chunk
from backend.rag.embeddings import embed_texts
from backend.rag.vector_store import ITSupportVectorStore

logger = logging.getLogger(__name__)

# ── Files to exclude from ingestion ──────────────────────────────────────────
# README.md is a documentation placeholder, not an IT support article.
EXCLUDED_SOURCES: frozenset[str] = frozenset({"README.md"})


# ── Pipeline ──────────────────────────────────────────────────────────────────

def run_ingestion(
    kb_path:         Optional[Path] = None,
    persist_path:    Optional[str]  = None,
    collection_name: Optional[str]  = None,
) -> dict:
    """
    Execute the full knowledge-base ingestion pipeline end-to-end.

    Steps
    -----
    1. Load all Markdown files from knowledge_base/ (excluding README.md).
    2. Chunk each document using the heading-aware chunker.
    3. Generate embeddings for all chunks in batches via Ollama.
    4. Upsert the chunks + embeddings + metadata into ChromaDB.

    Parameters
    ----------
    kb_path         : Override the knowledge-base directory path.
    persist_path    : Override the ChromaDB persistence directory.
    collection_name : Override the ChromaDB collection name.

    Returns
    -------
    dict with keys:
        documents_loaded   int  — number of Markdown files processed
        chunks_total       int  — total chunks produced by the chunker
        chunks_indexed     int  — chunks successfully upserted to ChromaDB
        collection_name    str  — ChromaDB collection name used
        persist_path       str  — ChromaDB directory path used
        excluded_sources   list — filenames that were skipped

    Raises
    ------
    ConnectionError  If Ollama is unreachable.
    ValueError       If the embedding model is not installed.
    RuntimeError     If ChromaDB fails to initialise or write.
    """
    logger.info("=" * 60)
    logger.info("Starting knowledge-base ingestion pipeline")
    logger.info("=" * 60)

    # ── Step 1: Load documents ────────────────────────────────────────────────
    logger.info("Step 1/4 — Loading documents from knowledge_base/ …")

    all_docs: list[Document] = load_documents(kb_path)

    excluded: list[str] = []
    docs: list[Document] = []
    for doc in all_docs:
        if doc.source in EXCLUDED_SOURCES:
            excluded.append(doc.source)
            logger.info("  Excluded: %s (not an IT support article)", doc.source)
        else:
            docs.append(doc)
            logger.info("  Included: %-42s  [%s]", doc.source, doc.category)

    logger.info(
        "  → %d document(s) to index, %d excluded.", len(docs), len(excluded)
    )

    if not docs:
        logger.warning("No documents to index. Aborting ingestion.")
        return {
            "documents_loaded": 0,
            "chunks_total": 0,
            "chunks_indexed": 0,
            "collection_name": collection_name or "it_support_knowledge",
            "persist_path": persist_path or "data/chroma",
            "excluded_sources": excluded,
        }

    # ── Step 2: Chunk documents ───────────────────────────────────────────────
    logger.info("Step 2/4 — Chunking documents …")
    chunks: list[Chunk] = chunk_all_documents(docs)
    logger.info("  → %d chunk(s) produced.", len(chunks))

    if not chunks:
        logger.error("Chunker produced zero chunks — aborting.")
        raise RuntimeError("Chunking produced no output. Check the document structure.")

    # ── Step 3: Generate embeddings ───────────────────────────────────────────
    logger.info("Step 3/4 — Generating embeddings (this may take a minute) …")

    chunk_texts: list[str] = [c.content for c in chunks]

    try:
        embeddings: list[list[float]] = embed_texts(chunk_texts)
    except (ConnectionError, TimeoutError, ValueError, RuntimeError) as exc:
        logger.error("Embedding generation failed: %s", exc)
        raise

    logger.info("  → %d embedding vector(s) generated (dim=%d).",
                len(embeddings),
                len(embeddings[0]) if embeddings else 0)

    # ── Step 4: Upsert into ChromaDB ─────────────────────────────────────────
    logger.info("Step 4/4 — Upserting into ChromaDB …")

    try:
        store = ITSupportVectorStore(
            persist_path=persist_path,
            collection_name=collection_name,
        )
        upserted = store.upsert_chunks(chunks, embeddings)
    except RuntimeError as exc:
        logger.error("ChromaDB operation failed: %s", exc)
        raise

    stats = {
        "documents_loaded": len(docs),
        "chunks_total":     len(chunks),
        "chunks_indexed":   upserted,
        "collection_name":  store.collection_name,
        "persist_path":     store.persist_path,
        "excluded_sources": excluded,
        "total_in_store":   store.count(),
        "embedding_dim":    len(embeddings[0]) if embeddings else 0,
    }

    logger.info("=" * 60)
    logger.info("Ingestion complete.")
    logger.info("  Documents indexed : %d", stats["documents_loaded"])
    logger.info("  Chunks upserted   : %d", stats["chunks_indexed"])
    logger.info("  Total in store    : %d", stats["total_in_store"])
    logger.info("  Collection name   : %s", stats["collection_name"])
    logger.info("  ChromaDB path     : %s", stats["persist_path"])
    logger.info("=" * 60)

    return stats
