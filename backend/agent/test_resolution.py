"""
backend/agent/test_resolution.py
================================
Validation test script for Phase 4D Resolution Detection & Escalation Logic.

Tests 8 mandatory evaluation cases:
 1. "It works now, thanks!"                                                                        -> RESOLVED
 2. "I can connect to the VPN now."                                                                -> RESOLVED
 3. "I restarted the VPN but it still doesn't connect."                                            -> STILL_TROUBLESHOOTING
 4. "I tried the first two steps but the problem is still there."                                  -> STILL_TROUBLESHOOTING
 5. "I tried all the troubleshooting steps and it still says authentication failed."               -> ESCALATION_RECOMMENDED
 6. "I checked my credentials, restarted the client, verified MFA, reinstalled the VPN client..." -> ESCALATION_RECOMMENDED
 7. "I haven't tried the steps yet."                                                               -> STILL_TROUBLESHOOTING
 8. "Nothing worked and I need IT support."                                                        -> ESCALATION_RECOMMENDED

Usage
-----
    python -m backend.agent.test_resolution
    # or
    python backend/agent/test_resolution.py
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

from backend.agent.resolution import evaluate_resolution, ResolutionDecision

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("test_resolution")

# ── Visual formatting ─────────────────────────────────────────────────────────
DIVIDER = "─" * 78
THICK_DIVIDER = "═" * 78

TEST_CASES = [
    {
        "id": "1",
        "feedback": "It works now, thanks!",
        "expected": "RESOLVED",
        "category": "VPN",
    },
    {
        "id": "2",
        "feedback": "I can connect to the VPN now.",
        "expected": "RESOLVED",
        "category": "VPN",
    },
    {
        "id": "3",
        "feedback": "I restarted the VPN but it still doesn't connect.",
        "expected": "STILL_TROUBLESHOOTING",
        "category": "VPN",
    },
    {
        "id": "4",
        "feedback": "I tried the first two steps but the problem is still there.",
        "expected": "STILL_TROUBLESHOOTING",
        "category": "Network",
    },
    {
        "id": "5",
        "feedback": "I tried all the troubleshooting steps and it still says authentication failed.",
        "expected": "ESCALATION_RECOMMENDED",
        "category": "VPN",
    },
    {
        "id": "6",
        "feedback": "I checked my credentials, restarted the client, verified MFA, reinstalled the VPN client, and it still fails.",
        "expected": "ESCALATION_RECOMMENDED",
        "category": "VPN",
    },
    {
        "id": "7",
        "feedback": "I haven't tried the steps yet.",
        "expected": "STILL_TROUBLESHOOTING",
        "category": "Outlook",
    },
    {
        "id": "8",
        "feedback": "Nothing worked and I need IT support.",
        "expected": "ESCALATION_RECOMMENDED",
        "category": "Access",
    },
]


async def run_resolution_tests():
    print(f"\n{THICK_DIVIDER}")
    print("  AI IT Support Agent — Phase 4D: Resolution Detection & Escalation Test")
    print("  Model: Granite 3.2 2B (temperature=0.0, num_predict=150)")
    print(f"{THICK_DIVIDER}\n")

    passed_count = 0
    total_count = len(TEST_CASES)

    for tc in TEST_CASES:
        print(f"\n{DIVIDER}")
        print(f"  Test Case {tc['id']}: \"{tc['feedback']}\"")
        print(f"{DIVIDER}")

        t0 = time.perf_counter()
        decision: ResolutionDecision = await evaluate_resolution(
            user_feedback=tc["feedback"],
            category=tc["category"],
            original_issue="General troubleshooting request",
            troubleshooting_cycles=1,
        )
        elapsed = time.perf_counter() - t0

        is_pass = decision.status == tc["expected"]
        if is_pass:
            passed_count += 1
            status_str = "✅ PASS"
        else:
            status_str = "❌ FAIL"

        print(f"  Expected Status   : {tc['expected']}")
        print(f"  Predicted Status  : {decision.status}")
        print(f"  Confidence Score  : {decision.confidence:.2f}")
        print(f"  Reason            : {decision.reason}")
        if decision.escalation_reason:
            print(f"  Escalation Reason : {decision.escalation_reason}")
        print(f"  Inference Time    : {elapsed:.2f}s")
        print(f"  Status            : {status_str}")

    print(f"\n{THICK_DIVIDER}")
    print(f"  Summary: {passed_count}/{total_count} tests passed ({(passed_count/total_count)*100:.1f}%)")
    if passed_count == total_count:
        print("  ✅ All Phase 4D resolution & escalation tests passed successfully!")
    else:
        print("  ⚠️ Some resolution test cases differed from expectations.")
    print(f"{THICK_DIVIDER}\n")

    return passed_count == total_count


if __name__ == "__main__":
    success = asyncio.run(run_resolution_tests())
    sys.exit(0 if success else 1)
