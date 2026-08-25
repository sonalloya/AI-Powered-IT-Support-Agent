"""
backend/agent/followup.py
=========================
Intelligent Information Sufficiency & Follow-Up Decision Module (Phase 4C).

Responsibilities
----------------
- Evaluate whether a user's IT support query contains enough information to begin troubleshooting.
- If information is missing, ask EXACTLY ONE focused follow-up question.
- If sufficient information is provided, allow the pipeline to proceed directly to RAG.
- Enforce strict JSON output using Granite 3.2 2B (temperature=0.0, num_predict=120).
"""

import json
import logging
import os
import re
import time
from typing import Optional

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
FOLLOWUP_NUM_PREDICT: int = 120
FOLLOWUP_TEMPERATURE: float = 0.0

_CHAT_ENDPOINT = f"{OLLAMA_BASE_URL}/api/chat"


# ── Data Model ────────────────────────────────────────────────────────

class FollowUpDecision(BaseModel):
    """
    Structured decision regarding information sufficiency and follow-up question.
    """
    needs_followup: bool = Field(
        description="True if key diagnostic details are missing; False if sufficient to start troubleshooting",
    )
    question: str = Field(
        default="",
        description="Exactly ONE relevant follow-up question if needs_followup is True, else empty string",
    )
    reason: str = Field(
        description="Brief explanation of why information is sufficient or what is missing",
    )


# ── Category Default Fallback Questions ───────────────────────────────

CATEGORY_FALLBACK_QUESTIONS = {
    "VPN": "What exact error message or symptom do you see when connecting to the VPN?",
    "Network": "Is the connection problem affecting only your device or are other devices on the same network also unable to connect?",
    "Outlook": "What happens when you open Outlook—for example, does it crash on launch, stay stuck, or fail to send/receive emails?",
    "Software Installation": "Which specific software application are you trying to install, and what error or prompt appears?",
    "Access": "Which specific shared folder, network drive, or application are you trying to access, and what error is displayed?",
    "Common IT Errors": "What exact error message or code is displayed on your screen?",
    "Password": "",  # Password reset and lockouts rarely need follow-up
}


# ── System Prompt for Sufficiency Evaluation ──────────────────────────

_FOLLOWUP_SYSTEM_PROMPT = """You are an expert IT Support Triage Specialist.
Your task is to determine whether the user's message contains enough diagnostic information to begin step-by-step troubleshooting, or if ONE follow-up question is needed.

Category Rules:
1. VPN:
   - Vague ("My VPN isn't working", "Can't connect to VPN") -> needs_followup: true, question: "What exact error message do you see when connecting to the VPN?"
   - Specific ("VPN authentication error", "VPN disconnects every 5 minutes", "VPN MFA rejected") -> needs_followup: false, question: ""
2. Password:
   - "I forgot my password", "Account is locked", "Password expired" -> needs_followup: false, question: "" (Self-service instructions apply directly).
3. Network:
   - Vague ("My Wi-Fi isn't working", "Internet is down") -> needs_followup: true, question: "Is the problem affecting only your device or are other devices on the same network also unable to connect?"
   - Specific ("Wi-Fi keeps disconnecting every few minutes", "DNS server not responding", "Invalid IP address") -> needs_followup: false, question: ""
4. Outlook:
   - Vague ("Outlook is not working", "Outlook error") -> needs_followup: true, question: "What happens when you open Outlook—for example, does it crash, stay stuck, or fail to sync?"
   - Specific ("Outlook crashes every time I open it", "Outlook stuck in offline mode", "Outlook profile corrupt") -> needs_followup: false, question: ""
5. Software Installation:
   - Vague ("Software isn't working", "Cannot install software") -> needs_followup: true, question: "Which software application are you trying to install and what error message appears?"
   - Specific ("I need to install Python on my company laptop", "Admin permissions needed to install VS Code") -> needs_followup: false, question: ""
6. Access:
   - Vague ("I can't access something", "Permission error") -> needs_followup: true, question: "Which specific shared folder, network drive, or application are you trying to access?"
   - Specific ("I cannot access the shared company folder", "Access denied on drive Z:") -> needs_followup: false, question: ""
7. Common IT Errors:
   - Vague ("I am getting an error", "There is an IT error") -> needs_followup: true, question: "What exact error message or code appears on your screen?"
   - Specific ("I am getting an authentication failed error", "Connection timed out error") -> needs_followup: false, question: ""

Guidelines:
- Return ONLY valid JSON: {"needs_followup": boolean, "question": "string", "reason": "string"}
- If needs_followup is true, question MUST be EXACTLY ONE clear question. Do NOT ask multiple questions.
- If needs_followup is false, question MUST be "".
- NEVER ask for passwords, credentials, or secrets."""


# ── JSON Helper ───────────────────────────────────────────────────────

def _extract_json(text: str) -> Optional[dict]:
    """Safely extract JSON object from LLM response."""
    if not text or not text.strip():
        return None

    cleaned = text.strip()

    # Try direct parse
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # Try markdown block
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass

    # Try first {...}
    match = re.search(r"\{[^{}]*\}", cleaned, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass

    return None


def _normalize_followup_decision(data: dict, category: str) -> FollowUpDecision:
    """Normalize raw dictionary into validated FollowUpDecision."""
    raw_needs = data.get("needs_followup", False)
    needs_followup = bool(raw_needs) if isinstance(raw_needs, bool) else str(raw_needs).lower() == "true"

    question = str(data.get("question", "")).strip()
    reason = str(data.get("reason", "Evaluated query detail level.")).strip()

    # If follow-up is needed but model returned empty question, use category fallback
    if needs_followup:
        if not question:
            question = CATEGORY_FALLBACK_QUESTIONS.get(
                category,
                "Could you provide more specific details or error messages about the issue?",
            )
        # Ensure only the first question if model chained multiple sentences
        if "?" in question:
            question = question.split("?")[0].strip() + "?"
    else:
        question = ""

    return FollowUpDecision(
        needs_followup=needs_followup,
        question=question,
        reason=reason,
    )


# ── Public API ────────────────────────────────────────────────────────

def get_vague_it_question(message: str) -> Optional[str]:
    """
    Check if the query indicates a broad IT/device issue but lacks sufficient detail
    for classification. Returns a concise clarifying question if vague, otherwise None.
    """
    if not message:
        return None
        
    msg_lower = message.lower()
    
    # Device / IT context keywords
    device_keywords = [
        "computer", "laptop", "desktop", "system", "pc", "machine", 
        "device", "workstation", "technical issue", "technical problem", 
        "system issue", "system problem"
    ]
    
    # Vague / problem language keywords
    problem_keywords = [
        "isn't working", "not working", "doesn't work", "problem", 
        "issue", "something is wrong", "having trouble", "not functioning", 
        "malfunctioning"
    ]
    
    matched_device = None
    for dev in device_keywords:
        if dev in msg_lower:
            matched_device = dev
            break
            
    has_problem = any(prob in msg_lower for prob in problem_keywords)
    
    if matched_device and has_problem:
        if matched_device in ["computer", "pc", "desktop", "workstation", "machine"]:
            return "What exactly isn't working on your computer? For example, VPN, internet, Outlook, or another application?"
        elif matched_device in ["laptop", "device"]:
            return "Could you describe what is wrong with your laptop? For example, are you having problems with the internet, VPN, Outlook, or another application?"
        else: # "system", "technical issue", "technical problem", "system issue", "system problem"
            return "Could you describe what is wrong with your system? For example, are you having problems with the internet, VPN, Outlook, or another application?"
            
    return None


async def evaluate_sufficiency(
    user_message: str,
    category: str,
    contextualized_query: Optional[str] = None,
) -> FollowUpDecision:
    """
    Evaluate whether the user query has enough diagnostic detail to start troubleshooting.

    Parameters
    ----------
    user_message : str
        The raw or contextualized user query.
    category : str
        The predicted IT category from Phase 4A classifier.
    contextualized_query : Optional[str]
        Full multi-turn context query if replying to a previous follow-up question.

    Returns
    -------
    FollowUpDecision
        Structured decision object with needs_followup, question, and reason.
    """
    query_to_eval = contextualized_query or user_message

    if not query_to_eval or not query_to_eval.strip():
        return FollowUpDecision(
            needs_followup=True,
            question="Could you please describe the IT issue you are experiencing?",
            reason="Empty query provided.",
        )

    # Check for vague IT query first
    vague_q = get_vague_it_question(user_message)
    if vague_q and category == "Unknown":
        return FollowUpDecision(
            needs_followup=True,
            question=vague_q,
            reason="Vague IT query requiring clarification question."
        )

    clean_q = query_to_eval.strip().lower()

    # Password queries rarely need follow-up if reset/lockout is stated
    if category == "Password" and any(k in clean_q for k in ["forgot", "reset", "lock", "expire", "change"]):
        return FollowUpDecision(
            needs_followup=False,
            question="",
            reason="Password reset/lockout requests have sufficient standard procedures.",
        )

    # Access queries specifying a shared folder/drive have sufficient diagnostic detail
    if category == "Access":
        access_keywords = [
            "shared folder", "shared company folder", "shared drive", "company folder",
            "network drive", "drive z", "mapped drive", "share folder", "company share",
            "shared path"
        ]
        if any(k in clean_q for k in access_keywords):
            return FollowUpDecision(
                needs_followup=False,
                question="",
                reason="Access query specifies folder/drive resource, sufficient for troubleshooting.",
            )

    payload = {
        "model": OLLAMA_MODEL,
        "stream": False,
        "format": "json",
        "options": {
            "num_predict": FOLLOWUP_NUM_PREDICT,
            "temperature": FOLLOWUP_TEMPERATURE,
            "top_p": 0.9,
        },
        "messages": [
            {"role": "system", "content": _FOLLOWUP_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": f"Category: {category}\nUser Message: \"{query_to_eval.strip()}\"\n\nDetermine if information is sufficient or if ONE question is needed:",
            },
        ],
    }

    t0 = time.perf_counter()
    logger.info("[FOLLOWUP] Evaluating sufficiency for category='%s' ...", category)

    try:
        async with httpx.AsyncClient(timeout=OLLAMA_TIMEOUT) as client:
            response = await client.post(_CHAT_ENDPOINT, json=payload)

        duration = time.perf_counter() - t0

        if response.status_code != 200:
            logger.error("Ollama followup check HTTP error %d: %s", response.status_code, response.text[:200])
            # Fallback to False so we don't block RAG on HTTP glitch
            return FollowUpDecision(
                needs_followup=False,
                question="",
                reason="Defaulting to RAG due to API check error.",
            )

        resp_data = response.json()
        content = resp_data.get("message", {}).get("content", "").strip()

        parsed_json = _extract_json(content)
        if not parsed_json:
            logger.warning("Could not parse JSON from followup response: %s", content)
            return FollowUpDecision(
                needs_followup=False,
                question="",
                reason="Defaulting to RAG due to JSON parse failure.",
            )

        decision = _normalize_followup_decision(parsed_json, category)
        logger.info(
            "[FOLLOWUP] Evaluated in %.2fs | needs_followup=%s | question='%s' | reason='%s'",
            duration,
            decision.needs_followup,
            decision.question,
            decision.reason,
        )
        return decision

    except Exception as exc:
        logger.exception("Unexpected error in follow-up decision module: %s", exc)
        return FollowUpDecision(
            needs_followup=False,
            question="",
            reason=f"Defaulting to RAG due to exception: {str(exc)}",
        )
