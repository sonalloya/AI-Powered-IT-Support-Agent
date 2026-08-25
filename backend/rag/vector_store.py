"""
backend/rag/vector_store.py
===========================
ChromaDB vector store for the IT support knowledge base.

Responsibilities
----------------
- Open (or create) a persistent ChromaDB collection on disk.
- Accept pre-computed embeddings from the embedding service and upsert
  them together with their chunk text and metadata.
- Execute semantic similarity queries against the collection.
- Report collection statistics.

Design decisions
----------------
- Uses ChromaDB's PersistentClient so the vector index survives process
  restarts and does not need to be rebuilt on every run.
- Uses cosine similarity (hnsw:space = "cosine") which works well for
  sentence/paragraph-level embeddings produced by nomic-embed-text.
- All writes use upsert() so re-running ingestion is safe and idempotent —
  existing chunks with the same ID are updated in-place rather than
  duplicated.
- Metadata sanitisation converts any None values to empty strings so
  ChromaDB's strict typing requirement is always satisfied.
- This module is completely independent of the embedding service and the
  document loader — it only knows about IDs, vectors, texts, and metadata.

ChromaDB metadata type constraints
------------------------------------
ChromaDB only accepts metadata values of type: str, int, float, bool.
None is not allowed.  All metadata is sanitised before insertion.

Public API
----------
    from backend.rag.vector_store import ITSupportVectorStore

    store = ITSupportVectorStore()
    store.upsert_chunks(chunks, embeddings)
    results = store.query(query_embedding, n_results=3)
    print(store.count())
"""

import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

import chromadb
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

# ── Path resolution ──────────────────────────────────────────────────────────
_THIS_FILE    = Path(__file__).resolve()
_PROJECT_ROOT = _THIS_FILE.parent.parent.parent
_DEFAULT_CHROMA_PATH = _PROJECT_ROOT / "data" / "chroma"

# ── Configuration ─────────────────────────────────────────────────────────────
CHROMA_PERSIST_PATH: str = os.getenv(
    "CHROMA_PERSIST_DIR",
    str(_DEFAULT_CHROMA_PATH),
)
COLLECTION_NAME: str = os.getenv(
    "CHROMA_COLLECTION",
    "it_support_knowledge",
)


# ── Result model ──────────────────────────────────────────────────────────────

@dataclass
class SearchResult:
    """
    A single result returned by a semantic similarity query.

    Attributes
    ----------
    chunk_id   : The chunk's deterministic ID (e.g. "vpn_troubleshooting_003").
    document   : The full chunk text that was stored.
    metadata   : The chunk metadata dict (source, category, section, …).
    distance   : Cosine distance from the query vector (lower = more similar).
                 Range: 0.0 (identical) to 2.0 (maximally dissimilar).
    """
    chunk_id:  str
    document:  str
    metadata:  dict
    distance:  float

    @property
    def similarity(self) -> float:
        """Cosine similarity derived from distance: 1 - (distance / 2)."""
        return round(1.0 - (self.distance / 2.0), 4)

    def preview(self, chars: int = 200) -> str:
        """Return a truncated preview of the document text."""
        text = self.document.strip()
        return text[:chars] + ("…" if len(text) > chars else "")


# ── Metadata helpers ──────────────────────────────────────────────────────────

def _sanitize_metadata(raw: dict) -> dict[str, Any]:
    """
    Ensure all metadata values are ChromaDB-compatible (str, int, float, bool).
    None values are replaced with empty strings.
    Nested objects are converted to their string representations.
    """
    safe: dict[str, Any] = {}
    for key, value in raw.items():
        if value is None:
            safe[key] = ""
        elif isinstance(value, (str, int, float, bool)):
            safe[key] = value
        else:
            # Fallback: stringify anything unexpected
            safe[key] = str(value)
    return safe


# ── Vector Store ──────────────────────────────────────────────────────────────

class ITSupportVectorStore:
    """
    Persistent ChromaDB collection for IT support knowledge-base chunks.

    Usage
    -----
        store = ITSupportVectorStore()
        store.upsert_chunks(chunks, embeddings)
        results = store.query(query_vector, n_results=5)
    """

    def __init__(
        self,
        persist_path: Optional[str] = None,
        collection_name: Optional[str] = None,
    ) -> None:
        """
        Open or create the ChromaDB collection.

        Parameters
        ----------
        persist_path    : Absolute or relative path for ChromaDB's on-disk
                          storage.  Defaults to CHROMA_PERSIST_PATH from env.
        collection_name : Name of the ChromaDB collection.
                          Defaults to COLLECTION_NAME from env.
        """
        self.persist_path    = persist_path    or CHROMA_PERSIST_PATH
        self.collection_name = collection_name or COLLECTION_NAME

        # Ensure the persistence directory exists
        Path(self.persist_path).mkdir(parents=True, exist_ok=True)

        logger.info("Initialising ChromaDB at: %s", self.persist_path)

        try:
            self._client = chromadb.PersistentClient(path=str(self.persist_path))
        except Exception as exc:
            raise RuntimeError(
                f"❌ Failed to initialise ChromaDB at '{self.persist_path}': {exc}"
            ) from exc

        # get_or_create_collection is idempotent — safe to call every startup
        self._collection = self._client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},  # cosine similarity for text embeddings
        )

        logger.info(
            "ChromaDB collection '%s' ready — %d chunk(s) already stored.",
            self.collection_name,
            self._collection.count(),
        )

    # ── Write operations ──────────────────────────────────────────────────────

    def upsert_chunks(
        self,
        chunks: list,          # list[Chunk] — avoid circular import with type string
        embeddings: list[list[float]],
    ) -> int:
        """
        Insert or update a list of chunks and their pre-computed embeddings.

        Uses ChromaDB's upsert() so this operation is idempotent: running
        ingestion multiple times will not create duplicate records.

        Parameters
        ----------
        chunks     : list of Chunk objects (from chunker.py).
        embeddings : Parallel list of embedding vectors.  Must be the same
                     length as `chunks`.

        Returns
        -------
        int
            Number of chunks upserted.

        Raises
        ------
        ValueError   If chunks and embeddings have different lengths.
        RuntimeError If ChromaDB raises an unexpected error during upsert.
        """
        if len(chunks) != len(embeddings):
            raise ValueError(
                f"chunks ({len(chunks)}) and embeddings ({len(embeddings)}) "
                "must have the same length."
            )
        if not chunks:
            logger.warning("upsert_chunks called with empty list — nothing to store.")
            return 0

        ids        = [c.metadata["chunk_id"] for c in chunks]
        documents  = [c.content for c in chunks]
        metadatas  = [_sanitize_metadata(c.metadata) for c in chunks]

        logger.info("Upserting %d chunk(s) into collection '%s' …",
                    len(chunks), self.collection_name)

        try:
            self._collection.upsert(
                ids=ids,
                embeddings=embeddings,
                documents=documents,
                metadatas=metadatas,
            )
        except Exception as exc:
            raise RuntimeError(
                f"❌ ChromaDB upsert failed: {exc}"
            ) from exc

        stored = self._collection.count()
        logger.info("Upsert complete. Total documents in collection: %d", stored)
        return len(chunks)

    # ── Read operations ───────────────────────────────────────────────────────

    def query(
        self,
        query_embedding: list[float],
        n_results: int = 5,
        where: Optional[dict] = None,
    ) -> list[SearchResult]:
        """
        Find the n_results most semantically similar chunks to the query vector.

        Parameters
        ----------
        query_embedding : A single embedding vector produced by embed_query().
        n_results       : Maximum number of results to return.
        where           : Optional ChromaDB metadata filter
                          e.g. {"category": "VPN"} to restrict to VPN chunks.

        Returns
        -------
        list[SearchResult]
            Ranked by cosine similarity (most similar first).
            May return fewer than n_results if the collection is small.
        """
        # Guard: n_results must not exceed the collection size
        total = self._collection.count()
        if total == 0:
            logger.warning("Vector store is empty — run ingestion first.")
            return []

        actual_n = min(n_results, total)

        query_kwargs: dict = dict(
            query_embeddings=[query_embedding],
            n_results=actual_n,
            include=["documents", "metadatas", "distances"],
        )
        if where:
            query_kwargs["where"] = where

        try:
            raw = self._collection.query(**query_kwargs)
        except Exception as exc:
            raise RuntimeError(f"❌ ChromaDB query failed: {exc}") from exc

        results: list[SearchResult] = []
        ids        = raw.get("ids",        [[]])[0]
        documents  = raw.get("documents",  [[]])[0]
        metadatas  = raw.get("metadatas",  [[]])[0]
        distances  = raw.get("distances",  [[]])[0]

        for chunk_id, doc, meta, dist in zip(ids, documents, metadatas, distances):
            results.append(SearchResult(
                chunk_id=chunk_id,
                document=doc,
                metadata=meta,
                distance=round(float(dist), 6),
            ))

        return results

    # ── Utility ───────────────────────────────────────────────────────────────

    def count(self) -> int:
        """Return the total number of chunks stored in the collection."""
        return self._collection.count()

    def delete_collection(self) -> None:
        """
        Permanently delete the collection and all its data.
        Use this to force a clean re-ingestion during development.
        """
        self._client.delete_collection(self.collection_name)
        logger.warning("Collection '%s' deleted.", self.collection_name)

    def __repr__(self) -> str:
        return (
            f"ITSupportVectorStore("
            f"collection='{self.collection_name}', "
            f"path='{self.persist_path}', "
            f"count={self.count()})"
        )
