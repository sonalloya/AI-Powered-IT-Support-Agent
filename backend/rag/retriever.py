"""
backend/rag/retriever.py
========================
Semantic retrieval service for the IT support knowledge base with relevance guard
and category-aware ranking (Phase 4B).

Responsibilities
----------------
- Embed incoming user queries via Ollama (nomic-embed-text) with timing instrumentation.
- Query the persistent ChromaDB collection (`it_support_knowledge`).
- Apply category-aware ranking when a high-confidence category is identified.
- Apply a configurable relevance threshold (`RAG_MIN_SIMILARITY`, default: 0.80).
- Distinguish between in-scope IT support questions and out-of-scope / general queries.
- Return structured `RetrievalResult` objects with metadata and similarity scores.
- Provide standardized out-of-scope guidance when queries fall below the threshold.
- Build concise context strings to inject into the LLM prompt when queries are in-scope.
"""

import logging
import os
import time
from dataclasses import dataclass
from typing import Optional

from dotenv import load_dotenv

from backend.rag.embeddings import embed_query
from backend.rag.vector_store import ITSupportVectorStore, SearchResult

load_dotenv()

logger = logging.getLogger(__name__)

# ── Configuration ─────────────────────────────────────────────────────────────
DEFAULT_TOP_K: int = int(os.getenv("RAG_TOP_K", "3"))
MAX_CHARS_PER_CHUNK: int = int(os.getenv("RAG_MAX_CHARS_PER_CHUNK", "1000"))
DEFAULT_MIN_SIMILARITY: float = float(os.getenv("RAG_MIN_SIMILARITY", "0.80"))

# ── Standard Out-of-Scope Response ────────────────────────────────────────────
OUT_OF_SCOPE_RESPONSE: str = (
    "I am your AI IT Support Agent, designed to assist with internal IT and technical issues.\n\n"
    "I currently support the following IT topics:\n"
    "• **VPN Connectivity** (authentication errors, connection drops, client setup)\n"
    "• **Password Reset & Account Lockouts** (SSPR portal, complexity, credentials)\n"
    "• **Network Troubleshooting** (Wi-Fi, Ethernet, DNS, gateway errors)\n"
    "• **Outlook & Email** (crashes, sync errors, Safe Mode, profile repair)\n"
    "• **Software Installation** (approved catalogue, admin rights, portal installs)\n"
    "• **Access & Permissions** (shared folders, network drives, 403 Forbidden)\n"
    "• **Common IT Errors** (Authentication Failed, Access Denied, Timeouts)\n\n"
    "Your question appears to be outside these technical support topics. "
    "Please let me know if you need assistance with an IT support issue!"
)


# ── Data Model ────────────────────────────────────────────────────────────────

@dataclass
class RetrievalResult:
    """
    Structured search result containing chunk content and all associated metadata.
    """
    chunk_id: str
    content: str
    source: str
    category: str
    title: str
    section: str
    step: str
    similarity: float
    distance: float

    def preview(self, chars: int = 200) -> str:
        """Return a truncated preview of the content."""
        text = self.content.strip()
        return text[:chars] + ("…" if len(text) > chars else "")

    def to_dict(self) -> dict:
        """Serialize metadata for API response."""
        return {
            "chunk_id": self.chunk_id,
            "source": self.source,
            "category": self.category,
            "title": self.title,
            "section": self.section,
            "step": self.step,
            "similarity": self.similarity,
        }


# ── Retriever Class ───────────────────────────────────────────────────────────

class RAGRetriever:
    """
    Retrieves knowledge-base chunks and evaluates query relevance against threshold
    with category-aware ranking capabilities.
    """

    def __init__(
        self,
        vector_store: Optional[ITSupportVectorStore] = None,
        top_k: int = DEFAULT_TOP_K,
        min_similarity: float = DEFAULT_MIN_SIMILARITY,
    ) -> None:
        self.top_k = top_k
        self.min_similarity = min_similarity
        self._store = vector_store or ITSupportVectorStore()

    def retrieve(
        self,
        query: str,
        top_k: Optional[int] = None,
        category: Optional[str] = None,
    ) -> list[RetrievalResult]:
        """
        Embed query and find top-K semantically similar chunks with optional category ranking.

        Parameters
        ----------
        query : str
            The user's troubleshooting question.
        top_k : Optional[int]
            Number of chunks to return.
        category : Optional[str]
            Predicted category from issue classifier to prioritize relevant chunks.

        Returns
        -------
        list[RetrievalResult]
            Ranked list of relevant chunks (most relevant first).
        """
        k = top_k if top_k is not None else self.top_k

        if not query or not query.strip():
            logger.warning("Empty query passed to retriever.")
            return []

        # Fetch extra candidate chunks when category ranking is enabled
        fetch_k = max(k * 2, 6) if category and category != "Unknown" else k

        # ── 1. Measure embedding generation time ──────────────────────
        t_embed_start = time.perf_counter()
        try:
            query_embedding = embed_query(query.strip())
            embed_duration = time.perf_counter() - t_embed_start
            logger.info("Query embedding generated in %.3fs (dim=%d)", embed_duration, len(query_embedding))
        except Exception as exc:
            embed_duration = time.perf_counter() - t_embed_start
            logger.error("Failed to generate query embedding after %.3fs: %s", embed_duration, exc)
            return []

        # ── 2. Measure ChromaDB vector query time ─────────────────────
        t_query_start = time.perf_counter()
        try:
            search_results: list[SearchResult] = self._store.query(
                query_embedding=query_embedding,
                n_results=fetch_k,
            )
            query_duration = time.perf_counter() - t_query_start
            logger.info("ChromaDB search completed in %.3fs | retrieved=%d chunks", query_duration, len(search_results))
        except Exception as exc:
            query_duration = time.perf_counter() - t_query_start
            logger.error("ChromaDB query failed after %.3fs: %s", query_duration, exc)
            return []

        if not search_results:
            logger.info("No matching chunks found in vector store.")
            return []

        # ── 3. Map to structured RetrievalResult ──────────────────────
        raw_results: list[RetrievalResult] = []
        for r in search_results:
            meta = r.metadata or {}
            raw_results.append(
                RetrievalResult(
                    chunk_id=r.chunk_id,
                    content=r.document,
                    source=meta.get("source", ""),
                    category=meta.get("category", ""),
                    title=meta.get("title", ""),
                    section=meta.get("section", ""),
                    step=meta.get("step", ""),
                    similarity=r.similarity,
                    distance=r.distance,
                )
            )

        # ── 4. Apply Category-Aware Ranking if category provided ──────
        if category and category != "Unknown":
            cat_lower = category.lower()
            matching_cat_chunks = [r for r in raw_results if r.category.lower() == cat_lower]
            other_chunks = [r for r in raw_results if r.category.lower() != cat_lower]

            if matching_cat_chunks:
                # Prioritize category matches while preserving similarity order
                results = (matching_cat_chunks + other_chunks)[:k]
                logger.info(
                    "[RAG CATEGORY-AWARE] Prioritized %d matching chunk(s) for category='%s'",
                    len(matching_cat_chunks),
                    category,
                )
            else:
                results = raw_results[:k]
        else:
            results = raw_results[:k]

        total_retrieval_time = embed_duration + query_duration
        logger.info(
            "RAG retrieval complete in %.3fs | sources=%s | top_similarity=%.4f",
            total_retrieval_time,
            [res.source for res in results],
            results[0].similarity if results else 0.0,
        )

        return results

    def retrieve_with_relevance_guard(
        self,
        query: str,
        top_k: Optional[int] = None,
        min_similarity: Optional[float] = None,
        category: Optional[str] = None,
    ) -> tuple[list[RetrievalResult], bool, float]:
        """
        Retrieve chunks with category prioritization and evaluate relevance against threshold.

        Parameters
        ----------
        query : str
            User troubleshooting query.
        top_k : Optional[int]
            Number of chunks to fetch.
        min_similarity : Optional[float]
            Relevance threshold (defaults to self.min_similarity).
        category : Optional[str]
            Predicted category for category-aware retrieval.

        Returns
        -------
        tuple[list[RetrievalResult], bool, float]
            (chunks, is_relevant, top_similarity_score)
        """
        threshold = min_similarity if min_similarity is not None else self.min_similarity
        chunks = self.retrieve(query, top_k=top_k, category=category)

        if not chunks:
            logger.info("[RELEVANCE GUARD] REJECTED | No chunks retrieved | threshold=%.3f", threshold)
            return [], False, 0.0

        top_sim = chunks[0].similarity
        is_relevant = top_sim >= threshold

        if is_relevant:
            logger.info(
                "[RELEVANCE GUARD] ACCEPTED | top_similarity=%.4f >= threshold=%.4f | top_source=%s",
                top_sim,
                threshold,
                chunks[0].source,
            )
        else:
            logger.warning(
                "[RELEVANCE GUARD] REJECTED (Out of Scope) | top_similarity=%.4f < threshold=%.4f | top_source=%s",
                top_sim,
                threshold,
                chunks[0].source,
            )

        return chunks, is_relevant, top_sim


# ── Global / Singleton Helper ─────────────────────────────────────────────────

_global_retriever: Optional[RAGRetriever] = None


def get_retriever() -> RAGRetriever:
    """Get or create the global retriever instance."""
    global _global_retriever
    if _global_retriever is None:
        _global_retriever = RAGRetriever()
    return _global_retriever


# ── Context Builder ───────────────────────────────────────────────────────────

def build_rag_context(
    retrieved_chunks: list[RetrievalResult],
    max_chars_per_chunk: int = MAX_CHARS_PER_CHUNK,
) -> str:
    """
    Format retrieved knowledge-base chunks into a concise context block.
    """
    if not retrieved_chunks:
        return ""

    context_blocks: list[str] = []

    for i, chunk in enumerate(retrieved_chunks, start=1):
        header_parts = [chunk.source]
        if chunk.section:
            header_parts.append(chunk.section)
        if chunk.step:
            header_parts.append(chunk.step)

        breadcrumb = " > ".join(header_parts)
        content_text = chunk.content.strip()

        if len(content_text) > max_chars_per_chunk:
            content_text = content_text[:max_chars_per_chunk] + "..."

        block = f"[EXCERPT {i}: {breadcrumb}]\n{content_text}"
        context_blocks.append(block)

    return "\n\n".join(context_blocks)
