"""
backend/agent/dashboard.py
==========================
Dashboard Analytics Service for Phase 6A.

Exposes aggregate stats and recent tickets lists compiled from the local JSON ticket store.
"""

from collections import Counter
import logging
from typing import Any, Optional

from backend.agent.ticket_store import get_ticket_store

logger = logging.getLogger(__name__)


def get_dashboard_stats() -> dict[str, Any]:
    """
    Exposes aggregate statistics compiled deterministically from locally stored JSON tickets.
    """
    ticket_store = get_ticket_store()
    tickets = ticket_store.list_tickets()

    total_tickets = len(tickets)
    open_tickets = sum(1 for t in tickets if t.status == "OPEN")
    in_progress_tickets = sum(1 for t in tickets if t.status == "IN_PROGRESS")
    closed_tickets = sum(1 for t in tickets if t.status == "CLOSED")

    high_priority = sum(1 for t in tickets if t.priority == "HIGH")
    medium_priority = sum(1 for t in tickets if t.priority == "MEDIUM")
    low_priority = sum(1 for t in tickets if t.priority == "LOW")

    # Categories list
    category_counts = Counter(t.category for t in tickets)
    # Sort categories by count descending, then alphabetically as a secondary key
    sorted_categories = dict(sorted(category_counts.items(), key=lambda x: (-x[1], x[0])))

    priority_counts = {
        "HIGH": high_priority,
        "MEDIUM": medium_priority,
        "LOW": low_priority,
    }

    status_counts = {
        "OPEN": open_tickets,
        "IN_PROGRESS": in_progress_tickets,
        "CLOSED": closed_tickets,
    }

    logger.info(
        "[DASHBOARD] Calculated statistics: total=%d | open=%d | in_progress=%d | closed=%d",
        total_tickets,
        open_tickets,
        in_progress_tickets,
        closed_tickets,
    )

    return {
        "total_tickets": total_tickets,
        "open_tickets": open_tickets,
        "in_progress_tickets": in_progress_tickets,
        "closed_tickets": closed_tickets,
        "high_priority": high_priority,
        "medium_priority": medium_priority,
        "low_priority": low_priority,
        "categories": sorted_categories,
        "priorities": priority_counts,
        "statuses": status_counts,
    }


def get_recent_tickets(
    limit: int = 10,
    category: Optional[str] = None,
    priority: Optional[str] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
) -> dict[str, Any]:
    """
    Exposes a slice of the recently escalated support tickets, filtered and bound by limits.
    """
    # Enforce limit constraints [1, 100]
    if limit < 1:
        limit = 1
    elif limit > 100:
        limit = 100

    ticket_store = get_ticket_store()
    tickets = ticket_store.list_tickets()

    # Apply filters
    filtered = tickets
    if category and category.strip() and category.lower() != "all":
        cat_lower = category.strip().lower()
        filtered = [t for t in filtered if t.category.lower() == cat_lower]

    if priority and priority.strip() and priority.lower() != "all":
        prio_upper = priority.strip().upper()
        filtered = [t for t in filtered if t.priority == prio_upper]

    if status and status.strip() and status.lower() != "all":
        status_upper = status.strip().upper()
        filtered = [t for t in filtered if t.status == status_upper]

    if search and search.strip():
        search_lower = search.strip().lower()
        filtered = [
            t for t in filtered
            if search_lower in t.ticket_id.lower()
            or search_lower in (t.title or "").lower()
            or search_lower in (t.description or "").lower()
        ]

    recent_slice = filtered[:limit]
    output = []
    for t in recent_slice:
        output.append({
            "ticket_id": t.ticket_id,
            "category": t.category,
            "priority": t.priority,
            "title": t.title,
            "description": t.description,
            "status": t.status,
            "resolution_status": t.resolution_status,
            "escalation_reason": t.escalation_reason,
            "troubleshooting_attempts": t.troubleshooting_attempts,
            "conversation_summary": t.conversation_summary,
            "created_at": t.created_at,
        })

    return {
        "tickets": output,
        "total_matching": len(filtered)
    }
