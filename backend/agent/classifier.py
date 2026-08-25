"""
backend/agent/classifier.py
===========================
IT Support Issue Classifier using Granite 3.2 2B via Ollama.

Responsibilities
----------------
- Classify incoming user requests into 8 predefined categories:
  1. VPN
  2. Password
  3. Network
  4. Outlook
  5. Software Installation
  6. Access
  7. Common IT Errors
  8. Unknown
- Return a structured `IssueClassification` object with category, confidence, and reason.
- Enforce strict JSON output with fast inference (temperature=0.0, num_predict=120).
- Fallback gracefully to "Unknown" if confidence is low or request is out-of-scope.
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

# ── Load environment variables ────────────────────────────────────────
load_dotenv()

logger = logging.getLogger(__name__)

# ── Configuration ─────────────────────────────────────────────────────
OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "granite3.2:2b")
OLLAMA_TIMEOUT: int = int(os.getenv("OLLAMA_TIMEOUT", "60"))
CLASSIFIER_NUM_PREDICT: int = 120
CLASSIFIER_TEMPERATURE: float = 0.0

_CHAT_ENDPOINT = f"{OLLAMA_BASE_URL}/api/chat"

# ── Allowed Categories ────────────────────────────────────────────────
CategoryType = Literal[
    "VPN",
    "Password",
    "Network",
    "Outlook",
    "Software Installation",
    "Access",
    "Common IT Errors",
    "Unknown",
]

ALLOWED_CATEGORIES = [
    "VPN",
    "Password",
    "Network",
    "Outlook",
    "Software Installation",
    "Access",
    "Common IT Errors",
    "Unknown",
]

# Canonical lookup mapping (case-insensitive)
_CANONICAL_MAP = {cat.lower(): cat for cat in ALLOWED_CATEGORIES}


# ── Data Model ────────────────────────────────────────────────────────

class IssueClassification(BaseModel):
    """
    Structured classification result for an IT support query.
    """
    category: str = Field(
        description="One of: VPN, Password, Network, Outlook, Software Installation, Access, Common IT Errors, Unknown"
    )
    confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Confidence score between 0.0 and 1.0",
    )
    reason: str = Field(
        description="Brief 1-sentence rationale for the classification decision",
    )


# ── System Prompt for Classifier ──────────────────────────────────────

_CLASSIFIER_SYSTEM_PROMPT = """You are an expert IT Support Issue Classifier at a corporate helpdesk.
Your job is to analyze the user's message and classify it into EXACTLY ONE of the following 8 categories:

1. VPN: Issues specifically related to VPN connection failures, VPN authentication/credentials, VPN client crashes, VPN drops, or VPN MFA tokens.
2. Password: Issues specifically related to forgotten passwords, password reset, expired passwords, account lockouts, or password complexity requirements.
3. Network: Issues related to Wi-Fi, Ethernet, DNS, IP address, DHCP, default gateway, or general internet/network connectivity problems.
4. Outlook: Issues specifically related to Microsoft Outlook, email not sending/receiving, Outlook crashes, Safe Mode, or Outlook profile/data files (.ost/.pst).
5. Software Installation: Issues related to installing applications, software installer failures, administrator rights needed for software, or approved software requests.
6. Access: Issues related to shared network folders, network drives, 403 Forbidden, permission denied to folders or internal web apps, or access provisioning requests.
7. Common IT Errors: Generic error messages (e.g. "authentication failed", "access denied", "connection timeout", "network unavailable", "application not responding", "service unavailable", "permission denied") when the specific application or system is NOT specified or does not belong to the other categories.
8. Unknown: Questions that are NOT related to corporate IT support (e.g. general knowledge, history, chit-chat, weather, coding tutorials) or queries with insufficient detail.

Guidelines:
- Return ONLY a valid JSON object matching this schema:
  {"category": "category_name", "confidence": 0.95, "reason": "brief reason"}
- category MUST be one of the exact names: "VPN", "Password", "Network", "Outlook", "Software Installation", "Access", "Common IT Errors", "Unknown".
- confidence MUST be a float between 0.0 and 1.0. Use >= 0.85 when category is clear.
- If the query is not a technical IT support issue, use "Unknown" with confidence >= 0.90.
- Do NOT output any explanation, markdown backticks, or text outside the JSON object."""


# ── JSON Parsing & Sanitization Helpers ───────────────────────────────

def _extract_json_from_text(raw_text: str) -> Optional[dict]:
    """Extract and parse JSON object from LLM response text."""
    if not raw_text or not raw_text.strip():
        return None

    cleaned = raw_text.strip()

    # Try direct parse
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # Try extracting from markdown ```json code block
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass

    # Try finding the first {...} block
    match = re.search(r"\{[^{}]*\}", cleaned, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass

    return None


def _normalize_classification(data: dict) -> IssueClassification:
    """Normalize extracted dictionary into a validated IssueClassification object."""
    raw_cat = str(data.get("category", "")).strip()
    canonical_cat = _CANONICAL_MAP.get(raw_cat.lower(), "Unknown")

    try:
        raw_conf = float(data.get("confidence", 0.70))
        confidence = max(0.0, min(1.0, raw_conf))
    except (ValueError, TypeError):
        confidence = 0.70

    reason = str(data.get("reason", "Classified based on query keywords.")).strip()
    if not reason:
        reason = f"Classified as {canonical_cat}."

    # If confidence is low, set to Unknown
    if confidence < 0.60 and canonical_cat != "Unknown":
        canonical_cat = "Unknown"
        reason = f"Low confidence ({confidence:.2f}); classified as Unknown."

    return IssueClassification(
        category=canonical_cat,
        confidence=round(confidence, 2),
        reason=reason,
    )


# ── Public API ────────────────────────────────────────────────────────

async def classify_issue(user_message: str) -> IssueClassification:
    """
    Classify a user's IT support query using Granite 3.2 2B.

    Parameters
    ----------
    user_message : str
        The raw query from the user.

    Returns
    -------
    IssueClassification
        Structured object with category, confidence, and reason.
    """
    if not user_message or not user_message.strip():
        return IssueClassification(
            category="Unknown",
            confidence=1.0,
            reason="Empty query provided.",
        )

    clean_message = user_message.strip()

    payload = {
        "model": OLLAMA_MODEL,
        "stream": False,
        "format": "json",  # Force Ollama to enforce valid JSON grammar
        "options": {
            "num_predict": CLASSIFIER_NUM_PREDICT,
            "temperature": CLASSIFIER_TEMPERATURE,
            "top_p": 0.9,
        },
        "messages": [
            {"role": "system", "content": _CLASSIFIER_SYSTEM_PROMPT},
            {"role": "user", "content": f"Classify this IT support query:\n\"{clean_message}\""},
        ],
    }

    t0 = time.perf_counter()
    logger.info("Classifying query with %s (format=json, temp=%.1f) ...", OLLAMA_MODEL, CLASSIFIER_TEMPERATURE)

    try:
        async with httpx.AsyncClient(timeout=OLLAMA_TIMEOUT) as client:
            response = await client.post(_CHAT_ENDPOINT, json=payload)

        duration = time.perf_counter() - t0

        if response.status_code != 200:
            logger.error("Ollama classification HTTP error %d: %s", response.status_code, response.text[:200])
            return IssueClassification(
                category="Unknown",
                confidence=0.0,
                reason=f"Classification service returned HTTP {response.status_code}.",
            )

        resp_data = response.json()
        content = resp_data.get("message", {}).get("content", "").strip()

        parsed_json = _extract_json_from_text(content)
        if not parsed_json:
            logger.warning("Could not parse JSON from classifier response: %s", content)
            return IssueClassification(
                category="Unknown",
                confidence=0.0,
                reason="Invalid JSON response from classifier model.",
            )

        result = _normalize_classification(parsed_json)
        logger.info(
            "Classification result in %.2fs: category='%s' | conf=%.2f | reason='%s'",
            duration,
            result.category,
            result.confidence,
            result.reason,
        )
        return result

    except httpx.ConnectError:
        logger.error("Cannot connect to Ollama at %s for classification.", OLLAMA_BASE_URL)
        return IssueClassification(
            category="Unknown",
            confidence=0.0,
            reason="Cannot connect to Ollama classification service.",
        )
    except httpx.TimeoutException:
        logger.error("Classification timed out after %ds", OLLAMA_TIMEOUT)
        return IssueClassification(
            category="Unknown",
            confidence=0.0,
            reason="Classification request timed out.",
        )
    except Exception as exc:
        logger.exception("Unexpected classification error: %s", exc)
        return IssueClassification(
            category="Unknown",
            confidence=0.0,
            reason=f"Unexpected classification error: {str(exc)}",
        )
