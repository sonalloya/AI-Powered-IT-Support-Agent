"""
backend/agent/ticket.py
=======================
Support Ticket Data Model, Deterministic Priority, ID Generator,
and AI Escalation Summary for Phase 4E.

Responsibilities
----------------
- Define the `SupportTicket` and `EscalationSummary` Pydantic models.
- Generate deterministic, sequential ticket IDs (IT-YYYY-000001).
- Calculate deterministic priority (LOW, MEDIUM, HIGH) without LLM ambiguity.
- Generate concise AI escalation summaries using Granite 3.2 2B (temperature=0.0, num_predict=200).
- Redact credentials, secrets, or sensitive tokens from tickets.
"""

import datetime
import json
import logging
import os
import re
import threading
import time
from pathlib import Path
from typing import Literal, Optional

import httpx
from dotenv import load_dotenv
from pydantic import BaseModel, Field

load_dotenv()

logger = logging.getLogger(__name__)

# ── Paths & Directory ─────────────────────────────────────────────────
_THIS_FILE = Path(__file__).resolve()
_PROJECT_ROOT = _THIS_FILE.parent.parent.parent
TICKETS_DIR = _PROJECT_ROOT / "data" / "tickets"

# ── Ollama Configuration ──────────────────────────────────────────────
OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "granite3.2:2b")
OLLAMA_TIMEOUT: int = int(os.getenv("OLLAMA_TIMEOUT", "60"))
SUMMARY_NUM_PREDICT: int = 200
SUMMARY_TEMPERATURE: float = 0.0

_CHAT_ENDPOINT = f"{OLLAMA_BASE_URL}/api/chat"

# ── Ticket Status & Priority Types ────────────────────────────────────
PriorityType = Literal["LOW", "MEDIUM", "HIGH"]
TicketStatusType = Literal["OPEN", "IN_PROGRESS", "CLOSED"]

_TICKET_LOCK = threading.Lock()


# ── Data Models ───────────────────────────────────────────────────────

class EscalationSummary(BaseModel):
    """
    Structured AI escalation summary.
    """
    summary: str = Field(
        description="Concise, professional summary of the issue, attempted steps, and failure reason",
    )
    reason: str = Field(
        description="Core technical reason why human IT intervention is required",
    )


class SupportTicket(BaseModel):
    """
    Structured IT Support Ticket for human escalation.
    """
    ticket_id: str = Field(description="Sequential ID in format IT-YYYY-000001")
    category: str = Field(description="IT category: VPN, Password, Network, Outlook, etc.")
    priority: PriorityType = Field(description="Priority: LOW, MEDIUM, HIGH")
    title: str = Field(description="Short, descriptive ticket title")
    description: str = Field(description="Original user issue description")
    troubleshooting_attempts: list[str] = Field(
        default_factory=list,
        description="Confirmed troubleshooting steps attempted by user",
    )
    resolution_status: str = Field(
        default="ESCALATION_RECOMMENDED",
        description="Status from resolution detector",
    )
    escalation_reason: str = Field(
        description="Why the issue could not be resolved remotely",
    )
    conversation_summary: str = Field(
        description="AI-generated concise overview of the entire support conversation",
    )
    status: TicketStatusType = Field(
        default="OPEN",
        description="Ticket workflow status: OPEN, IN_PROGRESS, CLOSED",
    )
    created_at: str = Field(
        description="ISO 8601 creation timestamp",
    )


# ── Redaction & Sanitization ──────────────────────────────────────────

_SECRET_PATTERNS = [
    re.compile(r"\b(?:password|passwd|pwd)\b\s*(?:[:=]|\s+)\s*\S+", re.IGNORECASE),
    re.compile(r"\b(?:api[_-]?key|token|bearer|secret)\b\s*(?:[:=]|\s+)\s*\S+", re.IGNORECASE),
    re.compile(r"\b[A-Za-z0-9+/]{32,}={0,2}\b"),  # Base64-like keys
]


def redact_sensitive_info(text: str) -> str:
    """Redact passwords, API keys, and sensitive tokens from text."""
    if not text:
        return ""
    sanitized = text
    for pattern in _SECRET_PATTERNS:
        sanitized = pattern.sub("[REDACTED]", sanitized)
    return sanitized


# ── Deterministic Priority Logic ──────────────────────────────────────

def determine_priority(
    category: str,
    user_feedback: str = "",
    attempts: Optional[list[str]] = None,
    original_issue: str = "",
) -> PriorityType:
    """
    Deterministic rule-based IT ticket priority calculation.

    HIGH:
      - VPN authentication failure after multiple attempts
      - Complete VPN outage or connection failure
      - Complete network connectivity failure (Wi-Fi/Ethernet down)
      - Inability to access critical company resources / complete lockout
      - Explicit urgent keywords ("urgent", "critical", "blocked", "outage", "emergency")

    MEDIUM:
      - Outlook problems
      - Software installation problems
      - Normal shared folder/access issues
      - Common application errors

    LOW:
      - General non-blocking technical inquiries
    """
    combined_text = f"{original_issue} {user_feedback}".lower()
    attempts_count = len(attempts or [])

    # Check for explicit urgent signals
    urgent_keywords = ["urgent", "critical", "blocked", "outage", "emergency", "production down"]
    if any(kw in combined_text for kw in urgent_keywords):
        return "HIGH"

    cat_upper = category.upper()

    # VPN: authentication or connection failure after attempts -> HIGH
    if cat_upper == "VPN":
        if attempts_count >= 1 or any(w in combined_text for w in ["auth", "fail", "cannot connect", "disconnect"]):
            return "HIGH"
        return "MEDIUM"

    # Network: entire connection down -> HIGH
    if cat_upper == "NETWORK":
        if any(w in combined_text for w in ["no internet", "down", "disconnected", "cannot connect"]):
            return "HIGH"
        return "MEDIUM"

    # Access: critical folder or complete access lockout
    if cat_upper == "ACCESS":
        if any(w in combined_text for w in ["all files", "entire team", "locked out"]):
            return "HIGH"
        return "MEDIUM"

    # Standard medium categories
    if cat_upper in ["OUTLOOK", "SOFTWARE INSTALLATION", "COMMON IT ERRORS", "PASSWORD"]:
        return "MEDIUM"

    return "LOW"


# ── Sequential Ticket ID Generator ────────────────────────────────────

def generate_ticket_id(tickets_dir: Optional[Path] = None) -> str:
    """
    Generate the next sequential ticket ID in format IT-YYYY-000001.
    Thread-safe and persists across restarts by inspecting the tickets directory.
    """
    target_dir = tickets_dir or TICKETS_DIR
    target_dir.mkdir(parents=True, exist_ok=True)

    current_year = datetime.datetime.utcnow().year
    prefix = f"IT-{current_year}-"
    pattern = re.compile(rf"^IT-{current_year}-(\d{{6}})\.json$")

    with _TICKET_LOCK:
        max_num = 0
        for f in target_dir.glob(f"IT-{current_year}-*.json"):
            match = pattern.match(f.name)
            if match:
                num = int(match.group(1))
                if num > max_num:
                    max_num = num

        next_num = max_num + 1
        return f"{prefix}{next_num:06d}"


# ── AI Escalation Summary Prompt & Generator ──────────────────────────

_SUMMARY_SYSTEM_PROMPT = """You are an expert IT Service Desk Coordinator.
Your task is to write a concise, professional escalation summary for an IT support ticket.

Rules:
1. Summarize the user's issue, category, symptoms, and confirmed attempted actions.
2. Clearly state why human IT support intervention is required.
3. Base your summary ONLY on the provided conversation data. Do NOT invent actions that were not mentioned.
4. Redact any passwords or credentials if present.
5. Return ONLY valid JSON: {"summary": "2-3 sentences overview", "reason": "1 sentence technical reason"}
6. Keep the total output under 150 words."""


def _extract_json_summary(text: str) -> Optional[dict]:
    """Extract JSON object from LLM response text."""
    if not text or not text.strip():
        return None
    cleaned = text.strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass
    match = re.search(r"\{[^{}]*\}", cleaned, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass
    return None


async def generate_escalation_summary(
    category: str,
    original_issue: str,
    troubleshooting_attempts: list[str],
    escalation_reason: str,
    conversation_history: Optional[list[dict]] = None,
) -> EscalationSummary:
    """
    Generate an AI escalation summary using Granite 3.2 2B (temperature=0.0, num_predict=200).
    """
    clean_issue = redact_sensitive_info(original_issue or "User reported IT issue")
    clean_reason = redact_sensitive_info(escalation_reason or "Multiple troubleshooting steps failed")
    attempts_str = ", ".join(troubleshooting_attempts) if troubleshooting_attempts else "Standard troubleshooting steps"

    user_prompt = (
        f"Category: {category}\n"
        f"Original Issue: {clean_issue}\n"
        f"Attempted Steps: {attempts_str}\n"
        f"Escalation Reason: {clean_reason}\n\n"
        f"Generate the JSON escalation summary:"
    )

    payload = {
        "model": OLLAMA_MODEL,
        "stream": False,
        "format": "json",
        "options": {
            "num_predict": SUMMARY_NUM_PREDICT,
            "temperature": SUMMARY_TEMPERATURE,
            "top_p": 0.9,
        },
        "messages": [
            {"role": "system", "content": _SUMMARY_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
    }

    t0 = time.perf_counter()
    logger.info("[TICKET] Generating AI escalation summary for category='%s' ...", category)

    try:
        async with httpx.AsyncClient(timeout=OLLAMA_TIMEOUT) as client:
            response = await client.post(_CHAT_ENDPOINT, json=payload)

        duration = time.perf_counter() - t0

        if response.status_code == 200:
            resp_data = response.json()
            content = resp_data.get("message", {}).get("content", "").strip()
            parsed = _extract_json_summary(content)
            if parsed:
                summary_text = str(parsed.get("summary", "")).strip()
                reason_text = str(parsed.get("reason", clean_reason)).strip()
                if summary_text:
                    logger.info("[TICKET] Escalation summary generated in %.2fs", duration)
                    return EscalationSummary(
                        summary=redact_sensitive_info(summary_text),
                        reason=redact_sensitive_info(reason_text),
                    )

        logger.warning("[TICKET] Fallback summary used due to non-200 or unparsed response.")
    except Exception as exc:
        logger.exception("[TICKET] Exception during escalation summary generation: %s", exc)

    # Deterministic fallback summary
    fallback_summary = (
        f"The user reported a {category} issue: '{clean_issue}'. "
        f"The user attempted troubleshooting steps ({attempts_str}), but the issue persists. "
        f"Human IT support intervention is required to perform advanced diagnosis."
    )
    return EscalationSummary(
        summary=fallback_summary,
        reason=clean_reason,
    )
