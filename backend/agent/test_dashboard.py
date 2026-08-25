"""
backend/agent/test_dashboard.py
==============================
Unit validation tests for Phase 6A & 6C Dashboard Analytics Service.

Tests:
  1. Empty Ticket Store returns clean default counts.
  2. get_dashboard_stats returns correct deterministic counts grouped by priority, category, and status.
  3. get_recent_tickets correctly bounds limits, returns dictionary schema with total_matching,
     and supports category, priority, status, and search string filtering.

Usage:
  python -m backend.agent.test_dashboard
"""

import shutil
import tempfile
import unittest
from pathlib import Path

from backend.agent.ticket import SupportTicket
from backend.agent.ticket_store import LocalTicketStore, get_ticket_store
from backend.agent.dashboard import get_dashboard_stats, get_recent_tickets

DIVIDER = "─" * 78
THICK_DIVIDER = "═" * 78


class TestDashboardAnalytics(unittest.TestCase):

    def setUp(self):
        # Create temp directory for ticket store
        self.temp_dir = Path(tempfile.mkdtemp())
        self.store = LocalTicketStore(self.temp_dir)
        # Mock the global ticket store with the temp one
        self.original_store = get_ticket_store()
        # Direct patching of the global instance reference
        import backend.agent.ticket_store as ts
        ts._global_ticket_store = self.store

    def tearDown(self):
        # Revert global store
        import backend.agent.ticket_store as ts
        ts._global_ticket_store = self.original_store
        # Clean up temp folder
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_empty_store_stats(self):
        print(f"\n{DIVIDER}")
        print("  TEST 1: Empty Ticket Store defaults")
        print(f"{DIVIDER}")

        stats = get_dashboard_stats()
        print(f"  Empty Store Stats: {stats}")

        self.assertEqual(stats["total_tickets"], 0)
        self.assertEqual(stats["open_tickets"], 0)
        self.assertEqual(stats["categories"], {})
        self.assertEqual(stats["priorities"], {"HIGH": 0, "MEDIUM": 0, "LOW": 0})
        self.assertEqual(stats["statuses"], {"OPEN": 0, "IN_PROGRESS": 0, "CLOSED": 0})

        recent = get_recent_tickets(10)
        self.assertEqual(recent["tickets"], [])
        self.assertEqual(recent["total_matching"], 0)
        print("  Status: ✅ PASS")

    def test_dashboard_stats_aggregation(self):
        print(f"\n{DIVIDER}")
        print("  TEST 2: Stats aggregation & Category/Status groups")
        print(f"{DIVIDER}")

        # Create mock tickets
        t1 = SupportTicket(
            ticket_id="IT-2026-000001",
            category="VPN",
            priority="HIGH",
            title="VPN connection failure",
            description="User cannot connect to VPN",
            troubleshooting_attempts=["Restarted client"],
            resolution_status="ESCALATION_RECOMMENDED",
            escalation_reason="MFA fails",
            conversation_summary="Failed to connect to VPN",
            status="OPEN",
            created_at="2026-08-17T12:00:00Z"
        )
        t2 = SupportTicket(
            ticket_id="IT-2026-000002",
            category="Password",
            priority="MEDIUM",
            title="Password reset lock",
            description="Forgot password",
            troubleshooting_attempts=[],
            resolution_status="RESOLVED",
            escalation_reason="",
            conversation_summary="Password unlocked",
            status="CLOSED",
            created_at="2026-08-17T12:05:00Z"
        )
        t3 = SupportTicket(
            ticket_id="IT-2026-000003",
            category="VPN",
            priority="HIGH",
            title="VPN error 800",
            description="VPN client fails",
            troubleshooting_attempts=[],
            resolution_status="ESCALATION_RECOMMENDED",
            escalation_reason="Client reinstalled but error persists",
            conversation_summary="Error persists",
            status="IN_PROGRESS",
            created_at="2026-08-17T12:10:00Z"
        )

        self.store.create_ticket(t1)
        self.store.create_ticket(t2)
        self.store.create_ticket(t3)

        stats = get_dashboard_stats()
        print(f"  Calculated Stats: {stats}")

        self.assertEqual(stats["total_tickets"], 3)
        self.assertEqual(stats["open_tickets"], 1)
        self.assertEqual(stats["in_progress_tickets"], 1)
        self.assertEqual(stats["closed_tickets"], 1)
        self.assertEqual(stats["high_priority"], 2)
        self.assertEqual(stats["medium_priority"], 1)
        self.assertEqual(stats["low_priority"], 0)

        # VPN has 2, Password has 1
        self.assertEqual(stats["categories"], {"VPN": 2, "Password": 1})
        self.assertEqual(stats["priorities"], {"HIGH": 2, "MEDIUM": 1, "LOW": 0})
        self.assertEqual(stats["statuses"], {"OPEN": 1, "IN_PROGRESS": 1, "CLOSED": 1})
        print("  Status: ✅ PASS")

    def test_recent_tickets_limits_and_sorting(self):
        print(f"\n{DIVIDER}")
        print("  TEST 3: Recent tickets limit boundaries & reverse sorting")
        print(f"{DIVIDER}")

        # Insert 5 tickets
        for i in range(1, 6):
            ticket = SupportTicket(
                ticket_id=f"IT-2026-00000{i}",
                category="Outlook" if i % 2 == 0 else "Network",
                priority="LOW" if i < 3 else "HIGH",
                title=f"Issue {i}",
                description=f"Description {i}",
                troubleshooting_attempts=[],
                resolution_status="ESCALATION_RECOMMENDED",
                escalation_reason="None",
                conversation_summary=f"Summary {i}",
                status="OPEN" if i != 5 else "CLOSED",
                created_at=f"2026-08-17T12:0{i}:00Z"
            )
            self.store.create_ticket(ticket)

        # Get limit = 2
        recent_2 = get_recent_tickets(2)
        tickets_list = recent_2["tickets"]
        print(f"  Recent tickets (limit=2): {[t['ticket_id'] for t in tickets_list]}")
        self.assertEqual(len(tickets_list), 2)
        # Should be reverse sorted by ticket_id (IT-2026-000005, then IT-2026-000004)
        self.assertEqual(tickets_list[0]["ticket_id"], "IT-2026-000005")
        self.assertEqual(tickets_list[1]["ticket_id"], "IT-2026-000004")

        # Bounds checks
        recent_underflow = get_recent_tickets(-5)
        self.assertEqual(len(recent_underflow["tickets"]), 1)

        recent_overflow = get_recent_tickets(200)
        self.assertEqual(len(recent_overflow["tickets"]), 5)
        self.assertEqual(recent_overflow["total_matching"], 5)
        print("  Status: ✅ PASS")

    def test_dashboard_filtering(self):
        print(f"\n{DIVIDER}")
        print("  TEST 4: Filtering validation (Category, Priority, Status, Search)")
        print(f"{DIVIDER}")

        # Insert test tickets
        # 1: Category=VPN, Priority=HIGH, Status=OPEN, title="VPN authentication issue"
        # 2: Category=Password, Priority=MEDIUM, Status=CLOSED, title="LDAP account lock"
        # 3: Category=VPN, Priority=LOW, Status=OPEN, title="Slow VPN connections"
        # 4: Category=Network, Priority=HIGH, Status=IN_PROGRESS, title="Switch offline"
        t1 = SupportTicket(
            ticket_id="IT-2026-000001", category="VPN", priority="HIGH", title="VPN authentication issue",
            description="Trouble with credential check", troubleshooting_attempts=[], status="OPEN",
            escalation_reason="none", conversation_summary="summary", created_at="2026-08-17T12:00:00Z"
        )
        t2 = SupportTicket(
            ticket_id="IT-2026-000002", category="Password", priority="MEDIUM", title="LDAP account lock",
            description="Password expired lockout", troubleshooting_attempts=[], status="CLOSED",
            escalation_reason="none", conversation_summary="summary", created_at="2026-08-17T12:01:00Z"
        )
        t3 = SupportTicket(
            ticket_id="IT-2026-000003", category="VPN", priority="LOW", title="Slow VPN connections",
            description="Throughput drops", troubleshooting_attempts=[], status="OPEN",
            escalation_reason="none", conversation_summary="summary", created_at="2026-08-17T12:02:00Z"
        )
        t4 = SupportTicket(
            ticket_id="IT-2026-000004", category="Network", priority="HIGH", title="Switch offline",
            description="Ping fails on router gateway", troubleshooting_attempts=[], status="IN_PROGRESS",
            escalation_reason="none", conversation_summary="summary", created_at="2026-08-17T12:03:00Z"
        )

        self.store.create_ticket(t1)
        self.store.create_ticket(t2)
        self.store.create_ticket(t3)
        self.store.create_ticket(t4)

        # 1. Filter by Category=VPN
        res = get_recent_tickets(limit=10, category="VPN")
        self.assertEqual(res["total_matching"], 2)
        self.assertEqual(set(t["ticket_id"] for t in res["tickets"]), {"IT-2026-000001", "IT-2026-000003"})

        # 2. Filter by Priority=HIGH
        res = get_recent_tickets(limit=10, priority="HIGH")
        self.assertEqual(res["total_matching"], 2)
        self.assertEqual(set(t["ticket_id"] for t in res["tickets"]), {"IT-2026-000001", "IT-2026-000004"})

        # 3. Filter by Status=OPEN
        res = get_recent_tickets(limit=10, status="OPEN")
        self.assertEqual(res["total_matching"], 2)

        # 4. Combined Filter (Category=VPN, Priority=HIGH, Status=OPEN)
        res = get_recent_tickets(limit=10, category="VPN", priority="HIGH", status="OPEN")
        self.assertEqual(res["total_matching"], 1)
        self.assertEqual(res["tickets"][0]["ticket_id"], "IT-2026-000001")

        # 5. Search Filter ("expired")
        res = get_recent_tickets(limit=10, search="expired")
        self.assertEqual(res["total_matching"], 1)
        self.assertEqual(res["tickets"][0]["ticket_id"], "IT-2026-000002")

        # 6. Combined with Search
        res = get_recent_tickets(limit=10, category="Network", search="router")
        self.assertEqual(res["total_matching"], 1)
        self.assertEqual(res["tickets"][0]["ticket_id"], "IT-2026-000004")

        print("  Status: ✅ PASS")


if __name__ == "__main__":
    print(f"\n{THICK_DIVIDER}")
    print("  Running Phase 6C: Dashboard Analytics Backend API Unit Tests")
    print(f"{THICK_DIVIDER}")
    unittest.main()
