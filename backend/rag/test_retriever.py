"""
backend/rag/test_retriever.py
=============================
Validation script for the RAG Retriever with Relevance Guard (Phase 3D).

What it tests
-------------
1. Query embedding generation via Ollama (nomic-embed-text).
2. Semantic similarity search against ChromaDB (it_support_knowledge).
3. Retrieval of top-K relevant chunks with metadata and similarity scores.
4. Relevance guard evaluation:
   - In-scope queries (VPN, Password, Outlook) must have similarity >= RAG_MIN_SIMILARITY (0.80).
   - Out-of-scope queries ("What is the history of the internet?") must be rejected (< 0.80).

Usage
-----
    python -m backend.rag.test_retriever
    # or
    python backend/rag/test_retriever.py
"""

import logging
import sys
from pathlib import Path

# ── Ensure project root is on sys.path ────────────────────────────────────────
_THIS_FILE = Path(__file__).resolve()
_PROJECT_ROOT = _THIS_FILE.parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from backend.rag.retriever import RAGRetriever, build_rag_context

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("test_retriever")

# ── Visual formatting ─────────────────────────────────────────────────────────
DIVIDER = "─" * 74
THICK_DIVIDER = "═" * 74

TEST_QUERIES = [
    {
        "id": "TEST 1 — VPN Query (In-Scope)",
        "query": "I can't connect to my VPN and I'm getting an authentication error.",
        "expected_category": "VPN",
        "should_pass_guard": True,
    },
    {
        "id": "TEST 2 — Password Query (In-Scope)",
        "query": "I forgot my company password.",
        "expected_category": "Password",
        "should_pass_guard": True,
    },
    {
        "id": "TEST 3 — Outlook Query (In-Scope)",
        "query": "Outlook keeps crashing when I open it.",
        "expected_category": "Outlook",
        "should_pass_guard": True,
    },
    {
        "id": "TEST 4 — Out-of-Scope Query",
        "query": "What is the history of the internet?",
        "expected_category": "None",
        "should_pass_guard": False,
    },
]


def run_tests() -> int:
    print(f"\n{THICK_DIVIDER}")
    print("  AI IT Support Agent — Phase 3D: RAG Retriever & Relevance Guard Test")
    print(f"{THICK_DIVIDER}\n")

    retriever = RAGRetriever(top_k=3)
    print(f"  Configured Relevance Threshold (RAG_MIN_SIMILARITY): {retriever.min_similarity:.2f}\n")

    all_passed = True

    for item in TEST_QUERIES:
        print(f"\n{DIVIDER}")
        print(f"  {item['id']}")
        print(f"  Query: \"{item['query']}\"")
        print(f"  Expected to Pass Guard: {item['should_pass_guard']}")
        print(f"{DIVIDER}\n")

        chunks, is_relevant, top_sim = retriever.retrieve_with_relevance_guard(item["query"], top_k=3)

        if not chunks:
            print("  ❌ No chunks retrieved! Make sure Phase 3C ingestion has run.")
            all_passed = False
            continue

        print(f"  {'Rank':<5} {'Source':<32} {'Category':<15} {'Similarity':<12} {'Section / Step'}")
        print(f"  {'-'*5} {'-'*32} {'-'*15} {'-'*12} {'-'*20}")

        for rank, res in enumerate(chunks, start=1):
            step_info = f"{res.section} > {res.step}" if res.step else res.section
            print(
                f"  #{rank:<4} {res.source:<32} {res.category:<15} "
                f"{res.similarity:<12.4f} {step_info}"
            )

        print(f"\n  Top Similarity Score: {top_sim:.4f} (Threshold: {retriever.min_similarity:.4f})")
        print(f"  Relevance Guard Decision: {'ACCEPTED (In-Scope)' if is_relevant else 'REJECTED (Out-of-Scope)'}")

        # Check guard decision against expectation
        if is_relevant == item["should_pass_guard"]:
            print("  ✅ Guard decision matches expectation.")
        else:
            print(f"  ❌ Guard decision MISMATCH: got {is_relevant}, expected {item['should_pass_guard']}")
            all_passed = False

        if is_relevant:
            context_str = build_rag_context(chunks)
            print(f"  ✅ In-scope context formatted ({len(context_str)} characters).")

    print(f"\n{THICK_DIVIDER}")
    if all_passed:
        print("  ✅ All RAG Retriever & Relevance Guard tests passed.")
        print(f"{THICK_DIVIDER}\n")
        return 0
    else:
        print("  ❌ Some tests failed. Review output above.")
        print(f"{THICK_DIVIDER}\n")
        return 1


if __name__ == "__main__":
    sys.exit(run_tests())
