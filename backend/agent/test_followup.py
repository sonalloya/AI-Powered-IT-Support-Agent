"""
backend/agent/test_followup.py
==============================
Validation test script for Phase 4C Information Sufficiency & Follow-Up Module.

Tests 10 mandatory evaluation cases:
 1. "My VPN isn't working."                                         -> needs_followup = True
 2. "I can't connect to my VPN and I'm getting an auth error."     -> needs_followup = False
 3. "My Wi-Fi isn't working."                                       -> needs_followup = True
 4. "My Wi-Fi keeps disconnecting every few minutes."               -> needs_followup = False
 5. "Outlook is not working."                                       -> needs_followup = True
 6. "Outlook crashes every time I open it."                         -> needs_followup = False
 7. "I forgot my company password."                                 -> needs_followup = False
 8. "I can't access something."                                     -> needs_followup = True
 9. "I cannot access the shared company folder."                    -> needs_followup = False
10. "I am getting an error."                                        -> needs_followup = True

Usage
-----
    python -m backend.agent.test_followup
    # or
    python backend/agent/test_followup.py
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

from backend.agent.classifier import classify_issue
from backend.agent.followup import evaluate_sufficiency, FollowUpDecision

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("test_followup")

# ── Visual formatting ─────────────────────────────────────────────────────────
DIVIDER = "─" * 78
THICK_DIVIDER = "═" * 78

TEST_CASES = [
    {
        "id": "1",
        "query": "My VPN isn't working.",
        "expected_category": "VPN",
        "expected_needs_followup": True,
    },
    {
        "id": "2",
        "query": "I can't connect to my VPN and I'm getting an authentication error.",
        "expected_category": "VPN",
        "expected_needs_followup": False,
    },
    {
        "id": "3",
        "query": "My Wi-Fi isn't working.",
        "expected_category": "Network",
        "expected_needs_followup": True,
    },
    {
        "id": "4",
        "query": "My Wi-Fi keeps disconnecting every few minutes.",
        "expected_category": "Network",
        "expected_needs_followup": False,
    },
    {
        "id": "5",
        "query": "Outlook is not working.",
        "expected_category": "Outlook",
        "expected_needs_followup": True,
    },
    {
        "id": "6",
        "query": "Outlook crashes every time I open it.",
        "expected_category": "Outlook",
        "expected_needs_followup": False,
    },
    {
        "id": "7",
        "query": "I forgot my company password.",
        "expected_category": "Password",
        "expected_needs_followup": False,
    },
    {
        "id": "8",
        "query": "I can't access something.",
        "expected_category": "Access",
        "expected_needs_followup": True,
    },
    {
        "id": "9",
        "query": "I cannot access the shared company folder.",
        "expected_category": "Access",
        "expected_needs_followup": False,
    },
    {
        "id": "10",
        "query": "I am getting an error.",
        "expected_category": "Common IT Errors",
        "expected_needs_followup": True,
    },
]


async def run_followup_tests():
    print(f"\n{THICK_DIVIDER}")
    print("  AI IT Support Agent — Phase 4C: Follow-Up & Sufficiency Test")
    print("  Model: Granite 3.2 2B (temperature=0.0, num_predict=120)")
    print(f"{THICK_DIVIDER}\n")

    passed_count = 0
    total_count = len(TEST_CASES)

    for tc in TEST_CASES:
        print(f"\n{DIVIDER}")
        print(f"  Test Case {tc['id']}: \"{tc['query']}\"")
        print(f"{DIVIDER}")

        t0 = time.perf_counter()
        # 1. Classify
        classification = await classify_issue(tc["query"])
        # 2. Evaluate sufficiency
        decision: FollowUpDecision = await evaluate_sufficiency(
            tc["query"],
            category=classification.category,
        )
        elapsed = time.perf_counter() - t0

        decision_match = decision.needs_followup == tc["expected_needs_followup"]

        # Validate that if follow-up is needed, exactly ONE question is provided
        single_question_valid = True
        if decision.needs_followup:
            single_question_valid = bool(decision.question and decision.question.strip())

        is_pass = decision_match and single_question_valid
        if is_pass:
            passed_count += 1
            status_str = "✅ PASS"
        else:
            status_str = "❌ FAIL"

        print(f"  Classified Category     : {classification.category} (Conf: {classification.confidence:.2f})")
        print(f"  Needs Follow-Up         : {decision.needs_followup} (Expected: {tc['expected_needs_followup']})")
        if decision.needs_followup:
            print(f"  Follow-Up Question      : \"{decision.question}\"")
        print(f"  Reason                  : {decision.reason}")
        print(f"  Inference Time          : {elapsed:.2f}s")
        print(f"  Status                  : {status_str}")

    print(f"\n{THICK_DIVIDER}")
    print(f"  Summary: {passed_count}/{total_count} tests passed ({(passed_count/total_count)*100:.1f}%)")
    if passed_count == total_count:
        print("  ✅ All Phase 4C follow-up & sufficiency tests passed successfully!")
    else:
        print("  ⚠️ Some follow-up test cases differed from expectations.")
    print(f"{THICK_DIVIDER}\n")

    return passed_count == total_count


if __name__ == "__main__":
    success = asyncio.run(run_followup_tests())
    sys.exit(0 if success else 1)
