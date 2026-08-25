"""
backend/agent/run_all_tests.py
==============================
Unified test runner to execute the complete validation test suite (Phases 1–6).

Executes each test module in subprocess isolation and prints a summary dashboard.

Usage:
    python -m backend.agent.run_all_tests
"""

import os
import sys
import subprocess
from pathlib import Path

# ── Ensure project root is in sys.path ────────────────────────────────────────
_THIS_FILE = Path(__file__).resolve()
_PROJECT_ROOT = _THIS_FILE.parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

# List of all test modules inside backend.agent
TEST_MODULES = [
    "backend.agent.test_ticket",
    "backend.agent.test_dashboard",
    "backend.agent.test_classifier",
    "backend.agent.test_followup",
    "backend.agent.test_resolution",
    "backend.agent.test_integration",
    "backend.agent.test_followup_integration",
    "backend.agent.test_resolution_integration",
    "backend.agent.test_escalation_integration",
    "backend.agent.test_security",
    "backend.agent.test_reliability",
    "backend.agent.test_vague_it",
]

THICK_DIVIDER = "═" * 78
DIVIDER = "─" * 78


def run_all_tests():
    print(f"\n{THICK_DIVIDER}")
    print("  AI IT SUPPORT AGENT — UNIFIED SYSTEM TESTING & REGRESSION RUNNER")
    print(f"{THICK_DIVIDER}\n")

    results = {}
    
    for module in TEST_MODULES:
        print(f"Running module: {module}...")
        try:
            # Run the test file as a python module
            res = subprocess.run(
                [sys.executable, "-m", module],
                capture_output=True,
                text=True,
                check=False
            )
            
            success = res.returncode == 0
            results[module] = {
                "success": success,
                "stdout": res.stdout,
                "stderr": res.stderr,
                "code": res.returncode
            }
            
            status_symbol = "✅ SUCCESS" if success else "❌ FAILED"
            print(f"  Result: {status_symbol} (exit code: {res.returncode})")
            
        except Exception as err:
            print(f"  Result: 💥 ERROR ({str(err)})")
            results[module] = {
                "success": False,
                "stdout": "",
                "stderr": str(err),
                "code": -1
            }
        print(DIVIDER)

    # Output Summary Dashboard
    print(f"\n{THICK_DIVIDER}")
    print("  TESTING SUITE SUMMARY DASHBOARD")
    print(f"{THICK_DIVIDER}")
    
    passed_cnt = 0
    failed_cnt = 0
    
    for module, res in results.items():
        name = module.split(".")[-1]
        status = "PASS" if res["success"] else "FAIL"
        color_symbol = "✅" if res["success"] else "❌"
        print(f"  {color_symbol}  {name:<30} : {status}")
        
        if res["success"]:
            passed_cnt += 1
        else:
            failed_cnt += 1
            
    print(f"{DIVIDER}")
    print(f"  TOTAL MODULES RUN : {len(TEST_MODULES)}")
    print(f"  PASSED            : {passed_cnt}")
    print(f"  FAILED            : {failed_cnt}")
    print(f"  SKIPPED           : 0")
    print(f"{THICK_DIVIDER}\n")
    
    return failed_cnt == 0


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
