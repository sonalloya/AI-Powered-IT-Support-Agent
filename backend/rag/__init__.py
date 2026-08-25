"""
backend/rag/__init__.py
=======================
Makes `backend/rag` a Python package.

Exposes the full public API for the RAG ingestion and retrieval pipeline:

    Phase 3B — document loading and chunking
    Phase 3C — embeddings, vector store, and ingestion pipeline
    Phase 3D — semantic retrieval, context building, and relevance guard
"""

from .document_loader import Document, load_documents
from .chunker import Chunk, chunk_document, chunk_all_documents
from .embeddings import embed_texts, embed_query
from .vector_store import ITSupportVectorStore, SearchResult
from .ingest import run_ingestion
from .retriever import (
    RAGRetriever,
    RetrievalResult,
    build_rag_context,
    get_retriever,
    OUT_OF_SCOPE_RESPONSE,
)

__all__ = [
    # Phase 3B
    "Document",
    "load_documents",
    "Chunk",
    "chunk_document",
    "chunk_all_documents",
    # Phase 3C
    "embed_texts",
    "embed_query",
    "ITSupportVectorStore",
    "SearchResult",
    "run_ingestion",
    # Phase 3D
    "RAGRetriever",
    "RetrievalResult",
    "build_rag_context",
    "get_retriever",
    "OUT_OF_SCOPE_RESPONSE",
]
