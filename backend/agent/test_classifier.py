"""
backend/agent/test_classifier.py
================================
Validation test script for Phase 4A IT Issue Classifier.

Tests the 8 mandatory test cases using Granite 3.2 2B:
1. VPN
2. Password
3. Network
4. Outlook
5. Software Installation
6. Access
7. Common IT Errors
8. Unknown

Usage
-----
    python -m backend.agent.test_classifier
    # or
    python backend/agent/test_classifier.py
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

from backend.agent.classifier import classify_issue, IssueClassification

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("test_classifier")

# ── Visual formatting ─────────────────────────────────────────────────────────
DIVIDER = "─" * 78
THICK_DIVIDER = "═" * 78

TEST_CASES = [
    {
        "id": "1",
        "query": "I can't connect to my VPN and I'm getting an authentication error.",
        "expected": "VPN",
    },
    {
        "id": "2",
        "query": "I forgot my company password.",
        "expected": "Password",
    },
    {
        "id": "3",
        "query": "My Wi-Fi keeps disconnecting.",
        "expected": "Network",
    },
    {
        "id": "4",
        "query": "Outlook crashes every time I open it.",
        "expected": "Outlook",
    },
    {
        "id": "5",
        "query": "I need to install Python on my company laptop.",
        "expected": "Software Installation",
    },
    {
        "id": "6",
        "query": "I cannot access the shared company folder.",
        "expected": "Access",
    },
    {
        "id": "7",
        "query": "I am getting an authentication failed error.",
        "expected": "Common IT Errors",
    },
    {
        "id": "8",
        "query": "What is the history of the internet?",
        "expected": "Unknown",
    },
]


async def run_classifier_tests():
    print(f"\n{THICK_DIVIDER}")
    print("  AI IT Support Agent — Phase 4A: IT Issue Classification Test")
    print("  Model: Granite 3.2 2B (via Ollama)")
    print(f"{THICK_DIVIDER}\n")

    passed_count = 0
    total_count = len(TEST_CASES)

    for tc in TEST_CASES:
        print(f"\n{DIVIDER}")
        print(f"  Test Case {tc['id']}: \"{tc['query']}\"")
        print(f"{DIVIDER}")

        t0 = time.perf_counter()
        result: IssueClassification = await classify_issue(tc["query"])
        elapsed = time.perf_counter() - t0

        is_pass = result.category.lower() == tc["expected"].lower()
        if is_pass:
            passed_count += 1
            status_str = "✅ PASS"
        else:
            status_str = "❌ FAIL"

        print(f"  Expected Category  : {tc['expected']}")
        print(f"  Predicted Category : {result.category}")
        print(f"  Confidence Score   : {result.confidence:.2f}")
        print(f"  Reason             : {result.reason}")
        print(f"  Inference Time     : {elapsed:.2f}s")
        print(f"  Status             : {status_str}")

    print(f"\n{THICK_DIVIDER}")
    print(f"  Summary: {passed_count}/{total_count} tests passed ({(passed_count/total_count)*100:.1f}%)")
    if passed_count == total_count:
        print("  ✅ All Phase 4A classification tests passed successfully!")
    else:
        print("  ⚠️ Some classification test cases differed from expected categories.")
    print(f"{THICK_DIVIDER}\n")

    return passed_count == total_count


if __name__ == "__main__":
    success = asyncio.run(run_classifier_tests())
    sys.exit(0 if success else 1)
