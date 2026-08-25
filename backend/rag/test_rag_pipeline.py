"""
backend/rag/test_rag_pipeline.py
================================
End-to-end test script for the complete RAG pipeline with relevance guard (Phase 3D).

What it tests
-------------
1. In-Scope Queries (VPN, Password, Outlook):
   - Similarity >= RAG_MIN_SIMILARITY (0.80)
   - Chunks retrieved and formatted as context
   - Granite 3.2 2B invoked to generate grounded troubleshooting response
2. Out-of-Scope Query ("What is the history of the internet?"):
   - Similarity < RAG_MIN_SIMILARITY (0.80)
   - Intercepted by Relevance Guard
   - Granite is NOT called with irrelevant knowledge-base context
   - Standard out-of-scope guidance is returned immediately without hallucination

Usage
-----
    python -m backend.rag.test_rag_pipeline
    # or
    python backend/rag/test_rag_pipeline.py
"""

import asyncio
import logging
import sys
import time
from pathlib import Path

# ── Ensure project root is on sys.path ────────────────────────────────────────
_THIS_FILE = Path(__file__).resolve()
_PROJECT_ROOT = _THIS_FILE.parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from backend.llm.ollama_client import generate_response
from backend.rag.retriever import (
    get_retriever,
    build_rag_context,
    OUT_OF_SCOPE_RESPONSE,
)

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("test_rag_pipeline")

# ── Visual formatting ─────────────────────────────────────────────────────────
DIVIDER = "─" * 74
THICK_DIVIDER = "═" * 74

E2E_QUERIES = [
    {
        "id": "1. VPN Authentication Error (In-Scope)",
        "query": "I can't connect to my VPN and I'm getting an authentication error.",
        "expect_in_scope": True,
    },
    {
        "id": "2. Forgotten Password (In-Scope)",
        "query": "I forgot my company password and need to reset it.",
        "expect_in_scope": True,
    },
    {
        "id": "3. Outlook Crashing (In-Scope)",
        "query": "My Outlook application keeps crashing when I try to open it.",
        "expect_in_scope": True,
    },
    {
        "id": "4. History of the Internet (Out-of-Scope)",
        "query": "What is the history of the internet?",
        "expect_in_scope": False,
    },
]


async def run_pipeline_tests():
    print(f"\n{THICK_DIVIDER}")
    print("  AI IT Support Agent — Phase 3D: End-to-End RAG Pipeline & Guard Test")
    print("  Pipeline: Query → Relevance Guard → Context Assembly → Granite 3.2 2B")
    print(f"{THICK_DIVIDER}\n")

    retriever = get_retriever()
    print(f"  Configured Threshold (RAG_MIN_SIMILARITY): {retriever.min_similarity:.2f}\n")

    for item in E2E_QUERIES:
        print(f"\n{DIVIDER}")
        print(f"  Test Case: {item['id']}")
        print(f"  User Query: \"{item['query']}\"")
        print(f"  Expected Scope: {'In-Scope' if item['expect_in_scope'] else 'Out-of-Scope'}")
        print(f"{DIVIDER}\n")

        t0 = time.perf_counter()

        # 1. Retrieve with relevance guard
        t_ret_start = time.perf_counter()
        chunks, is_relevant, top_sim = retriever.retrieve_with_relevance_guard(item["query"], top_k=3)
        ret_time = time.perf_counter() - t_ret_start

        print(f"  [1] Relevance Guard Evaluation (completed in {ret_time:.3f}s):")
        print(f"      Top Similarity: {top_sim:.4f} (Threshold: {retriever.min_similarity:.4f})")
        print(f"      Status: {'ACCEPTED (In-Scope)' if is_relevant else 'REJECTED (Out-of-Scope)'}")

        if not is_relevant:
            # Out-of-scope flow: Granite is NOT invoked with irrelevant chunks
            total_time = time.perf_counter() - t0
            print(f"\n  [2] Intercepted by Relevance Guard — Granite was NOT called with irrelevant chunks.")
            print(f"  [3] Response (Completed in {total_time:.3f}s):\n")
            for line in OUT_OF_SCOPE_RESPONSE.strip().split("\n"):
                print(f"      {line}")
            print()
            continue

        # In-scope flow: Show retrieved chunks and generate grounded response
        print(f"\n  [2] Retrieved {len(chunks)} In-Scope Chunks:")
        for rank, c in enumerate(chunks, start=1):
            print(f"      #{rank} Source: {c.source} | Sim: {c.similarity:.3f} | {c.section}")

        context = build_rag_context(chunks)

        print(f"\n  [3] Generating Grounded Response with Granite 3.2 2B (num_predict=400)...")
        t_llm_start = time.perf_counter()
        response = await generate_response(item["query"], rag_context=context)
        llm_time = time.perf_counter() - t_llm_start
        total_time = time.perf_counter() - t0

        print(f"\n  [4] Grounded AI Response (Generated in {llm_time:.2f}s | Total: {total_time:.2f}s):\n")
        for line in response.strip().split("\n"):
            print(f"      {line}")
        print()

    print(f"\n{THICK_DIVIDER}")
    print("  ✅ End-to-End RAG Pipeline & Relevance Guard test complete.")
    print(f"{THICK_DIVIDER}\n")


if __name__ == "__main__":
    asyncio.run(run_pipeline_tests())
