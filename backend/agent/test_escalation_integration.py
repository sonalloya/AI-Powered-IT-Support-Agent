"""
backend/agent/test_escalation_integration.py
============================================
End-to-end multi-turn escalation and support ticket integration test (Phase 5A/Fix).

Tests:
  Scenario 1: Escalation Path (Multi-turn with follow-up, grounded guidance, still troubleshooting, and escalation)
  Scenario 2: Successful Resolution Path (Closes loop with NO ticket created)
  Scenario 3: Direct VPN Troubleshooting -> Immediate Escalation on Feedback (No RAG on feedback, High Priority Ticket)

Usage
-----
    python -m backend.agent.test_escalation_integration
    # or
    python backend/agent/test_escalation_integration.py
"""

import asyncio
import datetime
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
from backend.agent.ticket import (
    SupportTicket,
    determine_priority,
    generate_escalation_summary,
    generate_ticket_id,
    TICKETS_DIR,
)
from backend.agent.ticket_store import LocalTicketStore
from backend.llm.ollama_client import generate_response
from backend.rag.retriever import get_retriever, build_rag_context

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("test_escalation_integration")

DIVIDER = "─" * 78
THICK_DIVIDER = "═" * 78

AGENT_MIN_CONFIDENCE = float(os.getenv("AGENT_MIN_CONFIDENCE", "0.70"))
AGENT_MAX_TROUBLESHOOTING_ATTEMPTS = int(os.getenv("AGENT_MAX_TROUBLESHOOTING_ATTEMPTS", "2"))


async def process_escalation_turn(
    session_mgr: SessionManager,
    ticket_store: LocalTicketStore,
    session_id: str,
    message: str,
) -> dict:
    """Simulate a chat turn through the full Phase 5A pipeline."""
    clean_msg = message.strip()
    meta = session_mgr.get_metadata(session_id)

    # ── BRANCH A: Active Troubleshooting ──────────────────────────────
    if session_mgr.has_active_troubleshooting(session_id):
        resolution: ResolutionDecision = await evaluate_resolution(
            user_feedback=clean_msg,
            original_issue=meta.get("original_issue"),
            category=meta.get("category"),
            previous_guidance=meta.get("last_troubleshooting_guidance"),
            troubleshooting_cycles=meta.get("troubleshooting_cycles", 1),
            conversation_history=session_mgr.get_history(session_id),
        )

        # 1. RESOLVED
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
            return {
                "turn_type": "RESOLUTION",
                "resolution_status": "RESOLVED",
                "ticket_created": False,
                "ticket_id": None,
                "reply": "Great! I am glad to hear the issue has been resolved.",
            }

        # 2. ESCALATION_RECOMMENDED
        is_escalated = (
            resolution.status == "ESCALATION_RECOMMENDED"
            or meta.get("troubleshooting_cycles", 1) >= AGENT_MAX_TROUBLESHOOTING_ATTEMPTS
        )

        if is_escalated:
            # Duplicate check
            existing_ticket_id = session_mgr.get_active_ticket_id(session_id)
            if existing_ticket_id:
                existing_ticket = ticket_store.get_ticket(existing_ticket_id)
                return {
                    "turn_type": "DUPLICATE_ESCALATION",
                    "resolution_status": "ESCALATION_RECOMMENDED",
                    "ticket_created": False,
                    "is_duplicate": True,
                    "ticket_id": existing_ticket_id,
                    "priority": existing_ticket.priority if existing_ticket else "HIGH",
                    "reply": f"Your issue has already been escalated. Ticket ID: {existing_ticket_id}",
                }

            # Record latest user turn so extract_attempted_steps sees it
            session_mgr.add_message(session_id, "user", clean_msg, category=meta.get("category"))

            # New Ticket Generation with accurately extracted confirmed attempts
            attempts = session_mgr.extract_attempted_steps(session_id)
            cat_name = meta.get("category") or "General IT"
            orig_issue = meta.get("original_issue") or clean_msg
            priority = determine_priority(cat_name, clean_msg, attempts, orig_issue)

            summary_obj = await generate_escalation_summary(
                category=cat_name,
                original_issue=orig_issue,
                troubleshooting_attempts=attempts,
                escalation_reason=resolution.escalation_reason or "Troubleshooting failed.",
                conversation_history=session_mgr.get_history(session_id),
            )

            ticket_id = generate_ticket_id(ticket_store.tickets_dir)
            ticket = SupportTicket(
                ticket_id=ticket_id,
                category=cat_name,
                priority=priority,
                title=f"{cat_name} Authentication Escalation",
                description=orig_issue,
                troubleshooting_attempts=attempts,
                resolution_status="ESCALATION_RECOMMENDED",
                escalation_reason=resolution.escalation_reason or "Multiple troubleshooting attempts failed.",
                conversation_summary=summary_obj.summary,
                status="OPEN",
                created_at=datetime.datetime.utcnow().isoformat() + "Z",
            )
            ticket_store.create_ticket(ticket)
            session_mgr.set_active_ticket_id(session_id, ticket_id)

            session_mgr.add_message(
                session_id,
                "assistant",
                f"Escalated to IT support. Ticket ID: {ticket.ticket_id}",
                category=cat_name,
                needs_followup=False,
                resolution_status="ESCALATION_RECOMMENDED",
            )

            return {
                "turn_type": "ESCALATION_TICKET",
                "resolution_status": "ESCALATION_RECOMMENDED",
                "ticket_created": True,
                "is_duplicate": False,
                "ticket_id": ticket.ticket_id,
                "priority": ticket.priority,
                "summary": ticket.conversation_summary,
                "attempts": ticket.troubleshooting_attempts,
                "reply": f"Escalated to IT support. Ticket ID: {ticket.ticket_id}",
            }

        # 3. STILL_TROUBLESHOOTING
        session_mgr.add_message(session_id, "user", clean_msg, category=meta.get("category"))
        return {
            "turn_type": "STILL_TROUBLESHOOTING",
            "resolution_status": "STILL_TROUBLESHOOTING",
            "ticket_created": False,
            "ticket_id": None,
            "reply": "Let's try one more troubleshooting step.",
        }

    # ── BRANCH B: Initial / Clarification ─────────────────────────────
    contextualized_query = session_mgr.get_contextualized_query(session_id, clean_msg)
    classification = await classify_issue(contextualized_query)
    followup: FollowUpDecision = await evaluate_sufficiency(
        clean_msg,
        category=classification.category,
        contextualized_query=contextualized_query,
    )

    if followup.needs_followup and followup.question:
        session_mgr.add_message(session_id, "user", clean_msg, category=classification.category)
        session_mgr.add_message(
            session_id,
            "assistant",
            followup.question,
            category=classification.category,
            needs_followup=True,
        )
        return {
            "turn_type": "FOLLOWUP_QUESTION",
            "category": classification.category,
            "needs_followup": True,
            "ticket_created": False,
            "reply": followup.question,
        }

    # Grounded generation
    retriever = get_retriever()
    chunks, is_relevant, top_sim = retriever.retrieve_with_relevance_guard(
        contextualized_query,
        category=classification.category,
    )
    rag_context = build_rag_context(chunks)
    reply = await generate_response(contextualized_query, rag_context=rag_context)

    session_mgr.add_message(session_id, "user", clean_msg, category=classification.category)
    session_mgr.add_message(
        session_id,
        "assistant",
        reply,
        category=classification.category,
        needs_followup=False,
        resolution_status="STILL_TROUBLESHOOTING",
    )
    session_mgr.record_troubleshooting_provided(
        session_id,
        classification.category,
        clean_msg,
        guidance=reply,
    )

    return {
        "turn_type": "TROUBLESHOOTING_RESPONSE",
        "category": classification.category,
        "needs_followup": False,
        "ticket_created": False,
        "sources": [c.source for c in chunks],
        "reply": reply,
    }


async def run_escalation_integration():
    print(f"\n{THICK_DIVIDER}")
    print("  AI IT Support Agent — Multi-Turn Escalation & Attempt Extraction Test")
    print(f"{THICK_DIVIDER}\n")

    ticket_store = LocalTicketStore(TICKETS_DIR)

    # ═════════════════════════════════════════════════════════════════
    # SCENARIO 1: Escalation Path (All 4 Confirmed Actions Logged)
    # ═════════════════════════════════════════════════════════════════
    print(f"{'━'*78}")
    print("  SCENARIO 1: Full Escalation Path -> Support Ticket with 4 Confirmed Attempts")
    print(f"{'━'*78}")

    session_mgr = SessionManager()
    s1 = f"session_esc_test_{int(time.time())}"

    # Turn 1: Vague query
    print(f"\n{DIVIDER}\n  Turn 1: User: \"My VPN isn't working.\"\n{DIVIDER}")
    t1 = await process_escalation_turn(session_mgr, ticket_store, s1, "My VPN isn't working.")
    p1 = t1.get("needs_followup") is True
    print(f"  Follow-up Question: \"{t1['reply']}\" | Status: {'✅ PASS' if p1 else '❌ FAIL'}")

    # Turn 2: Clarification
    print(f"\n{DIVIDER}\n  Turn 2: User: \"Authentication error.\"\n{DIVIDER}")
    t2 = await process_escalation_turn(session_mgr, ticket_store, s1, "Authentication error.")
    p2 = t2.get("needs_followup") is False and len(t2.get("sources", [])) > 0
    print(f"  Grounded Troubleshooting Received (Sources: {t2.get('sources')}) | Status: {'✅ PASS' if p2 else '❌ FAIL'}")

    # Turn 3: 1st failed attempt
    print(f"\n{DIVIDER}\n  Turn 3: User: \"I checked credentials and restarted the VPN client but it still says authentication failed.\"\n{DIVIDER}")
    t3 = await process_escalation_turn(session_mgr, ticket_store, s1, "I checked credentials and restarted the VPN client but it still says authentication failed.")
    p3 = t3.get("resolution_status") == "STILL_TROUBLESHOOTING" and t3.get("ticket_created") is False
    print(f"  Status: {t3.get('resolution_status')} | Ticket Created: {t3.get('ticket_created')} | Status: {'✅ PASS' if p3 else '❌ FAIL'}")

    # Turn 4: Exhaustive failure -> ESCALATION_RECOMMENDED + All 4 Attempts Logged
    print(f"\n{DIVIDER}\n  Turn 4: User: \"I checked credentials, verified MFA, restarted the client, and reinstalled it. It still fails. I need IT support.\"\n{DIVIDER}")
    t4 = await process_escalation_turn(session_mgr, ticket_store, s1, "I checked credentials, verified MFA, restarted the client, and reinstalled it. It still fails. I need IT support.")

    expected_attempts = [
        "Checked account credentials",
        "Restarted VPN client",
        "Verified MFA / 2FA",
        "Reinstalled VPN client",
    ]
    attempts_matched = set(t4.get("attempts", [])) == set(expected_attempts) and len(t4.get("attempts", [])) == 4

    p4 = (
        t4.get("resolution_status") == "ESCALATION_RECOMMENDED"
        and t4.get("ticket_created") is True
        and bool(t4.get("ticket_id"))
        and t4.get("priority") == "HIGH"
        and attempts_matched
    )
    print(f"  Resolution Status : {t4.get('resolution_status')}")
    print(f"  Ticket Created    : {t4.get('ticket_created')}")
    print(f"  Ticket ID         : {t4.get('ticket_id')}")
    print(f"  Priority          : {t4.get('priority')}")
    print(f"  Attempts Logged   : {t4.get('attempts')}")
    print(f"  Attempts Matched  : {attempts_matched} (Count: {len(t4.get('attempts', []))}/4)")
    print(f"  AI Summary        : \"{t4.get('summary')}\"")
    print(f"  Status            : {'✅ PASS' if p4 else '❌ FAIL'}")

    # Turn 5: Duplicate ticket check
    print(f"\n{DIVIDER}\n  Turn 5: User: \"I still need IT help with this.\"\n{DIVIDER}")
    t5 = await process_escalation_turn(session_mgr, ticket_store, s1, "I still need IT help with this.")
    p5 = t5.get("ticket_id") == t4.get("ticket_id") and t5.get("ticket_created") is False
    print(f"  Duplicate Prevented: {p5} (Returned Existing ID: {t5.get('ticket_id')}) | Status: {'✅ PASS' if p5 else '❌ FAIL'}")

    # ═════════════════════════════════════════════════════════════════
    # SCENARIO 2: Successful Resolution (No Ticket Created)
    # ═════════════════════════════════════════════════════════════════
    print(f"\n{'━'*78}")
    print("  SCENARIO 2: Successful Resolution -> No Ticket Created")
    print(f"{'━'*78}")

    session_mgr_res = SessionManager()
    s2 = f"session_res_test_{int(time.time())}"

    await process_escalation_turn(session_mgr_res, ticket_store, s2, "My VPN isn't working.")
    await process_escalation_turn(session_mgr_res, ticket_store, s2, "Authentication error.")

    print(f"\n{DIVIDER}\n  Turn 3: User: \"I restarted the client and now it works.\"\n{DIVIDER}")
    t2_3 = await process_escalation_turn(session_mgr_res, ticket_store, s2, "I restarted the client and now it works.")
    p2_3 = t2_3.get("resolution_status") == "RESOLVED" and t2_3.get("ticket_created") is False
    print(f"  Resolution Status : {t2_3.get('resolution_status')}")
    print(f"  Ticket Created    : {t2_3.get('ticket_created')} (Expected: False)")
    print(f"  Status            : {'✅ PASS' if p2_3 else '❌ FAIL'}")

    # ═════════════════════════════════════════════════════════════════
    # SCENARIO 3: Direct VPN Troubleshooting -> Immediate Escalation
    # ═════════════════════════════════════════════════════════════════
    print(f"\n{'━'*78}")
    print("  SCENARIO 3: Direct VPN Troubleshooting -> Immediate Escalation on Feedback")
    print(f"{'━'*78}")

    session_mgr_dir = SessionManager()
    s3 = f"session_direct_esc_{int(time.time())}"

    # Turn 1: Direct detailed query
    print(f"\n{DIVIDER}\n  Turn 1: User: \"I can't connect to my VPN and I'm getting an authentication error.\"\n{DIVIDER}")
    t3_1 = await process_escalation_turn(
        session_mgr_dir,
        ticket_store,
        s3,
        "I can't connect to my VPN and I'm getting an authentication error.",
    )
    p3_1 = t3_1.get("turn_type") == "TROUBLESHOOTING_RESPONSE" and t3_1.get("ticket_created") is False
    print(f"  Turn Type         : {t3_1.get('turn_type')} (Expected: TROUBLESHOOTING_RESPONSE)")
    print(f"  Sources Retrieved : {t3_1.get('sources')}")
    print(f"  Status            : {'✅ PASS' if p3_1 else '❌ FAIL'}")

    # Turn 2: Feedback with 4 actions + "I need IT support"
    print(f"\n{DIVIDER}\n  Turn 2: User: \"I checked my credentials, verified MFA, restarted the VPN client, reinstalled it, and it still doesn't work. I need IT support.\"\n{DIVIDER}")
    t3_2 = await process_escalation_turn(
        session_mgr_dir,
        ticket_store,
        s3,
        "I checked my credentials, verified MFA, restarted the VPN client, reinstalled it, and it still doesn't work. I need IT support.",
    )
    p3_2 = (
        t3_2.get("turn_type") == "ESCALATION_TICKET"
        and t3_2.get("resolution_status") == "ESCALATION_RECOMMENDED"
        and t3_2.get("ticket_created") is True
        and bool(t3_2.get("ticket_id"))
        and t3_2.get("priority") == "HIGH"
        and "sources" not in t3_2  # RAG was NOT called
    )
    print(f"  Turn Type         : {t3_2.get('turn_type')} (Expected: ESCALATION_TICKET)")
    print(f"  Resolution Status : {t3_2.get('resolution_status')} (Expected: ESCALATION_RECOMMENDED)")
    print(f"  Ticket Created    : {t3_2.get('ticket_created')} (Expected: True)")
    print(f"  Ticket ID         : {t3_2.get('ticket_id')}")
    print(f"  Priority          : {t3_2.get('priority')} (Expected: HIGH)")
    print(f"  Attempts Logged   : {t3_2.get('attempts')}")
    print(f"  RAG Bypassed      : {'sources' not in t3_2} (Expected: True)")
    print(f"  Status            : {'✅ PASS' if p3_2 else '❌ FAIL'}")

    # Turn 3: Duplicate protection check
    print(f"\n{DIVIDER}\n  Turn 3: User: \"I still need IT support.\"\n{DIVIDER}")
    t3_3 = await process_escalation_turn(session_mgr_dir, ticket_store, s3, "I still need IT support.")
    p3_3 = t3_3.get("ticket_id") == t3_2.get("ticket_id") and t3_3.get("ticket_created") is False and t3_3.get("is_duplicate") is True
    print(f"  Duplicate Prevented: {p3_3} (Returned Existing ID: {t3_3.get('ticket_id')}) | Status: {'✅ PASS' if p3_3 else '❌ FAIL'}")

    all_ok = p1 and p2 and p3 and p4 and p5 and p2_3 and p3_1 and p3_2 and p3_3
    print(f"\n{THICK_DIVIDER}")
    if all_ok:
        print("  ✅ All Multi-Turn Escalation & Attempt Extraction Tests PASSED!")
    else:
        print("  ❌ Some escalation tests failed.")
    print(f"{THICK_DIVIDER}\n")
    return all_ok


if __name__ == "__main__":
    success = asyncio.run(run_escalation_integration())
    sys.exit(0 if success else 1)
