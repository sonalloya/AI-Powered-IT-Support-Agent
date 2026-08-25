"""
backend/agent/test_ticket.py
============================
Validation test script for Phase 4E & 5A Support Ticket Generation & Attempt Extraction.

Tests:
 1. Sequential Ticket ID Generation (IT-YYYY-000001)
 2. SupportTicket Data Model & JSON File Persistence
 3. Ticket Retrieval (get_ticket)
 4. Ticket Listing (list_tickets)
 5. Deterministic Priority Logic (HIGH, MEDIUM, LOW)
 6. Duplicate Ticket Prevention via Session State
 7. Credential & Secret Redaction
 8. Confirmed Troubleshooting Attempt Extraction (Phase 5A Tests):
    - Multiple confirmed actions
    - Single confirmed action
    - No confirmed action (empty list)
    - Recommended but not completed (negation filtering)
    - Duplicate actions deduplicated
    - Mixed confirmed and unconfirmed actions

Usage
-----
    python -m backend.agent.test_ticket
    # or
    python backend/agent/test_ticket.py
"""

import datetime
import shutil
import sys
import tempfile
from pathlib import Path

# ── Ensure project root is on sys.path ────────────────────────────────────────
_THIS_FILE = Path(__file__).resolve()
_PROJECT_ROOT = _THIS_FILE.parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from backend.agent.ticket import (
    SupportTicket,
    determine_priority,
    generate_ticket_id,
    redact_sensitive_info,
)
from backend.agent.ticket_store import LocalTicketStore
from backend.agent.session import SessionManager, extract_confirmed_actions

DIVIDER = "─" * 78
THICK_DIVIDER = "═" * 78


def test_ticket_id_generation(temp_dir: Path):
    print(f"\n{DIVIDER}")
    print("  TEST 1: Sequential Ticket ID Generation")
    print(f"{DIVIDER}")

    id1 = generate_ticket_id(temp_dir)
    print(f"  Generated ID 1: {id1}")

    (temp_dir / f"{id1}.json").write_text("{}", encoding="utf-8")

    id2 = generate_ticket_id(temp_dir)
    print(f"  Generated ID 2: {id2}")

    current_year = datetime.datetime.utcnow().year
    expected_id1 = f"IT-{current_year}-000001"
    expected_id2 = f"IT-{current_year}-000002"

    passed = (id1 == expected_id1) and (id2 == expected_id2)
    print(f"  Status: {'✅ PASS' if passed else '❌ FAIL'}")
    return passed


def test_ticket_creation_and_storage(temp_dir: Path):
    print(f"\n{DIVIDER}")
    print("  TEST 2: Ticket Creation & Local File Storage")
    print(f"{DIVIDER}")

    store = LocalTicketStore(temp_dir)
    ticket_id = f"IT-{datetime.datetime.utcnow().year}-000099"

    ticket = SupportTicket(
        ticket_id=ticket_id,
        category="VPN",
        priority="HIGH",
        title="VPN Authentication Error",
        description="User cannot connect to corporate VPN.",
        troubleshooting_attempts=["Restarted VPN client", "Verified MFA / 2FA"],
        resolution_status="ESCALATION_RECOMMENDED",
        escalation_reason="Authentication failed persistently.",
        conversation_summary="User tried restarting client and MFA without resolution.",
        status="OPEN",
        created_at=datetime.datetime.utcnow().isoformat() + "Z",
    )

    store.create_ticket(ticket)
    saved_file = temp_dir / f"{ticket_id}.json"
    file_exists = saved_file.exists()

    print(f"  Saved File Exists: {file_exists} ({saved_file.name})")

    retrieved = store.get_ticket(ticket_id)
    retrieved_ok = (
        retrieved is not None
        and retrieved.ticket_id == ticket_id
        and retrieved.priority == "HIGH"
        and retrieved.status == "OPEN"
    )

    print(f"  Retrieved Ticket ID: {retrieved.ticket_id if retrieved else 'None'}")
    print(f"  Retrieved Priority: {retrieved.priority if retrieved else 'None'}")

    passed = file_exists and retrieved_ok
    print(f"  Status: {'✅ PASS' if passed else '❌ FAIL'}")
    return passed


def test_ticket_listing(temp_dir: Path):
    print(f"\n{DIVIDER}")
    print("  TEST 3: Ticket Listing (list_tickets)")
    print(f"{DIVIDER}")

    store = LocalTicketStore(temp_dir)
    tickets = store.list_tickets()

    print(f"  Found {len(tickets)} tickets in store.")
    for t in tickets:
        print(f"    • {t.ticket_id} | {t.category} | Priority: {t.priority} | Status: {t.status}")

    passed = len(tickets) >= 1
    print(f"  Status: {'✅ PASS' if passed else '❌ FAIL'}")
    return passed


def test_priority_logic():
    print(f"\n{DIVIDER}")
    print("  TEST 4: Deterministic Priority Determination")
    print(f"{DIVIDER}")

    cases = [
        ("VPN", "Cannot connect after multiple tries", ["Restarted client"], "HIGH"),
        ("Network", "Wi-Fi is completely down and no internet", ["Checked cable"], "HIGH"),
        ("Outlook", "Outlook crashes on start", ["Safe mode"], "MEDIUM"),
        ("Software Installation", "Need approval to install Python", [], "MEDIUM"),
        ("Access", "General shared drive question", [], "MEDIUM"),
        ("Other", "General query", [], "LOW"),
    ]

    all_passed = True
    for cat, feedback, attempts, expected_prio in cases:
        prio = determine_priority(cat, user_feedback=feedback, attempts=attempts)
        match = prio == expected_prio
        if not match:
            all_passed = False
        print(f"  Category: {cat:<22} -> Priority: {prio:<6} (Expected: {expected_prio}) [{'OK' if match else 'FAIL'}]")

    print(f"  Status: {'✅ PASS' if all_passed else '❌ FAIL'}")
    return all_passed


def test_duplicate_protection():
    print(f"\n{DIVIDER}")
    print("  TEST 5: Duplicate Ticket Prevention via Session State")
    print(f"{DIVIDER}")

    session_mgr = SessionManager()
    session_id = "test_dup_session_01"

    act1 = session_mgr.get_active_ticket_id(session_id)
    print(f"  Initial Active Ticket: {act1} (Expected: None)")

    session_mgr.set_active_ticket_id(session_id, "IT-2026-000001")
    act2 = session_mgr.get_active_ticket_id(session_id)
    print(f"  Active Ticket after set: {act2} (Expected: IT-2026-000001)")

    passed = act1 is None and act2 == "IT-2026-000001"
    print(f"  Status: {'✅ PASS' if passed else '❌ FAIL'}")
    return passed


def test_secret_redaction():
    print(f"\n{DIVIDER}")
    print("  TEST 6: Sensitive Credential Redaction")
    print(f"{DIVIDER}")

    raw_text = "User entered password: MySecretPass123! and api_key: abcd1234efgh5678ijkl to authenticate."
    redacted = redact_sensitive_info(raw_text)
    print(f"  Original: \"{raw_text}\"")
    print(f"  Redacted: \"{redacted}\"")

    passed = "MySecretPass123!" not in redacted and "[REDACTED]" in redacted
    print(f"  Status: {'✅ PASS' if passed else '❌ FAIL'}")
    return passed


def test_confirmed_action_extraction():
    print(f"\n{DIVIDER}")
    print("  TEST 7: Confirmed Troubleshooting Attempt Extraction (Phase 5A)")
    print(f"{DIVIDER}")

    extraction_tests = [
        {
            "id": "5A.1 - Multiple Confirmed Actions",
            "input": "I checked credentials, verified MFA, restarted the client, and reinstalled it.",
            "category": "VPN",
            "expected": [
                "Checked account credentials",
                "Verified MFA / 2FA",
                "Restarted VPN client",
                "Reinstalled VPN client",
            ],
        },
        {
            "id": "5A.2 - Single Confirmed Action",
            "input": "I restarted the VPN client.",
            "category": "VPN",
            "expected": [
                "Restarted VPN client",
            ],
        },
        {
            "id": "5A.3 - No Confirmed Action",
            "input": "My VPN still doesn't work.",
            "category": "VPN",
            "expected": [],
        },
        {
            "id": "5A.4 - Recommended but Not Completed",
            "input": "The agent told me to restart the VPN, but I haven't done it yet.",
            "category": "VPN",
            "expected": [],
        },
        {
            "id": "5A.5 - Duplicate Action in Session",
            "history": [
                {"role": "user", "content": "I restarted the VPN client."},
                {"role": "assistant", "content": "Did that help?"},
                {"role": "user", "content": "I restarted the VPN client again and it still fails."},
            ],
            "category": "VPN",
            "expected": [
                "Restarted VPN client",
            ],
        },
        {
            "id": "5A.6 - Mixed Confirmed and Unconfirmed Actions",
            "input": "I checked my credentials and restarted the client. I haven't reinstalled it yet.",
            "category": "VPN",
            "expected": [
                "Checked account credentials",
                "Restarted VPN client",
            ],
        },
    ]

    all_passed = True
    session_mgr = SessionManager()

    for tc in extraction_tests:
        print(f"\n  Case {tc['id']}:")
        if "history" in tc:
            s_id = f"test_session_{tc['id']}"
            for turn in tc["history"]:
                session_mgr.add_message(s_id, turn["role"], turn["content"], category=tc["category"])
            extracted = session_mgr.extract_attempted_steps(s_id)
        else:
            print(f"    Input    : \"{tc['input']}\"")
            extracted = extract_confirmed_actions(tc["input"], category=tc["category"])

        print(f"    Extracted: {extracted}")
        print(f"    Expected : {tc['expected']}")

        matched = extracted == tc["expected"]
        if not matched:
            all_passed = False
        print(f"    Result   : {'✅ PASS' if matched else '❌ FAIL'}")

    print(f"\n  Extraction Suite Status: {'✅ PASS' if all_passed else '❌ FAIL'}")
    return all_passed


def run_all_ticket_tests():
    print(f"\n{THICK_DIVIDER}")
    print("  AI IT Support Agent — Support Ticket & Extraction Unit Tests (Phase 5A)")
    print(f"{THICK_DIVIDER}")

    temp_dir = Path(tempfile.mkdtemp(prefix="test_tickets_"))
    try:
        r1 = test_ticket_id_generation(temp_dir)
        r2 = test_ticket_creation_and_storage(temp_dir)
        r3 = test_ticket_listing(temp_dir)
        r4 = test_priority_logic()
        r5 = test_duplicate_protection()
        r6 = test_secret_redaction()
        r7 = test_confirmed_action_extraction()

        all_ok = all([r1, r2, r3, r4, r5, r6, r7])
        print(f"\n{THICK_DIVIDER}")
        if all_ok:
            print("  ✅ All Phase 5A Ticket & Extraction Unit Tests PASSED successfully!")
        else:
            print("  ❌ Some ticket unit tests failed.")
        print(f"{THICK_DIVIDER}\n")
        return all_ok
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


if __name__ == "__main__":
    success = run_all_ticket_tests()
    sys.exit(0 if success else 1)
