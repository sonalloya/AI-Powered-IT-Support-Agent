"""
backend/agent/test_followup_integration.py
==========================================
End-to-end multi-turn conversation integration test for Phase 4C.

Tests the full two-message interaction flow:
  Turn 1: User: "My VPN isn't working."
          → Classifier: VPN
          → Sufficiency check: needs_followup = True
          → Agent returns ONE follow-up question
          → Verification: RAG and troubleshooting LLM are NOT triggered!

  Turn 2: User: "I'm getting an authentication error."
          → Contextualizer merges Turn 1 + Turn 2 context
          → Classifier: VPN
          → Sufficiency check: needs_followup = False
          → Category-Aware RAG retrieves VPN knowledge chunks
          → Relevance Guard: ACCEPTED
          → Granite 3.2 2B generates grounded troubleshooting steps

Usage
-----
    python -m backend.agent.test_followup_integration
    # or
    python backend/agent/test_followup_integration.py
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

from backend.agent.classifier import classify_issue
from backend.agent.followup import evaluate_sufficiency, FollowUpDecision
from backend.agent.session import SessionManager
from backend.llm.ollama_client import generate_response
from backend.rag.retriever import get_retriever, build_rag_context

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("test_followup_integration")

# ── Visual formatting ─────────────────────────────────────────────────────────
DIVIDER = "─" * 78
THICK_DIVIDER = "═" * 78

AGENT_MIN_CONFIDENCE = float(os.getenv("AGENT_MIN_CONFIDENCE", "0.70"))


async def process_chat_turn(session_mgr: SessionManager, session_id: str, message: str) -> dict:
    """Simulate a single request through the full Phase 4C pipeline."""
    req_start = time.perf_counter()
    clean_msg = message.strip()

    # 1. Contextualize
    contextualized_query = session_mgr.get_contextualized_query(session_id, clean_msg)

    # 2. Classify
    t_class = time.perf_counter()
    classification = await classify_issue(contextualized_query)
    class_time = time.perf_counter() - t_class

    # 3. Follow-up sufficiency check
    t_fol = time.perf_counter()
    decision: FollowUpDecision = await evaluate_sufficiency(
        clean_msg,
        category=classification.category,
        contextualized_query=contextualized_query,
    )
    fol_time = time.perf_counter() - t_fol

    if decision.needs_followup and decision.question:
        session_mgr.add_message(session_id, "user", clean_msg, category=classification.category)
        session_mgr.add_message(
            session_id,
            "assistant",
            decision.question,
            category=classification.category,
            needs_followup=True,
        )
        total_time = time.perf_counter() - req_start
        return {
            "query": clean_msg,
            "contextualized_query": contextualized_query,
            "category": classification.category,
            "confidence": classification.confidence,
            "needs_followup": True,
            "rag_called": False,
            "llm_troubleshoot_called": False,
            "reply": decision.question,
            "sources": [],
            "timings": {
                "classification": class_time,
                "followup": fol_time,
                "retrieval": 0.0,
                "generation": 0.0,
                "total": total_time,
            },
        }

    # 4. RAG Retrieval
    effective_category = (
        classification.category
        if classification.confidence >= AGENT_MIN_CONFIDENCE and classification.category != "Unknown"
        else None
    )

    t_ret = time.perf_counter()
    retriever = get_retriever()
    chunks, is_relevant, top_sim = retriever.retrieve_with_relevance_guard(
        contextualized_query,
        category=effective_category,
    )
    ret_time = time.perf_counter() - t_ret

    # 5. LLM Grounded Generation
    rag_context = build_rag_context(chunks)
    t_llm = time.perf_counter()
    reply = await generate_response(contextualized_query, rag_context=rag_context)
    llm_time = time.perf_counter() - t_llm

    session_mgr.add_message(session_id, "user", clean_msg, category=classification.category)
    session_mgr.add_message(session_id, "assistant", reply, category=classification.category, needs_followup=False)

    total_time = time.perf_counter() - req_start
    return {
        "query": clean_msg,
        "contextualized_query": contextualized_query,
        "category": classification.category,
        "confidence": classification.confidence,
        "needs_followup": False,
        "rag_called": True,
        "llm_troubleshoot_called": True,
        "sources": [c.source for c in chunks],
        "top_similarity": top_sim,
        "reply": reply,
        "timings": {
            "classification": class_time,
            "followup": fol_time,
            "retrieval": ret_time,
            "generation": llm_time,
            "total": total_time,
        },
    }


async def run_multi_turn_test():
    print(f"\n{THICK_DIVIDER}")
    print("  AI IT Support Agent — Phase 4C: Multi-Turn Follow-Up Integration Test")
    print("  Scenario: Vague initial query -> Follow-up Question -> User reply -> Grounded RAG Answer")
    print(f"{THICK_DIVIDER}\n")

    session_mgr = SessionManager()
    test_session_id = "test_turn_session_01"

    # ─────────────────────────────────────────────────────────────
    # TURN 1: Vague query
    # ─────────────────────────────────────────────────────────────
    print(f"{DIVIDER}")
    print("  TURN 1: User says: \"My VPN isn't working.\"")
    print(f"{DIVIDER}")

    turn1 = await process_chat_turn(session_mgr, test_session_id, "My VPN isn't working.")

    t1_pass = (
        turn1["category"] == "VPN"
        and turn1["needs_followup"] is True
        and turn1["rag_called"] is False
        and turn1["llm_troubleshoot_called"] is False
        and bool(turn1["reply"])
    )

    print(f"  [CLASSIFIER] Category: {turn1['category']} (Confidence: {turn1['confidence']:.2f})")
    print(f"  [FOLLOWUP]   Needs Follow-Up: {turn1['needs_followup']}")
    print(f"  [RAG]        RAG Ingestion/Retrieval Triggered: {turn1['rag_called']} (Expected: False)")
    print(f"  [LLM]        Final Troubleshooting Generated: {turn1['llm_troubleshoot_called']} (Expected: False)")
    print(f"  [PERFORMANCE] Class: {turn1['timings']['classification']:.2f}s | Followup: {turn1['timings']['followup']:.2f}s | Total: {turn1['timings']['total']:.2f}s")
    print(f"  [AGENT REPLY] \"{turn1['reply']}\"")
    print(f"  Turn 1 Status: {'✅ PASS' if t1_pass else '❌ FAIL'}\n")

    # ─────────────────────────────────────────────────────────────
    # TURN 2: User provides clarification
    # ─────────────────────────────────────────────────────────────
    print(f"{DIVIDER}")
    print("  TURN 2: User replies: \"I'm getting an authentication error.\"")
    print(f"{DIVIDER}")

    turn2 = await process_chat_turn(session_mgr, test_session_id, "I'm getting an authentication error.")

    t2_pass = (
        turn2["category"] == "VPN"
        and turn2["needs_followup"] is False
        and turn2["rag_called"] is True
        and turn2["llm_troubleshoot_called"] is True
        and any("vpn" in s.lower() for s in turn2["sources"])
    )

    print(f"  [SESSION]    Contextualized Query: \"{turn2['contextualized_query']}\"")
    print(f"  [CLASSIFIER] Category: {turn2['category']} (Confidence: {turn2['confidence']:.2f})")
    print(f"  [FOLLOWUP]   Needs Follow-Up: {turn2['needs_followup']} (Expected: False)")
    print(f"  [RAG]        Sources Retrieved: {turn2['sources']}")
    print(f"  [LLM]        Grounded Generation: {turn2['llm_troubleshoot_called']} (Expected: True)")
    print(f"  [PERFORMANCE] Class: {turn2['timings']['classification']:.2f}s | Followup: {turn2['timings']['followup']:.2f}s | RAG: {turn2['timings']['retrieval']:.3f}s | LLM: {turn2['timings']['generation']:.2f}s | Total: {turn2['timings']['total']:.2f}s")

    print("\n  [AGENT FINAL ANSWER]:")
    for line in turn2["reply"].strip().split("\n")[:6]:
        print(f"    {line}")
    if len(turn2["reply"].strip().split("\n")) > 6:
        print("    ...")

    print(f"\n  Turn 2 Status: {'✅ PASS' if t2_pass else '❌ FAIL'}")

    overall_pass = t1_pass and t2_pass
    print(f"\n{THICK_DIVIDER}")
    if overall_pass:
        print("  ✅ All Multi-Turn Conversation & Follow-Up tests passed successfully!")
    else:
        print("  ❌ Multi-Turn test failed. Review output above.")
    print(f"{THICK_DIVIDER}\n")

    return overall_pass


if __name__ == "__main__":
    success = asyncio.run(run_multi_turn_test())
    sys.exit(0 if success else 1)
