"""
backend/agent/test_security.py
==============================
Validation tests for Phase 7B Input Validation, Error Handling, and Security Hardening.
"""

import json
import shutil
import tempfile
import unittest
import re
from pathlib import Path
from unittest.mock import patch, MagicMock

import httpx
from fastapi.testclient import TestClient

from backend.main import app, get_session_manager, get_ticket_store
from backend.agent.ticket import SupportTicket, redact_sensitive_info
from backend.agent.ticket_store import LocalTicketStore


class TestSecurityHardening(unittest.TestCase):

    def setUp(self):
        # Create temp directory for ticket store
        self.temp_dir = Path(tempfile.mkdtemp(prefix="test_security_tickets_"))
        self.store = LocalTicketStore(self.temp_dir)
        
        # Patch the global ticket store singleton
        self.original_store = get_ticket_store()
        import backend.agent.ticket_store as ts
        ts._global_ticket_store = self.store
        
        # FastAPI TestClient
        self.client = TestClient(app)

    def tearDown(self):
        # Restore original store
        import backend.agent.ticket_store as ts
        ts._global_ticket_store = self.original_store
        
        # Clean up temp folder
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_chat_rejects_empty_message(self):
        # Whitespace message
        res = self.client.post("/api/chat", json={"message": "   ", "session_id": "s1"})
        self.assertEqual(res.status_code, 422)
        self.assertIn("Message cannot be empty", res.json()["detail"])

    def test_chat_rejects_oversized_message(self):
        # Message with 4001 characters
        oversized = "a" * 4001
        res = self.client.post("/api/chat", json={"message": oversized, "session_id": "s1"})
        self.assertEqual(res.status_code, 422)
        self.assertIn("Message is too long", res.json()["detail"])

    def test_session_id_validation(self):
        # Path traversal characters in session_id
        res = self.client.post("/api/chat", json={"message": "VPN client failure", "session_id": "../../bypass"})
        self.assertEqual(res.status_code, 422)
        self.assertIn("Invalid session_id format", res.json()["detail"])

        # Special characters in session_id
        res = self.client.post("/api/chat", json={"message": "VPN client failure", "session_id": "session@123"})
        self.assertEqual(res.status_code, 422)

        # Correct session_id format
        with patch("backend.main.classify_issue") as mock_classify, \
             patch("backend.main.evaluate_sufficiency") as mock_suff:
            
            from backend.agent.classifier import IssueClassification
            from backend.agent.followup import FollowUpDecision
            
            mock_classify.return_value = IssueClassification(category="VPN", confidence=0.9, reason="test")
            mock_suff.return_value = FollowUpDecision(needs_followup=True, question="What error code?")
            
            res = self.client.post("/api/chat", json={"message": "VPN issue", "session_id": "session_12345_abc-xyz"})
            self.assertEqual(res.status_code, 200)

    def test_ticket_id_path_traversal(self):
        # Malicious ticket_id format
        res = self.client.get("/api/tickets/../../etc/passwd")
        self.assertIn(res.status_code, (400, 404))

        res = self.client.get("/api/tickets/IT-2026-../secret")
        self.assertIn(res.status_code, (400, 404))

    def test_ticket_store_safe_path(self):
        # TicketStore get_ticket with traversal ID raises ValueError
        with self.assertRaises(ValueError):
            self.store.get_ticket("../../secret")

        # TicketStore create_ticket with traversal ID in ticket_id raises ValueError
        bad_ticket = SupportTicket(
            ticket_id="IT-2026-../secret",
            category="VPN",
            priority="HIGH",
            title="Title",
            description="Desc",
            troubleshooting_attempts=[],
            resolution_status="ESCALATION_RECOMMENDED",
            escalation_reason="none",
            conversation_summary="summary",
            status="OPEN",
            created_at="2026-08-17T12:00:00Z"
        )
        with self.assertRaises(ValueError):
            self.store.create_ticket(bad_ticket)

    def test_invalid_dashboard_limit(self):
        # Limit boundary check
        res = self.client.get("/api/dashboard/recent-tickets?limit=0")
        self.assertEqual(res.status_code, 400)
        self.assertIn("Limit must be between 1 and 100", res.json()["detail"])

        res = self.client.get("/api/dashboard/recent-tickets?limit=101")
        self.assertEqual(res.status_code, 400)

        res = self.client.get("/api/dashboard/recent-tickets?limit=-10")
        self.assertEqual(res.status_code, 400)

    def test_invalid_dashboard_filter(self):
        # Invalid priority filter
        res = self.client.get("/api/dashboard/recent-tickets?priority=CRITICAL")
        self.assertEqual(res.status_code, 400)
        self.assertIn("Invalid priority", res.json()["detail"])

        # Invalid status filter
        res = self.client.get("/api/dashboard/recent-tickets?status=DELETED")
        self.assertEqual(res.status_code, 400)
        self.assertIn("Invalid status", res.json()["detail"])

        # Invalid category filter (chars injection)
        res = self.client.get("/api/dashboard/recent-tickets?category=../../VPN")
        self.assertEqual(res.status_code, 400)
        self.assertIn("Invalid category", res.json()["detail"])

    def test_corrupted_ticket_json(self):
        # Create corrupted JSON file inside tickets directory
        corrupted_path = self.temp_dir / "IT-2026-999999.json"
        corrupted_path.write_text("invalid json { content", encoding="utf-8")

        # Create a valid ticket file
        valid_ticket = SupportTicket(
            ticket_id="IT-2026-000001",
            category="VPN",
            priority="HIGH",
            title="Title",
            description="Desc",
            troubleshooting_attempts=[],
            resolution_status="ESCALATION_RECOMMENDED",
            escalation_reason="none",
            conversation_summary="summary",
            status="OPEN",
            created_at="2026-08-17T12:00:00Z"
        )
        self.store.create_ticket(valid_ticket)

        # list_tickets should skip corrupted and return valid one
        tickets = self.store.list_tickets()
        self.assertEqual(len(tickets), 1)
        self.assertEqual(tickets[0].ticket_id, "IT-2026-000001")

    def test_sensitive_data_redaction(self):
        test_cases = [
            ("my password is mySecret123", "my password is [REDACTED]"),
            ("VPN password: mySecret123", "VPN password: [REDACTED]"),
            ("api_key=abc123xyz", "[REDACTED]"),
            ("token: abcdef", "token: [REDACTED]"),
            ("Authorization Bearer abcdef", "Authorization Bearer [REDACTED]"),
            ("secret: something", "secret: [REDACTED]"),
        ]
        for input_text, expected_text in test_cases:
            redacted = redact_sensitive_info(input_text)
            self.assertIn("[REDACTED]", redacted)
            self.assertNotIn("mySecret123", redacted)
            self.assertNotIn("abc123xyz", redacted)
            self.assertNotIn("something", redacted)

    def test_ollama_failure_handling(self):
        with patch("httpx.AsyncClient.post", side_effect=httpx.ConnectError("Connection refused")):
            from backend.agent.ticket import generate_escalation_summary
            import asyncio
            
            # Simple async wrapper since test runner is synchronous
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                summary = loop.run_until_complete(generate_escalation_summary(
                    category="VPN",
                    original_issue="VPN issue details",
                    troubleshooting_attempts=["Restart client"],
                    escalation_reason="MFA fails"
                ))
                self.assertIn("The user reported a VPN issue", summary.summary)
                self.assertEqual(summary.reason, "VPN issue details")
            finally:
                loop.close()


if __name__ == "__main__":
    unittest.main()
