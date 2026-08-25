"""
backend/agent/resolution.py

IT Support Resolution Detection & Escalation Decision Module.

Responsibilities
----------------
- Evaluate user feedback after troubleshooting instructions were provided.
- Classify feedback into:
    1. RESOLVED
    2. STILL_TROUBLESHOOTING
    3. ESCALATION_RECOMMENDED
- Prevent premature escalation after a single failed troubleshooting attempt.
- Allow explicit escalation requests to escalate immediately.
- Escalate after the configured maximum troubleshooting cycles.
- Use Granite 3.2 2B when deterministic rules are not sufficient.
"""

import json
import logging
import os
import re
import time
from typing import Literal, Optional

import httpx
from dotenv import load_dotenv
from pydantic import BaseModel, Field

load_dotenv()

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────
# Configuration
# ─────────────────────────────────────────────────────────────

OLLAMA_BASE_URL: str = os.getenv(
    "OLLAMA_BASE_URL",
    "http://localhost:11434",
).rstrip("/")

OLLAMA_MODEL: str = os.getenv(
    "OLLAMA_MODEL",
    "granite3.2:2b",
)

OLLAMA_TIMEOUT: int = int(
    os.getenv("OLLAMA_TIMEOUT", "60")
)

AGENT_MAX_TROUBLESHOOTING_ATTEMPTS: int = int(
    os.getenv("AGENT_MAX_TROUBLESHOOTING_ATTEMPTS", "2")
)

RESOLUTION_NUM_PREDICT: int = 150
RESOLUTION_TEMPERATURE: float = 0.0

_CHAT_ENDPOINT = f"{OLLAMA_BASE_URL}/api/chat"


# ─────────────────────────────────────────────────────────────
# Resolution Status
# ─────────────────────────────────────────────────────────────

ResolutionStatus = Literal[
    "RESOLVED",
    "STILL_TROUBLESHOOTING",
    "ESCALATION_RECOMMENDED",
]

VALID_STATUSES = {
    "RESOLVED",
    "STILL_TROUBLESHOOTING",
    "ESCALATION_RECOMMENDED",
}


# ─────────────────────────────────────────────────────────────
# Data Model
# ─────────────────────────────────────────────────────────────

class ResolutionDecision(BaseModel):
    """Structured evaluation of user feedback."""

    status: ResolutionStatus = Field(
        description=(
            "One of: RESOLVED, STILL_TROUBLESHOOTING, "
            "ESCALATION_RECOMMENDED"
        )
    )

    confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Confidence score between 0.0 and 1.0",
    )

    reason: str = Field(
        description="Brief explanation of the decision",
    )

    escalation_reason: str = Field(
        default="",
        description="Reason for escalation if applicable",
    )


# ─────────────────────────────────────────────────────────────
# Granite System Prompt
# ─────────────────────────────────────────────────────────────

_RESOLUTION_SYSTEM_PROMPT = """
You are an expert IT Support Triage and Quality Specialist.

Your task is to analyze user feedback AFTER troubleshooting instructions
have been provided.

Classify the feedback into EXACTLY ONE of these states:

1. RESOLVED

Use RESOLVED when the user clearly confirms that the issue is fixed.

Examples:
- "It works now."
- "That fixed the problem."
- "The VPN is connected now."
- "Thanks, it's working."
- "The issue is resolved."

2. STILL_TROUBLESHOOTING

Use STILL_TROUBLESHOOTING when:
- The user tried one or more troubleshooting steps but the issue remains.
- More standard troubleshooting can reasonably be attempted.
- The user has not explicitly requested IT escalation.
- The maximum troubleshooting cycle has NOT been reached.

Examples:
- "I checked my username and password, but it still doesn't work."
- "I restarted the VPN but the error is still there."
- "I checked my network connection and the problem remains."
- "I tried the first step and it didn't help."

3. ESCALATION_RECOMMENDED

Use ESCALATION_RECOMMENDED when:
- The user explicitly asks for IT/helpdesk/human support.
- The user explicitly asks to escalate or create a ticket.
- The user says they tried everything/all recommended steps.
- The maximum troubleshooting cycle has been reached.
- The issue clearly requires human/admin intervention.

Examples:
- "Please escalate this."
- "I need IT support."
- "Create a ticket for me."
- "I tried all the steps and it still doesn't work."

IMPORTANT:
A single failed troubleshooting attempt should normally be
STILL_TROUBLESHOOTING unless the user explicitly requests escalation.

Output ONLY valid JSON:

{
  "status": "STATUS_NAME",
  "confidence": 0.95,
  "reason": "brief explanation",
  "escalation_reason": "reason if escalated or empty"
}

Do not output markdown.
Do not output text outside the JSON object.
"""


# ─────────────────────────────────────────────────────────────
# Deterministic Patterns
# ─────────────────────────────────────────────────────────────

# Explicit user request for human / IT intervention.
_EXPLICIT_ESCALATION_PATTERNS = [
    re.compile(
        r"\b("
        r"need\s+(it|tech|helpdesk|human|agent)\s+support"
        r"|need\s+someone\s+from\s+it"
        r"|need\s+it\s+help"
        r"|need\s+it\s+to\s+look"
        r"|please\s+escalate"
        r"|escalate\s+(this|it|the\s+issue|the\s+ticket)"
        r"|open\s+(a|the)\s+ticket"
        r"|create\s+(a|the)\s+ticket"
        r"|raise\s+(a|the)\s+ticket"
        r")\b",
        re.IGNORECASE,
    ),
]

# Strong indication that the user has exhausted troubleshooting.
_EXHAUSTED_TROUBLESHOOTING_PATTERNS = [
    re.compile(
        r"\b("
        r"nothing\s+worked"
        r"|tried\s+everything"
        r"|tried\s+all\s+(the\s+)?steps"
        r"|completed\s+all\s+(the\s+)?steps"
        r"|followed\s+all\s+(the\s+)?steps"
        r"|done\s+all\s+(the\s+)?steps"
        r"|all\s+the\s+steps\s+failed"
        r"|nothing\s+helps"
        r"|nothing\s+is\s+working"
        r")\b",
        re.IGNORECASE,
    ),
]

_RESOLVED_PATTERNS = [
    re.compile(
        r"\b("
        r"works?\s+now"
        r"|working\s+now"
        r"|fixed\s+(the\s+)?problem"
        r"|that\s+fixed\s+it"
        r"|it\s+is\s+resolved"
        r"|issue\s+is\s+resolved"
        r"|resolved\s+now"
        r"|can\s+connect\s+now"
        r"|opens?\s+normally\s+now"
        r"|now\s+it\s+works"
        r"|all\s+good\s+now"
        r"|thank(s| you),?\s+it(?:'s|\s+is)?\s+working"
        r")\b",
        re.IGNORECASE,
    ),
]


# ─────────────────────────────────────────────────────────────
# Deterministic Evaluation
# ─────────────────────────────────────────────────────────────

def _check_deterministic_signals(
    user_feedback: str,
    troubleshooting_cycles: int = 1,
) -> Optional[ResolutionDecision]:
    """
    Fast rule-based evaluation.

    Priority:
        1. Explicit RESOLVED
        2. Explicit ESCALATION
        3. Exhausted troubleshooting
        4. Maximum cycle threshold
        5. Otherwise let Granite evaluate
    """

    clean = user_feedback.strip().lower()

    # ---------------------------------------------------------
    # 1. Resolution confirmation
    # ---------------------------------------------------------

    for pattern in _RESOLVED_PATTERNS:
        if pattern.search(clean):
            return ResolutionDecision(
                status="RESOLVED",
                confidence=0.98,
                reason="User confirmed that the issue is resolved.",
                escalation_reason="",
            )

    # ---------------------------------------------------------
    # 2. Explicit escalation request
    # ---------------------------------------------------------

    for pattern in _EXPLICIT_ESCALATION_PATTERNS:
        if pattern.search(clean):
            return ResolutionDecision(
                status="ESCALATION_RECOMMENDED",
                confidence=0.99,
                reason="User explicitly requested IT support escalation.",
                escalation_reason=(
                    "User explicitly requested IT support intervention."
                ),
            )

    # ---------------------------------------------------------
    # 3. User says all troubleshooting failed
    # ---------------------------------------------------------

    for pattern in _EXHAUSTED_TROUBLESHOOTING_PATTERNS:
        if pattern.search(clean):
            return ResolutionDecision(
                status="ESCALATION_RECOMMENDED",
                confidence=0.99,
                reason=(
                    "User confirmed that all available "
                    "troubleshooting steps failed."
                ),
                escalation_reason=(
                    "All reported troubleshooting steps failed "
                    "without resolving the issue."
                ),
            )

    # ---------------------------------------------------------
    # 4. Maximum troubleshooting cycle reached
    # ---------------------------------------------------------

    if troubleshooting_cycles >= AGENT_MAX_TROUBLESHOOTING_ATTEMPTS:

        return ResolutionDecision(
            status="ESCALATION_RECOMMENDED",
            confidence=0.95,
            reason=(
                f"Maximum troubleshooting cycles reached "
                f"({troubleshooting_cycles})."
            ),
            escalation_reason=(
                "Standard remote troubleshooting cycles "
                "have been exhausted."
            ),
        )

    # ---------------------------------------------------------
    # 5. No deterministic decision
    #
    # IMPORTANT:
    # Do NOT automatically escalate simply because the user
    # reports that the problem still exists.
    # ---------------------------------------------------------

    return None


# ─────────────────────────────────────────────────────────────
# JSON Parsing
# ─────────────────────────────────────────────────────────────

def _extract_json(text: str) -> Optional[dict]:
    """Safely extract a JSON object from the LLM response."""

    if not text or not text.strip():
        return None

    cleaned = text.strip()

    # Direct JSON
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # JSON inside markdown code block
    match = re.search(
        r"```(?:json)?\s*(\{.*?\})\s*```",
        cleaned,
        re.DOTALL,
    )

    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass

    # Generic JSON object
    match = re.search(
        r"\{.*\}",
        cleaned,
        re.DOTALL,
    )

    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass

    return None


# ─────────────────────────────────────────────────────────────
# Decision Normalization
# ─────────────────────────────────────────────────────────────

def _normalize_resolution_decision(
    data: dict,
    troubleshooting_cycles: int = 1,
) -> ResolutionDecision:
    """Normalize and validate LLM output."""

    raw_status = str(
        data.get(
            "status",
            "STILL_TROUBLESHOOTING",
        )
    ).strip().upper()

    if raw_status not in VALID_STATUSES:

        if "RESOLVE" in raw_status:
            raw_status = "RESOLVED"

        elif "ESCALAT" in raw_status:
            raw_status = "ESCALATION_RECOMMENDED"

        else:
            raw_status = "STILL_TROUBLESHOOTING"

    # Confidence
    try:
        raw_confidence = float(
            data.get("confidence", 0.90)
        )

        confidence = max(
            0.0,
            min(1.0, raw_confidence),
        )

    except (ValueError, TypeError):
        confidence = 0.90

    reason = str(
        data.get(
            "reason",
            "Evaluated user feedback.",
        )
    ).strip()

    escalation_reason = str(
        data.get(
            "escalation_reason",
            "",
        )
    ).strip()

    # ---------------------------------------------------------
    # Safety rule:
    # Never allow STILL_TROUBLESHOOTING after the maximum
    # configured number of cycles.
    # ---------------------------------------------------------

    if (
        raw_status == "STILL_TROUBLESHOOTING"
        and troubleshooting_cycles >= AGENT_MAX_TROUBLESHOOTING_ATTEMPTS
    ):
        raw_status = "ESCALATION_RECOMMENDED"

        reason = (
            f"Maximum troubleshooting cycles reached "
            f"({troubleshooting_cycles}) without resolution."
        )

        escalation_reason = (
            "Standard remote troubleshooting cycles "
            "have been exhausted."
        )

    # Escalation reason must only exist for escalation.
    if raw_status != "ESCALATION_RECOMMENDED":
        escalation_reason = ""

    return ResolutionDecision(
        status=raw_status,  # type: ignore
        confidence=round(confidence, 2),
        reason=reason,
        escalation_reason=escalation_reason,
    )


# ─────────────────────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────────────────────

async def evaluate_resolution(
    user_feedback: str,
    original_issue: Optional[str] = None,
    category: Optional[str] = None,
    previous_guidance: Optional[str] = None,
    troubleshooting_cycles: int = 1,
    conversation_history: Optional[list[dict]] = None,
) -> ResolutionDecision:

    logger.info(
        "[RESOLUTION] Evaluating post-troubleshooting feedback..."
    )

    # Empty feedback
    if not user_feedback or not user_feedback.strip():

        return ResolutionDecision(
            status="STILL_TROUBLESHOOTING",
            confidence=1.0,
            reason="Empty feedback provided.",
            escalation_reason="",
        )

    clean_feedback = user_feedback.strip()

    t0 = time.perf_counter()

    # ---------------------------------------------------------
    # 1. Deterministic evaluation
    # ---------------------------------------------------------

    deterministic_result = _check_deterministic_signals(
        clean_feedback,
        troubleshooting_cycles=troubleshooting_cycles,
    )

    if deterministic_result:

        duration = time.perf_counter() - t0

        logger.info(
            "[RESOLUTION] status=%s | confidence=%.2f | "
            "reason='%s' | duration=%.2fs",
            deterministic_result.status,
            deterministic_result.confidence,
            deterministic_result.reason,
            duration,
        )

        return deterministic_result

    # ---------------------------------------------------------
    # 2. Granite evaluation
    # ---------------------------------------------------------

    user_prompt = (
        f"Issue Category: {category or 'General IT'}\n"
        f"Original Issue: {original_issue or 'Not specified'}\n"
        f"Previous Guidance Given: "
        f"{previous_guidance or 'Standard troubleshooting steps'}\n"
        f"Troubleshooting Cycles Completed: "
        f"{troubleshooting_cycles}\n"
        f"User Feedback: \"{clean_feedback}\"\n\n"
        "Classify the resolution status as "
        "RESOLVED, STILL_TROUBLESHOOTING, or "
        "ESCALATION_RECOMMENDED."
    )

    payload = {
        "model": OLLAMA_MODEL,
        "stream": False,
        "format": "json",
        "options": {
            "num_predict": RESOLUTION_NUM_PREDICT,
            "temperature": RESOLUTION_TEMPERATURE,
            "top_p": 0.9,
        },
        "messages": [
            {
                "role": "system",
                "content": _RESOLUTION_SYSTEM_PROMPT,
            },
            {
                "role": "user",
                "content": user_prompt,
            },
        ],
    }

    try:

        async with httpx.AsyncClient(
            timeout=OLLAMA_TIMEOUT
        ) as client:

            response = await client.post(
                _CHAT_ENDPOINT,
                json=payload,
            )

        duration = time.perf_counter() - t0

        # -----------------------------------------------------
        # Ollama HTTP error
        # -----------------------------------------------------

        if response.status_code != 200:

            logger.error(
                "Ollama resolution HTTP error %d: %s",
                response.status_code,
                response.text[:200],
            )

            return ResolutionDecision(
                status="STILL_TROUBLESHOOTING",
                confidence=0.50,
                reason=(
                    "Continuing troubleshooting because "
                    "the resolution evaluator was unavailable."
                ),
                escalation_reason="",
            )

        # -----------------------------------------------------
        # Parse response
        # -----------------------------------------------------

        response_data = response.json()

        content = (
            response_data
            .get("message", {})
            .get("content", "")
            .strip()
        )

        parsed_json = _extract_json(content)

        if not parsed_json:

            logger.warning(
                "Could not parse JSON from resolution response: %s",
                content,
            )

            return ResolutionDecision(
                status="STILL_TROUBLESHOOTING",
                confidence=0.50,
                reason=(
                    "Continuing troubleshooting because "
                    "the resolution response could not be parsed."
                ),
                escalation_reason="",
            )

        # -----------------------------------------------------
        # Normalize result
        # -----------------------------------------------------

        decision = _normalize_resolution_decision(
            parsed_json,
            troubleshooting_cycles=troubleshooting_cycles,
        )

        logger.info(
            "[RESOLUTION] status=%s | confidence=%.2f | "
            "reason='%s' | escalation_reason='%s' | duration=%.2fs",
            decision.status,
            decision.confidence,
            decision.reason,
            decision.escalation_reason,
            duration,
        )

        return decision

    except Exception as exc:

        duration = time.perf_counter() - t0

        logger.exception(
            "Unexpected error in resolution module: %s",
            exc,
        )

        # Fail safely: continue troubleshooting rather than
        # creating a ticket just because the evaluator failed.
        return ResolutionDecision(
            status="STILL_TROUBLESHOOTING",
            confidence=0.50,
            reason=(
                "Continuing troubleshooting because the "
                "resolution evaluator encountered an error."
            ),
            escalation_reason="",
        )