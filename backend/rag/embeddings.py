"""
backend/rag/embeddings.py
=========================
Synchronous Ollama embedding service for the RAG ingestion pipeline.

Why synchronous?
----------------
The ingestion pipeline is a batch script, not a real-time web endpoint.
Synchronous httpx.Client avoids the complexity of running asyncio.run()
inside a standalone script while still reusing the httpx library that is
already pinned in requirements.txt.

When Phase 3D connects RAG retrieval to the FastAPI /api/chat endpoint,
this module can be called inside `asyncio.run_in_executor()` or an
`async` wrapper — no internal changes needed.

Why nomic-embed-text?
---------------------
nomic-embed-text is a high-quality, open-source embedding model designed
specifically for retrieval tasks.  It runs locally via Ollama and produces
768-dimensional vectors.  We keep it separate from granite3.2:2b (the chat
model) because:
  - Embedding models are optimised for semantic similarity, not generation.
  - Using a dedicated embedding model produces better retrieval results.
  - Mixing the two tasks in one model call would be architecturally wrong.

API compatibility
-----------------
Two Ollama embedding APIs exist:
  NEW  POST /api/embed        (Ollama >= 0.5.0)  accepts a list of inputs
  OLD  POST /api/embeddings   (Ollama <  0.5.0)  accepts a single prompt

This module tries the new API first and falls back to the old one
automatically so it works across Ollama versions.

Public API
----------
    from backend.rag.embeddings import embed_texts, embed_query

    vectors = embed_texts(["text one", "text two"])   # list[list[float]]
    vector  = embed_query("VPN authentication error")  # list[float]
"""

import logging
import os
from typing import Optional

import httpx
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

# ── Configuration (from .env with sensible defaults) ──────────────────────────
OLLAMA_BASE_URL:    str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
OLLAMA_EMBED_MODEL: str = os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")
EMBED_TIMEOUT:      int = int(os.getenv("OLLAMA_EMBED_TIMEOUT", "120"))
EMBED_BATCH_SIZE:   int = int(os.getenv("OLLAMA_EMBED_BATCH_SIZE", "50"))

# ── API endpoints ─────────────────────────────────────────────────────────────
_ENDPOINT_NEW = f"{OLLAMA_BASE_URL}/api/embed"        # batch, Ollama >= 0.5.0
_ENDPOINT_OLD = f"{OLLAMA_BASE_URL}/api/embeddings"   # single prompt, older Ollama


# ── Internal helpers ──────────────────────────────────────────────────────────

def _embed_batch_new(client: httpx.Client, texts: list[str]) -> Optional[list[list[float]]]:
    """
    Try the new batch embedding API (POST /api/embed).
    Returns the embedding matrix on success, None if the endpoint is absent.
    Raises on all other errors.
    """
    payload = {"model": OLLAMA_EMBED_MODEL, "input": texts}
    try:
        response = client.post(_ENDPOINT_NEW, json=payload, timeout=EMBED_TIMEOUT)
    except httpx.ConnectError:
        raise ConnectionError(
            f"🔌 Cannot connect to Ollama at {OLLAMA_BASE_URL}. "
            "Please ensure Ollama is running (`ollama serve`)."
        )
    except httpx.TimeoutException:
        raise TimeoutError(
            f"⏱️ Ollama embedding request timed out after {EMBED_TIMEOUT}s. "
            "The model may still be loading — try again shortly."
        )

    if response.status_code == 404:
        # Endpoint not present on this Ollama version — signal the caller
        return None

    if response.status_code != 200:
        _raise_for_model_error(response)

    data = response.json()
    embeddings: list[list[float]] = data.get("embeddings", [])
    if not embeddings:
        raise ValueError(
            f"Ollama returned an empty 'embeddings' array for model {OLLAMA_EMBED_MODEL}."
        )
    return embeddings


def _embed_single_legacy(client: httpx.Client, text: str) -> list[float]:
    """
    Legacy single-text embedding API (POST /api/embeddings).
    Used as a fallback when the new /api/embed endpoint is unavailable.
    """
    payload = {"model": OLLAMA_EMBED_MODEL, "prompt": text}
    try:
        response = client.post(_ENDPOINT_OLD, json=payload, timeout=EMBED_TIMEOUT)
    except httpx.ConnectError:
        raise ConnectionError(
            f"🔌 Cannot connect to Ollama at {OLLAMA_BASE_URL}. "
            "Please ensure Ollama is running (`ollama serve`)."
        )
    except httpx.TimeoutException:
        raise TimeoutError(
            f"⏱️ Ollama embedding request timed out after {EMBED_TIMEOUT}s."
        )

    if response.status_code != 200:
        _raise_for_model_error(response)

    data = response.json()
    embedding: list[float] = data.get("embedding", [])
    if not embedding:
        raise ValueError(
            f"Ollama returned an empty 'embedding' for model {OLLAMA_EMBED_MODEL}."
        )
    return embedding


def _raise_for_model_error(response: httpx.Response) -> None:
    """Translate HTTP error codes into helpful messages."""
    if response.status_code == 404:
        raise ValueError(
            f"⚠️ Embedding model '{OLLAMA_EMBED_MODEL}' not found. "
            f"Pull it first: `ollama pull {OLLAMA_EMBED_MODEL}`"
        )
    raise RuntimeError(
        f"⚠️ Ollama embedding API returned HTTP {response.status_code}: "
        f"{response.text[:300]}"
    )


# ── Public API ────────────────────────────────────────────────────────────────

def embed_texts(texts: list[str]) -> list[list[float]]:
    """
    Generate embeddings for a list of text strings.

    Sends texts to the local Ollama embedding model in configurable batches
    (default EMBED_BATCH_SIZE=50) to avoid overloading the server.

    Parameters
    ----------
    texts : list[str]
        Non-empty list of strings to embed.  Empty strings are skipped with
        a warning; their position in the output will contain an empty list.

    Returns
    -------
    list[list[float]]
        One embedding vector per input text.  Vectors are 768-dimensional
        for nomic-embed-text.

    Raises
    ------
    ConnectionError   If Ollama is not reachable.
    TimeoutError      If the request takes longer than EMBED_TIMEOUT seconds.
    ValueError        If the model is not installed or returns empty vectors.
    RuntimeError      For unexpected HTTP errors from the Ollama API.
    """
    if not texts:
        return []

    # Filter out empty/whitespace-only strings (ChromaDB will reject them)
    cleaned: list[tuple[int, str]] = []
    for i, t in enumerate(texts):
        if t and t.strip():
            cleaned.append((i, t.strip()))
        else:
            logger.warning("Skipping empty text at index %d", i)

    if not cleaned:
        raise ValueError("All provided texts are empty — cannot generate embeddings.")

    logger.info(
        "Generating embeddings for %d text(s) using model '%s' (batch_size=%d)",
        len(cleaned), OLLAMA_EMBED_MODEL, EMBED_BATCH_SIZE,
    )

    # Detect which API is available on the first call
    _use_legacy: Optional[bool] = None
    all_embeddings: list[list[float]] = []

    with httpx.Client() as client:
        # Process in batches
        for batch_start in range(0, len(cleaned), EMBED_BATCH_SIZE):
            batch = cleaned[batch_start: batch_start + EMBED_BATCH_SIZE]
            batch_texts = [t for _, t in batch]

            logger.debug(
                "  Embedding batch %d–%d of %d",
                batch_start + 1, batch_start + len(batch), len(cleaned),
            )

            if _use_legacy is None:
                # Auto-detect API on first batch
                result = _embed_batch_new(client, batch_texts)
                if result is not None:
                    _use_legacy = False
                    all_embeddings.extend(result)
                    logger.debug("  Using new /api/embed endpoint.")
                else:
                    _use_legacy = True
                    logger.info(
                        "  New /api/embed not found — falling back to legacy /api/embeddings"
                    )
                    for text in batch_texts:
                        all_embeddings.append(_embed_single_legacy(client, text))
            elif _use_legacy:
                for text in batch_texts:
                    all_embeddings.append(_embed_single_legacy(client, text))
            else:
                result = _embed_batch_new(client, batch_texts)
                if result is None:
                    raise RuntimeError("Ollama /api/embed returned 404 after initial success.")
                all_embeddings.extend(result)

    logger.info("Embeddings generated: %d vectors, dim=%d",
                len(all_embeddings), len(all_embeddings[0]) if all_embeddings else 0)
    return all_embeddings


def embed_query(text: str) -> list[float]:
    """
    Generate a single embedding vector for a query string.

    Convenience wrapper around embed_texts() for the common case of
    embedding a single user query before performing a vector search.

    Parameters
    ----------
    text : str
        The query string (e.g. the user's IT support question).

    Returns
    -------
    list[float]
        A single embedding vector.
    """
    if not text or not text.strip():
        raise ValueError("Query text cannot be empty.")
    results = embed_texts([text])
    return results[0]
