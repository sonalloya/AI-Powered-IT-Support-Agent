"""
backend/agent/test_reliability.py
=================================
Validation tests for Phase 7C Error Handling, Fallbacks, and System Reliability.
"""

import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

import httpx
from fastapi.testclient import TestClient

from backend.main import app, get_session_manager, get_ticket_store
from backend.agent.ticket import SupportTicket
from backend.agent.ticket_store import LocalTicketStore
from backend.llm.ollama_client import generate_response


class TestReliabilityHardening(unittest.TestCase):

    def setUp(self):
        # Create temp directory for ticket store
        self.temp_dir = Path(tempfile.mkdtemp(prefix="test_reliability_tickets_"))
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

    def test_ollama_unavailable(self):
        # Mock httpx AsyncClient post to raise connection refused error
        with patch("httpx.AsyncClient.post", side_effect=httpx.ConnectError("Connection refused")):
            import asyncio
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                res = loop.run_until_complete(generate_response("VPN down"))
                self.assertIn("Cannot connect to the Ollama server", res)
            finally:
                loop.close()

    def test_ollama_timeout(self):
        # Mock httpx AsyncClient post to raise timeout
        with patch("httpx.AsyncClient.post", side_effect=httpx.TimeoutException("Request timed out")):
            import asyncio
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                res = loop.run_until_complete(generate_response("VPN down"))
                self.assertIn("took longer than", res)
            finally:
                loop.close()

    def test_malformed_ollama_response(self):
        # Mock httpx AsyncClient post returning invalid structure (empty json)
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {}  # missing 'message' key
        
        with patch("httpx.AsyncClient.post", return_value=mock_resp):
            import asyncio
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                res = loop.run_until_complete(generate_response("VPN down"))
                self.assertIn("unexpected response format", res)
            finally:
                loop.close()

    def test_rag_failure(self):
        # Simulate ChromaDB retrieval error inside build_rag_context
        # build_rag_context should catch the error and fallback to empty context safely
        with patch("backend.rag.retriever.get_retriever") as mock_get_ret:
            mock_ret = MagicMock()
            mock_ret.similarity_search.side_effect = Exception("ChromaDB connection refused")
            mock_get_ret.return_value = mock_ret
            
            from backend.rag.retriever import build_rag_context
            import asyncio
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                ctx, sources = loop.run_until_complete(build_rag_context("VPN issue", category="VPN"))
                self.assertEqual(ctx, "")
                self.assertEqual(sources, [])
            finally:
                loop.close()

    def test_empty_rag_results(self):
        # RAG database returns empty query results list
        with patch("backend.rag.retriever.get_retriever") as mock_get_ret:
            mock_ret = MagicMock()
            mock_ret.similarity_search.return_value = []
            mock_get_ret.return_value = mock_ret
            
            from backend.rag.retriever import build_rag_context
            import asyncio
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                ctx, sources = loop.run_until_complete(build_rag_context("nonexistent product", category="VPN"))
                self.assertEqual(ctx, "")
                self.assertEqual(sources, [])
            finally:
                loop.close()

    def test_corrupted_ticket_file(self):
        # Verify that LocalTicketStore.list_tickets() successfully filters corrupted json files
        corrupted_path = self.temp_dir / "IT-2026-888888.json"
        corrupted_path.write_text("invalid plain text {", encoding="utf-8")
        
        tickets = self.store.list_tickets()
        self.assertEqual(len(tickets), 0)

    def test_missing_ticket(self):
        # Requesting a missing ticket ID returns HTTP 404
        res = self.client.get("/api/tickets/IT-2026-909090")
        self.assertEqual(res.status_code, 404)

    def test_invalid_ticket_id(self):
        # Route path traversal check
        res = self.client.get("/api/tickets/../../bypass")
        self.assertIn(res.status_code, (400, 404))

    def test_dashboard_empty_state(self):
        # Dashboard stats should correctly calculate when there are no tickets
        res = self.client.get("/api/dashboard/stats")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["total_tickets"], 0)
        self.assertEqual(data["open_tickets"], 0)
        self.assertEqual(data["high_priority"], 0)

    def test_dashboard_failure(self):
        # Verify dashboard recent tickets handles errors gracefully and skips corruptions
        corrupted_path = self.temp_dir / "IT-2026-112233.json"
        corrupted_path.write_text("{", encoding="utf-8")
        
        res = self.client.get("/api/dashboard/recent-tickets")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(res.json()["tickets"]), 0)

    def test_health_after_failed_request(self):
        # Call chat API with empty message (which triggers validation failure)
        res = self.client.post("/api/chat", json={"message": "", "session_id": "s1"})
        self.assertEqual(res.status_code, 422)
        
        # Verify the process is still healthy and returns HTTP 200
        health_res = self.client.get("/api/health")
        self.assertEqual(health_res.status_code, 200)
        self.assertEqual(health_res.json()["status"], "ok")


if __name__ == "__main__":
    unittest.main()
