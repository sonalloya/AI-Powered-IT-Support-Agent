"""
backend/agent/session.py
========================
In-memory session manager for tracking conversation history, troubleshooting cycles,
active support tickets, and confirmed troubleshooting attempt extraction (Phase 5A/Fix).

Responsibilities
----------------
- Maintain turn-by-turn conversation history per session ID in memory.
- Track troubleshooting state: original issue, category, cycles completed, previous guidance, and resolution status.
- Robustly detect active troubleshooting state across session metadata and turn history.
- Track `active_ticket_id` for duplicate ticket prevention.
- Deterministically extract confirmed troubleshooting actions without LLM hallucination.
- Handle negation clauses, deduplication, chronological ordering, and category normalization.
"""

import datetime
import logging
import re
from typing import Optional

logger = logging.getLogger(__name__)


# ── Action Pattern Definitions & Normalization Helpers ────────────────

_NEGATION_PATTERN = re.compile(
    r"\b(haven't|have\s+not|hasn't|has\s+not|didn't|did\s+not|not\s+yet|never|cannot|can't|unable\s+to|planning\s+to|will\s+try|going\s+to|told\s+me\s+to|haven't\s+done)\b",
    re.IGNORECASE,
)


def _normalize_action(action_key: str, category: Optional[str] = None, text_clause: str = "") -> str:
    """Normalize action key into professional ticket terminology based on category."""
    cat = (category or "").upper()
    clause_lower = text_clause.lower()

    if action_key == "CHECK_CREDENTIALS":
        return "Checked account credentials"

    if action_key == "VERIFY_MFA":
        return "Verified MFA / 2FA"

    if action_key == "RESTART_CLIENT":
        if cat == "VPN" or "vpn" in clause_lower:
            return "Restarted VPN client"
        if cat == "OUTLOOK" or "outlook" in clause_lower:
            return "Restarted Outlook"
        if cat == "NETWORK" or "router" in clause_lower or "adapter" in clause_lower:
            return "Restarted router / network adapter"
        return "Restarted application / client"

    if action_key == "REINSTALL_APP":
        if cat == "VPN" or "vpn" in clause_lower:
            return "Reinstalled VPN client"
        if cat == "OUTLOOK" or "outlook" in clause_lower:
            return "Reinstalled Outlook"
        return "Reinstalled application"

    if action_key == "OUTLOOK_SAFE_MODE":
        return "Opened Outlook in Safe Mode"

    if action_key == "DISABLED_ADDINS":
        return "Disabled add-ins"

    if action_key == "REPAIR_OUTLOOK_PROFILE":
        return "Repaired Outlook profile"

    if action_key == "SCANPST":
        return "Ran ScanPST repair tool"

    if action_key == "RECONNECT_WIFI":
        return "Reconnected Wi-Fi"

    if action_key == "FLUSH_DNS":
        return "Flushed DNS cache"

    if action_key == "RENEW_IP":
        return "Renewed IP address"

    if action_key == "RECONNECT_NETWORK_DRIVE":
        return "Reconnected network drive"

    if action_key == "CHECK_PERMISSIONS":
        return "Checked access permissions"

    if action_key == "REFRESH_GROUP_POLICY":
        return "Refreshed group policy"

    if action_key == "ALL_STEPS":
        return "Completed all recommended troubleshooting steps"

    if action_key == "INITIAL_STEPS":
        return "Attempted initial troubleshooting steps"

    return action_key


# Action pattern definitions: (action_key, regex_pattern)
_ACTION_PATTERNS = [
    ("CHECK_CREDENTIALS", re.compile(r"\b(check\w*|verif\w*|confirm\w*|entered|typed)\b.*\b(credentials?|passwords?|passwds?|pwds?|logins?|usernames?|user\s+names?|accounts?)\b|\b(credentials?|passwords?)\b.*\b(check\w*|verif\w*|confirm\w*|correct|right)\b", re.IGNORECASE)),
    ("VERIFY_MFA", re.compile(r"\b(mfa|2fa|authenticator|two[- ]factor|token\s+code|security\s+code)\b", re.IGNORECASE)),
    ("RESTART_CLIENT", re.compile(r"\b(restart\w*|reboot\w*|re-launch\w*|reopen\w*|closed?\s+and\s+open\w*|relaunched)\b.*\b(vpn|client|app|application|outlook|device|laptop|pc|computer|router|adapter)\b|\b(vpn|client|app|outlook|router|adapter)\b.*\b(restart\w*|reboot\w*|reloaded)\b", re.IGNORECASE)),
    ("REINSTALL_APP", re.compile(r"\b(reinstall\w*|re-install\w*|installed?\s+(?:it|the\s+client|the\s+app|the\s+software|vpn|outlook)\s+again|fresh\s+install\w*)\b", re.IGNORECASE)),
    ("OUTLOOK_SAFE_MODE", re.compile(r"\b(safe\s+mode|outlook\.exe\s+/safe)\b", re.IGNORECASE)),
    ("DISABLED_ADDINS", re.compile(r"\b(disable\w*|turn\w*\s+off|remove\w*)\b.*\b(add-?ins?|plugins?|extensions?)\b", re.IGNORECASE)),
    ("REPAIR_OUTLOOK_PROFILE", re.compile(r"\b(repair\w*|fix\w*|recreat\w*|new)\b.*\b(profile|data\s+file|ost|pst)\b", re.IGNORECASE)),
    ("SCANPST", re.compile(r"\b(scanpst|inbox\s+repair\s+tool)\b", re.IGNORECASE)),
    ("RECONNECT_WIFI", re.compile(r"\b(reconnect\w*|disconnect\w*\s+and\s+reconnect\w*)\b.*\b(wi-?fi|wifi|network|connection|internet)\b", re.IGNORECASE)),
    ("FLUSH_DNS", re.compile(r"\b(flush\w*|cleared?)\b.*\b(dns|cache)\b|\bipconfig\s+/flushdns\b", re.IGNORECASE)),
    ("RENEW_IP", re.compile(r"\b(renew\w*|release\w*)\b.*\b(ip|ip\s+address)\b|\bipconfig\s+/(?:renew|release)\b", re.IGNORECASE)),
    ("RECONNECT_NETWORK_DRIVE", re.compile(r"\b(reconnect\w*|remap\w*|mapped?)\b.*\b(drive|folder|share|network\s+drive)\b", re.IGNORECASE)),
    ("CHECK_PERMISSIONS", re.compile(r"\b(check\w*|verif\w*)\b.*\b(permission|access\s+rights?|privileges?)\b", re.IGNORECASE)),
    ("REFRESH_GROUP_POLICY", re.compile(r"\b(refresh\w*|update\w*|gpupdate)\b.*\b(policy|group\s+policy)\b", re.IGNORECASE)),
    ("ALL_STEPS", re.compile(r"\b(tried|attempted|completed|done|followed)\b.*\b(all|every|the)\b.*\b(step|troubleshoot\w*|instruction)\b", re.IGNORECASE)),
    ("INITIAL_STEPS", re.compile(r"\b(tried|attempted|completed)\b.*\b(first|two|initial)\b.*\b(step)\b", re.IGNORECASE)),
]


def extract_confirmed_actions(text: str, category: Optional[str] = "VPN") -> list[str]:
    """
    Extract confirmed troubleshooting actions from a single text block without hallucination.
    Accurately handles negated clauses, multi-action compound sentences, and preserves order.
    """
    if not text or not text.strip():
        return []

    # Break text into sentences
    sentences = re.split(r"[.!?\n]+", text)
    matched_entries: list[tuple[int, str]] = []  # (position_index, normalized_label)
    seen_keys: set[str] = set()

    for sent in sentences:
        if not sent.strip():
            continue

        # Split sentence into sub-clauses (by comma, semicolon, or conjunctions like 'but', 'and', 'however')
        clauses = re.split(r"[,;]|\b(?:but|although|however|yet|though|except)\b", sent, flags=re.IGNORECASE)

        for clause in clauses:
            clean_clause = clause.strip()
            if not clean_clause:
                continue

            # If the clause contains a negation or uncompleted intent, skip extracting from this clause
            if _NEGATION_PATTERN.search(clean_clause):
                continue

            # Check action patterns against this positive clause
            for key, pattern in _ACTION_PATTERNS:
                if key in seen_keys:
                    continue

                m = pattern.search(clean_clause)
                if m:
                    pos = text.lower().find(clean_clause.lower())
                    label = _normalize_action(key, category=category, text_clause=clean_clause)
                    matched_entries.append((pos if pos != -1 else len(matched_entries), label))
                    seen_keys.add(key)

    # Sort strictly by chronological position of appearance
    matched_entries.sort(key=lambda x: x[0])
    return [label for _, label in matched_entries]


# ── Session Manager ───────────────────────────────────────────────────

class SessionManager:
    """
    In-memory storage for multi-turn conversation sessions, troubleshooting cycles, and active tickets.
    """

    def __init__(self, max_history_turns: int = 20) -> None:
        self._sessions: dict[str, list[dict]] = {}
        self._metadata: dict[str, dict] = {}
        self.max_history_turns = max_history_turns

    def get_history(self, session_id: str = "default") -> list[dict]:
        """Return the turn history for a session."""
        return self._sessions.get(session_id, [])

    def get_metadata(self, session_id: str = "default") -> dict:
        """Return session metadata including troubleshooting cycles, guidance, and active tickets."""
        if session_id not in self._metadata:
            self._metadata[session_id] = {
                "category": None,
                "original_issue": None,
                "troubleshooting_cycles": 0,
                "has_provided_troubleshooting": False,
                "last_resolution_status": None,
                "last_troubleshooting_guidance": None,
                "active_ticket_id": None,
            }
        return self._metadata[session_id]

    def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        category: Optional[str] = None,
        needs_followup: Optional[bool] = None,
        resolution_status: Optional[str] = None,
    ) -> None:
        """Record a user or assistant message turn."""
        if session_id not in self._sessions:
            self._sessions[session_id] = []

        turn = {
            "role": role,
            "content": content,
            "category": category,
            "needs_followup": needs_followup,
            "resolution_status": resolution_status,
            "timestamp": datetime.datetime.utcnow().isoformat() + "Z",
        }
        self._sessions[session_id].append(turn)

        meta = self.get_metadata(session_id)
        if category and not meta.get("category"):
            meta["category"] = category
        if role == "user" and not meta.get("original_issue"):
            meta["original_issue"] = content
        if resolution_status:
            meta["last_resolution_status"] = resolution_status

        if len(self._sessions[session_id]) > self.max_history_turns:
            self._sessions[session_id] = self._sessions[session_id][-self.max_history_turns:]

    def record_troubleshooting_provided(
        self,
        session_id: str,
        category: str,
        original_issue: str,
        guidance: Optional[str] = None,
    ) -> None:
        """Record that a full troubleshooting guide was provided to the user."""
        meta = self.get_metadata(session_id)
        meta["has_provided_troubleshooting"] = True
        meta["category"] = category
        meta["original_issue"] = original_issue
        if guidance:
            meta["last_troubleshooting_guidance"] = guidance
        meta["troubleshooting_cycles"] += 1
        logger.info(
            "[SESSION] Recorded troubleshooting cycle %d for session '%s' (category=%s)",
            meta["troubleshooting_cycles"],
            session_id,
            category,
        )

    def has_active_troubleshooting(self, session_id: str) -> bool:
        """
        Check if this session has received troubleshooting instructions and is awaiting user feedback.
        Inspects both explicit session metadata and conversation history.
        """
        meta = self.get_metadata(session_id)

        # Explicit metadata flag check
        if meta.get("has_provided_troubleshooting", False):
            if meta.get("last_resolution_status") != "RESOLVED":
                return True
            return False

        # History-based check: check if any prior assistant turn provided troubleshooting
        history = self.get_history(session_id)
        for turn in reversed(history):
            if turn.get("role") == "assistant":
                if turn.get("resolution_status") == "RESOLVED":
                    return False
                if turn.get("resolution_status") in ("STILL_TROUBLESHOOTING", "ESCALATION_RECOMMENDED"):
                    return True
                # If assistant provided troubleshooting (not a follow-up question and not an out-of-scope reply)
                if turn.get("needs_followup") is False and "out of scope" not in turn.get("content", "").lower():
                    return True

        return False

    def get_active_ticket_id(self, session_id: str) -> Optional[str]:
        """Return the active escalation ticket ID for this session if one already exists."""
        return self.get_metadata(session_id).get("active_ticket_id")

    def set_active_ticket_id(self, session_id: str, ticket_id: str) -> None:
        """Set the active escalation ticket ID for duplicate protection."""
        meta = self.get_metadata(session_id)
        meta["active_ticket_id"] = ticket_id
        logger.info("[SESSION] Associated active ticket '%s' with session '%s'", ticket_id, session_id)

    def extract_attempted_steps(self, session_id: str) -> list[str]:
        """
        Extract confirmed troubleshooting actions that the user explicitly confirmed performing across session history.
        No hallucination: returns empty list if no actions were confirmed.
        Deduplicates actions and preserves chronological order.
        """
        history = self.get_history(session_id)
        meta = self.get_metadata(session_id)
        category = meta.get("category", "General IT")

        all_confirmed: list[str] = []
        seen: set[str] = set()

        for turn in history:
            if turn.get("role") != "user":
                continue
            text = turn.get("content", "")
            turn_actions = extract_confirmed_actions(text, category=category)
            for act in turn_actions:
                if act not in seen:
                    seen.add(act)
                    all_confirmed.append(act)

        logger.info("[SESSION] Extracted %d confirmed actions for session '%s': %s", len(all_confirmed), session_id, all_confirmed)
        return all_confirmed

    def get_contextualized_query(self, session_id: str, current_query: str) -> str:
        """
        If the previous assistant message was a follow-up question, combine the previous
        user problem statement with the current answer to form a complete query.
        """
        history = self.get_history(session_id)
        if not history:
            return current_query

        if len(history) >= 2 and history[-1].get("role") == "assistant" and history[-1].get("needs_followup") is True:
            prev_user_query = history[-2].get("content", "")
            if prev_user_query:
                combined = f"{prev_user_query} (Details: {current_query})"
                logger.info(
                    "[SESSION] Contextualized multi-turn query for session '%s': '%s'",
                    session_id,
                    combined,
                )
                return combined

        return current_query

    def clear(self, session_id: str) -> None:
        """Clear session history and metadata."""
        if session_id in self._sessions:
            del self._sessions[session_id]
        if session_id in self._metadata:
            del self._metadata[session_id]


# ── Global singleton session store ────────────────────────────────────
_global_session_manager = SessionManager()


def get_session_manager() -> SessionManager:
    """Get the global in-memory session manager."""
    return _global_session_manager
