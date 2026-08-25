"""
backend/agent/test_resolution_integration.py
============================================
End-to-end multi-turn resolution & escalation integration test (Phase 4D).

Validates two complete multi-turn conversation paths:

Conversation Path 1 (Escalation Flow):
  Turn 1: User: "My VPN isn't working."
          → Classifier: VPN
          → Follow-Up Check: needs_followup = True (Asks for error details)
  Turn 2: User: "Authentication error."
          → Contextualizer merges Turn 1 + Turn 2
          → Follow-Up Check: needs_followup = False
          → RAG retrieves VPN chunks -> Granite provides troubleshooting steps
  Turn 3: User: "I restarted the VPN client but it still says authentication failed."
          → Resolution Detector: STILL_TROUBLESHOOTING
  Turn 4: User: "I checked credentials, verified MFA, restarted the client, and reinstalled it. It still fails."
          → Resolution Detector: ESCALATION_RECOMMENDED

Conversation Path 2 (Resolution Flow):
  Turn 1: User: "My VPN isn't working."
          → Follow-Up Question
  Turn 2: User: "Authentication error."
          → VPN Troubleshooting Response
  Turn 3: User: "I restarted the client and now it works."
          → Resolution Detector: RESOLVED

Usage
-----
    python -m backend.agent.test_resolution_integration
    # or
    python backend/agent/test_resolution_integration.py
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
from backend.agent.resolution import evaluate_resolution, ResolutionDecision
from backend.agent.session import SessionManager
from backend.llm.ollama_client import generate_response
from backend.rag.retriever import get_retriever, build_rag_context

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("test_resolution_integration")

# ── Visual formatting ─────────────────────────────────────────────────────────
DIVIDER = "─" * 78
THICK_DIVIDER = "═" * 78

AGENT_MIN_CONFIDENCE = float(os.getenv("AGENT_MIN_CONFIDENCE", "0.70"))
AGENT_MAX_TROUBLESHOOTING_ATTEMPTS = int(os.getenv("AGENT_MAX_TROUBLESHOOTING_ATTEMPTS", "2"))


async def process_chat_request(session_mgr: SessionManager, session_id: str, message: str) -> dict:
    """Execute the full Phase 4D pipeline programmatically for a session turn."""
    req_start = time.perf_counter()
    clean_msg = message.strip()
    meta = session_mgr.get_metadata(session_id)

    # ── BRANCH A: Active Troubleshooting -> Resolution Check ──────────
    if session_mgr.has_active_troubleshooting(session_id):
        t_res = time.perf_counter()
        resolution: ResolutionDecision = await evaluate_resolution(
            user_feedback=clean_msg,
            original_issue=meta.get("original_issue"),
            category=meta.get("category"),
            troubleshooting_cycles=meta.get("troubleshooting_cycles", 1),
        )
        res_time = time.perf_counter() - t_res

        if resolution.status == "RESOLVED":
            session_mgr.add_message(session_id, "user", clean_msg, category=meta.get("category"))
            session_mgr.add_message(
                session_id,
                "assistant",
                "Great! I am glad to hear the issue has been resolved.",
                category=meta.get("category"),
                needs_followup=False,
                resolution_status="RESOLVED",
            )
            total_time = time.perf_counter() - req_start
            return {
                "turn_type": "RESOLUTION_FEEDBACK",
                "resolution_status": "RESOLVED",
                "escalation_recommended": False,
                "needs_followup": False,
                "reply": "Great! I am glad to hear the issue has been resolved.",
                "timings": {"resolution": res_time, "total": total_time},
            }

        if resolution.status == "ESCALATION_RECOMMENDED":
            session_mgr.add_message(session_id, "user", clean_msg, category=meta.get("category"))
            session_mgr.add_message(
                session_id,
                "assistant",
                "I recommend escalating this request to the IT Support team.",
                category=meta.get("category"),
                needs_followup=False,
                resolution_status="ESCALATION_RECOMMENDED",
            )
            total_time = time.perf_counter() - req_start
            return {
                "turn_type": "RESOLUTION_FEEDBACK",
                "resolution_status": "ESCALATION_RECOMMENDED",
                "escalation_recommended": True,
                "needs_followup": False,
                "reply": "I recommend escalating this request to the IT Support team.",
                "timings": {"resolution": res_time, "total": total_time},
            }

        # Still troubleshooting: continue with next steps
        total_time = time.perf_counter() - req_start
        return {
            "turn_type": "RESOLUTION_FEEDBACK",
            "resolution_status": "STILL_TROUBLESHOOTING",
            "escalation_recommended": False,
            "needs_followup": False,
            "reply": "The issue is still unresolved. Let's try the next troubleshooting step.",
            "timings": {"resolution": res_time, "total": total_time},
        }

    # ── BRANCH B: Initial / Clarification Query ───────────────────────
    contextualized_query = session_mgr.get_contextualized_query(session_id, clean_msg)

    t_class = time.perf_counter()
    classification = await classify_issue(contextualized_query)
    class_time = time.perf_counter() - t_class

    t_fol = time.perf_counter()
    followup: FollowUpDecision = await evaluate_sufficiency(
        clean_msg,
        category=classification.category,
        contextualized_query=contextualized_query,
    )
    fol_time = time.perf_counter() - t_fol

    if followup.needs_followup and followup.question:
        session_mgr.add_message(session_id, "user", clean_msg, category=classification.category)
        session_mgr.add_message(
            session_id,
            "assistant",
            followup.question,
            category=classification.category,
            needs_followup=True,
        )
        total_time = time.perf_counter() - req_start
        return {
            "turn_type": "FOLLOWUP_QUESTION",
            "category": classification.category,
            "needs_followup": True,
            "reply": followup.question,
            "timings": {"classification": class_time, "followup": fol_time, "total": total_time},
        }

    # Category-Aware RAG
    effective_category = classification.category if classification.confidence >= AGENT_MIN_CONFIDENCE else None
    t_ret = time.perf_counter()
    retriever = get_retriever()
    chunks, is_relevant, top_sim = retriever.retrieve_with_relevance_guard(
        contextualized_query,
        category=effective_category,
    )
    ret_time = time.perf_counter() - t_ret

    rag_context = build_rag_context(chunks)
    t_llm = time.perf_counter()
    reply = await generate_response(contextualized_query, rag_context=rag_context)
    llm_time = time.perf_counter() - t_llm

    session_mgr.add_message(session_id, "user", clean_msg, category=classification.category)
    session_mgr.add_message(
        session_id,
        "assistant",
        reply,
        category=classification.category,
        needs_followup=False,
        resolution_status="STILL_TROUBLESHOOTING",
    )
    session_mgr.record_troubleshooting_provided(session_id, classification.category, clean_msg)

    total_time = time.perf_counter() - req_start
    return {
        "turn_type": "TROUBLESHOOTING_RESPONSE",
        "category": classification.category,
        "needs_followup": False,
        "sources": [c.source for c in chunks],
        "reply": reply,
        "timings": {
            "classification": class_time,
            "followup": fol_time,
            "retrieval": ret_time,
            "generation": llm_time,
            "total": total_time,
        },
    }


async def run_integration_tests():
    print(f"\n{THICK_DIVIDER}")
    print("  AI IT Support Agent — Phase 4D: Multi-Turn Resolution & Escalation Test")
    print(f"{THICK_DIVIDER}\n")

    # ═════════════════════════════════════════════════════════════════
    # CONVERSATION PATH 1: Escalation Flow
    # ═════════════════════════════════════════════════════════════════
    print(f"\n{'━'*78}")
    print("  SCENARIO 1: Escalation Path (4 Turns)")
    print(f"{'━'*78}")

    session_mgr = SessionManager()
    s1 = "session_escalation_01"

    # Turn 1: Vague query
    print(f"\n{DIVIDER}\n  Turn 1: User says: \"My VPN isn't working.\"\n{DIVIDER}")
    t1 = await process_chat_request(session_mgr, s1, "My VPN isn't working.")
    p1 = t1.get("needs_followup") is True and bool(t1.get("reply"))
    print(f"  Result: Follow-Up Asked = \"{t1['reply']}\" | Status: {'✅ PASS' if p1 else '❌ FAIL'}")

    # Turn 2: Clarification -> Troubleshooting
    print(f"\n{DIVIDER}\n  Turn 2: User replies: \"Authentication error.\"\n{DIVIDER}")
    t2 = await process_chat_request(session_mgr, s1, "Authentication error.")
    p2 = t2.get("needs_followup") is False and len(t2.get("sources", [])) > 0
    print(f"  Result: Grounded Troubleshooting Given (Sources: {t2.get('sources')}) | Status: {'✅ PASS' if p2 else '❌ FAIL'}")

    # Turn 3: First attempt failed -> STILL_TROUBLESHOOTING
    print(f"\n{DIVIDER}\n  Turn 3: User says: \"I restarted the VPN client but it still says authentication failed.\"\n{DIVIDER}")
    t3 = await process_chat_request(session_mgr, s1, "I restarted the VPN client but it still says authentication failed.")
    p3 = t3.get("resolution_status") == "STILL_TROUBLESHOOTING"
    print(f"  Result: Resolution Status = {t3.get('resolution_status')} | Escalation = {t3.get('escalation_recommended')} | Status: {'✅ PASS' if p3 else '❌ FAIL'}")

    # Turn 4: Multiple attempts failed -> ESCALATION_RECOMMENDED
    print(f"\n{DIVIDER}\n  Turn 4: User says: \"I checked credentials, verified MFA, restarted the client, and reinstalled it. It still fails.\"\n{DIVIDER}")
    t4 = await process_chat_request(session_mgr, s1, "I checked credentials, verified MFA, restarted the client, and reinstalled it. It still fails.")
    p4 = t4.get("resolution_status") == "ESCALATION_RECOMMENDED" and t4.get("escalation_recommended") is True
    print(f"  Result: Resolution Status = {t4.get('resolution_status')} | Escalation = {t4.get('escalation_recommended')} | Status: {'✅ PASS' if p4 else '❌ FAIL'}")

    # ═════════════════════════════════════════════════════════════════
    # CONVERSATION PATH 2: Resolved Flow
    # ═════════════════════════════════════════════════════════════════
    print(f"\n{'━'*78}")
    print("  SCENARIO 2: Successful Resolution Path (3 Turns)")
    print(f"{'━'*78}")

    session_mgr_res = SessionManager()
    s2 = "session_resolved_02"

    # Turn 1
    t2_1 = await process_chat_request(session_mgr_res, s2, "My VPN isn't working.")
    # Turn 2
    t2_2 = await process_chat_request(session_mgr_res, s2, "Authentication error.")
    # Turn 3: Resolved
    print(f"\n{DIVIDER}\n  Turn 3: User says: \"I restarted the client and now it works.\"\n{DIVIDER}")
    t2_3 = await process_chat_request(session_mgr_res, s2, "I restarted the client and now it works.")
    p2_3 = t2_3.get("resolution_status") == "RESOLVED" and t2_3.get("escalation_recommended") is False
    print(f"  Result: Resolution Status = {t2_3.get('resolution_status')} | Escalation = {t2_3.get('escalation_recommended')} | Status: {'✅ PASS' if p2_3 else '❌ FAIL'}")

    all_passed = p1 and p2 and p3 and p4 and p2_3
    print(f"\n{THICK_DIVIDER}")
    if all_passed:
        print("  ✅ All Multi-Turn Resolution & Escalation Integration Tests PASSED!")
    else:
        print("  ❌ Some multi-turn tests failed. Review output above.")
    print(f"{THICK_DIVIDER}\n")

    return all_passed


if __name__ == "__main__":
    success = asyncio.run(run_integration_tests())
    sys.exit(0 if success else 1)
