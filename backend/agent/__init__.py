"""
backend/agent/__init__.py
=========================
Package for agentic IT support components (Phases 4 & 5).

Phase 4A: IT Issue Classification.
Phase 4B: Category-Aware RAG Integration.
Phase 4C: Intelligent Information Sufficiency & Follow-Up Module.
Phase 4D: Resolution Detection & Escalation Logic.
Phase 4E: Support Ticket Generation & Local Storage.
Phase 5A: Confirmed Troubleshooting Attempt Extraction.
"""

from .classifier import IssueClassification, classify_issue
from .followup import FollowUpDecision, evaluate_sufficiency
from .resolution import ResolutionDecision, ResolutionStatus, evaluate_resolution
from .session import SessionManager, extract_confirmed_actions, get_session_manager
from .ticket import (
    EscalationSummary,
    PriorityType,
    SupportTicket,
    TicketStatusType,
    determine_priority,
    generate_escalation_summary,
    generate_ticket_id,
    redact_sensitive_info,
)
from .ticket_store import LocalTicketStore, get_ticket_store

__all__ = [
    "IssueClassification",
    "classify_issue",
    "FollowUpDecision",
    "evaluate_sufficiency",
    "ResolutionDecision",
    "ResolutionStatus",
    "evaluate_resolution",
    "SessionManager",
    "get_session_manager",
    "extract_confirmed_actions",
    "SupportTicket",
    "EscalationSummary",
    "PriorityType",
    "TicketStatusType",
    "determine_priority",
    "generate_ticket_id",
    "generate_escalation_summary",
    "redact_sensitive_info",
    "LocalTicketStore",
    "get_ticket_store",
]
