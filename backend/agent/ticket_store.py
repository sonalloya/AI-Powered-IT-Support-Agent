"""
backend/agent/ticket_store.py
=============================
Local JSON File Storage Module for IT Support Tickets (Phase 4E).

Responsibilities
----------------
- Persist structured tickets to `data/tickets/{ticket_id}.json`.
- Retrieve single tickets by ticket ID.
- List all stored tickets (sorted by ticket ID descending).
- Keep storage isolated for future database / API integration.
"""

import json
import logging
import re
from pathlib import Path
from typing import Optional

from backend.agent.ticket import SupportTicket, TICKETS_DIR

logger = logging.getLogger(__name__)


class LocalTicketStore:
    """
    File-based ticket storage manager.
    """

    def __init__(self, tickets_dir: Optional[Path] = None) -> None:
        self.tickets_dir = tickets_dir or TICKETS_DIR
        self.tickets_dir.mkdir(parents=True, exist_ok=True)

    def _get_ticket_path(self, ticket_id: str) -> Path:
        """Return the absolute path for a given ticket ID."""
        clean_id = ticket_id.strip()
        if not re.match(r"^IT-\d{4}-\d{6}$", clean_id):
            raise ValueError(f"Invalid ticket ID format: '{clean_id}'")
        return self.tickets_dir / f"{clean_id}.json"

    def create_ticket(self, ticket: SupportTicket) -> SupportTicket:
        """
        Save a new SupportTicket to a JSON file.
        """
        file_path = self._get_ticket_path(ticket.ticket_id)
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(ticket.model_dump(), f, indent=4)
            logger.info("[TICKET STORE] Saved ticket '%s' to %s", ticket.ticket_id, file_path)
            return ticket
        except Exception as exc:
            logger.exception("[TICKET STORE] Failed to write ticket file %s: %s", file_path, exc)
            raise

    def get_ticket(self, ticket_id: str) -> Optional[SupportTicket]:
        """
        Read and return a stored ticket by its ID.
        """
        file_path = self._get_ticket_path(ticket_id)
        if not file_path.exists():
            logger.warning("[TICKET STORE] Ticket '%s' not found at %s", ticket_id, file_path)
            return None

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return SupportTicket.model_validate(data)
        except Exception as exc:
            logger.exception("[TICKET STORE] Failed to load ticket %s: %s", file_path, exc)
            return None

    def list_tickets(self) -> list[SupportTicket]:
        """
        List all locally stored tickets sorted by ticket ID in reverse order.
        """
        tickets: list[SupportTicket] = []
        for file_path in sorted(self.tickets_dir.glob("IT-*.json"), reverse=True):
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                tickets.append(SupportTicket.model_validate(data))
            except Exception as exc:
                logger.warning("[TICKET STORE] Skipping corrupted ticket file %s: %s", file_path, exc)
        return tickets


# ── Global singleton ticket store ─────────────────────────────────────
_global_ticket_store = LocalTicketStore()


def get_ticket_store() -> LocalTicketStore:
    """Get the global local ticket store instance."""
    return _global_ticket_store
