"""
backend/agent/test_integration.py
=================================
End-to-end integration test script for Phase 4B.

Validates the full request pipeline:
  User Query
      ↓
  IT Issue Classifier (Granite 3.2 2B)
      ↓
  Category + Confidence Evaluation
      ↓
  Category-Aware Semantic RAG Retrieval (nomic-embed-text + ChromaDB)
      ↓
  Relevance Guard (RAG_MIN_SIMILARITY)
      ↓
  Grounded Generation (Granite 3.2 2B) [Only if In-Scope]
      ↓
  Final Response + Latency Logging

Usage
-----
    python -m backend.agent.test_integration
    # or
    python backend/agent/test_integration.py
"""

import asyncio
import logging
import os
import sys
import time
from pathlib import Path

# ── Ensure project root is on sys.path ────────────────────────────────────────
_THIS_FILE = Path(__file__).resolve()
_PROJECT_ROOT = _THIS_FILE.parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from backend.agent.classifier import classify_issue, IssueClassification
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
logger = logging.getLogger("test_integration")

# ── Visual formatting ─────────────────────────────────────────────────────────
DIVIDER = "─" * 78
THICK_DIVIDER = "═" * 78

AGENT_MIN_CONFIDENCE = float(os.getenv("AGENT_MIN_CONFIDENCE", "0.70"))

INTEGRATION_TESTS = [
    {
        "id": "TEST 1",
        "query": "I can't connect to my VPN and I'm getting an authentication error.",
        "expected_category": "VPN",
        "expect_llm_call": True,
    },
    {
        "id": "TEST 2",
        "query": "I forgot my company password.",
        "expected_category": "Password",
        "expect_llm_call": True,
    },
    {
        "id": "TEST 3",
        "query": "My Wi-Fi keeps disconnecting.",
        "expected_category": "Network",
        "expect_llm_call": True,
    },
    {
        "id": "TEST 4",
        "query": "Outlook crashes every time I open it.",
        "expected_category": "Outlook",
        "expect_llm_call": True,
    },
    {
        "id": "TEST 5",
        "query": "I need to install Python on my company laptop.",
        "expected_category": "Software Installation",
        "expect_llm_call": True,
    },
    {
        "id": "TEST 6",
        "query": "I cannot access the shared company folder.",
        "expected_category": "Access",
        "expect_llm_call": True,
    },
    {
        "id": "TEST 7",
        "query": "I am getting an authentication failed error.",
        "expected_category": "Common IT Errors",
        "expect_llm_call": True,
    },
    {
        "id": "TEST 8",
        "query": "What is the history of the internet?",
        "expected_category": "Unknown",
        "expect_llm_call": False,
    },
]


async def run_integration_pipeline(query: str) -> dict:
    """Execute the Phase 4B pipeline programmatically for a query."""
    req_start = time.perf_counter()

    # 1. Classification
    t_class_start = time.perf_counter()
    classification: IssueClassification = await classify_issue(query)
    class_duration = time.perf_counter() - t_class_start

    # 2. Unknown check
    if classification.category == "Unknown" and classification.confidence >= AGENT_MIN_CONFIDENCE:
        total_duration = time.perf_counter() - req_start
        return {
            "query": query,
            "category": classification.category,
            "confidence": classification.confidence,
            "reason": classification.reason,
            "is_out_of_scope": True,
            "llm_called": False,
            "sources": [],
            "reply": OUT_OF_SCOPE_RESPONSE,
            "timings": {
                "classification": class_duration,
                "retrieval": 0.0,
                "generation": 0.0,
                "total": total_duration,
            },
        }

    # 3. Category-Aware RAG Retrieval
    effective_category = (
        classification.category
        if classification.confidence >= AGENT_MIN_CONFIDENCE and classification.category != "Unknown"
        else None
    )

    t_ret_start = time.perf_counter()
    retriever = get_retriever()
    retrieved_chunks, is_relevant, top_similarity = retriever.retrieve_with_relevance_guard(
        query,
        category=effective_category,
    )
    retrieval_duration = time.perf_counter() - t_ret_start

    # 4. Relevance Guard Check
    if not is_relevant:
        total_duration = time.perf_counter() - req_start
        return {
            "query": query,
            "category": classification.category,
            "confidence": classification.confidence,
            "reason": classification.reason,
            "is_out_of_scope": True,
            "llm_called": False,
            "sources": [],
            "reply": OUT_OF_SCOPE_RESPONSE,
            "timings": {
                "classification": class_duration,
                "retrieval": retrieval_duration,
                "generation": 0.0,
                "total": total_duration,
            },
        }

    # 5. LLM Generation
    rag_context = build_rag_context(retrieved_chunks)
    t_llm_start = time.perf_counter()
    reply = await generate_response(query, rag_context=rag_context)
    llm_duration = time.perf_counter() - t_llm_start
    total_duration = time.perf_counter() - req_start

    return {
        "query": query,
        "category": classification.category,
        "confidence": classification.confidence,
        "reason": classification.reason,
        "is_out_of_scope": False,
        "llm_called": True,
        "sources": [c.source for c in retrieved_chunks],
        "top_similarity": top_similarity,
        "reply": reply,
        "timings": {
            "classification": class_duration,
            "retrieval": retrieval_duration,
            "generation": llm_duration,
            "total": total_duration,
        },
    }


async def run_all_tests():
    print(f"\n{THICK_DIVIDER}")
    print("  AI IT Support Agent — Phase 4B: Full Integration Pipeline Test")
    print("  Pipeline: Query → Classifier → Category-Aware RAG → Guard → Granite 3.2 2B")
    print(f"{THICK_DIVIDER}\n")

    passed_count = 0
    total_count = len(INTEGRATION_TESTS)

    for tc in INTEGRATION_TESTS:
        print(f"\n{DIVIDER}")
        print(f"  {tc['id']}: \"{tc['query']}\"")
        print(f"  Expected Category: {tc['expected_category']} | Expect LLM Call: {tc['expect_llm_call']}")
        print(f"{DIVIDER}")

        res = await run_integration_pipeline(tc["query"])

        cat_match = res["category"].lower() == tc["expected_category"].lower()
        llm_match = res["llm_called"] == tc["expect_llm_call"]

        is_pass = cat_match and llm_match
        if is_pass:
            passed_count += 1
            status_str = "✅ PASS"
        else:
            status_str = "❌ FAIL"

        t = res["timings"]
        print(f"  [CLASSIFIER] Category: {res['category']} (Expected: {tc['expected_category']}) | Confidence: {res['confidence']:.2f}")
        print(f"  [CLASSIFIER] Reason: {res['reason']}")
        print(f"  [RAG] Sources: {res['sources'] if res['sources'] else 'None (Out of Scope)'}")
        print(f"  [LLM] Generation Called: {res['llm_called']}")
        print(f"  [PERFORMANCE] Classification: {t['classification']:.2f}s | Retrieval: {t['retrieval']:.3f}s | LLM: {t['generation']:.2f}s | Total: {t['total']:.2f}s")
        print(f"  Status: {status_str}")

        print("\n  Response Preview:")
        preview_lines = res["reply"].strip().split("\n")[:4]
        for line in preview_lines:
            print(f"    {line}")
        if len(res["reply"].strip().split("\n")) > 4:
            print("    ...")

    print(f"\n{THICK_DIVIDER}")
    print(f"  Summary: {passed_count}/{total_count} tests passed ({(passed_count/total_count)*100:.1f}%)")
    if passed_count == total_count:
        print("  ✅ All Phase 4B Integration tests passed successfully!")
    else:
        print("  ⚠️ Some integration test cases differed from expectations.")
    print(f"{THICK_DIVIDER}\n")

    return passed_count == total_count


if __name__ == "__main__":
    success = asyncio.run(run_all_tests())
    sys.exit(0 if success else 1)
