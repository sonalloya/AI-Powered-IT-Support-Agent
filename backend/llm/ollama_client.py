"""
backend/llm/ollama_client.py
============================
Optimized async client for the local Ollama REST API with concise RAG prompt formatting.

Optimizations:
--------------
1. Concise, high-signal system instructions that prevent verbose looping.
2. Direct instruction to generate a focused 4–6 step troubleshooting guide.
3. Hard generation cap (num_predict=400) to ensure fast inference on Granite 3.2 2B.
4. Low temperature (0.2) for deterministic, factual, and grounded responses.
5. Detailed timing logs to measure Ollama generation latency precisely.
"""

import json
import logging
import os
import time
from typing import Optional

import httpx
from dotenv import load_dotenv

# ── Load .env ────────────────────────────────────────────────────────
load_dotenv()

logger = logging.getLogger(__name__)

# ── Configuration ────────────────────────────────────────────────────
OLLAMA_BASE_URL:    str   = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
OLLAMA_MODEL:       str   = os.getenv("OLLAMA_MODEL", "granite3.2:2b")
OLLAMA_TIMEOUT:     int   = int(os.getenv("OLLAMA_TIMEOUT", "120"))
OLLAMA_NUM_PREDICT: int   = int(os.getenv("OLLAMA_NUM_PREDICT", "400"))
OLLAMA_TEMPERATURE: float = float(os.getenv("OLLAMA_TEMPERATURE", "0.2"))

# ── Ollama API endpoint ───────────────────────────────────────────────
_CHAT_ENDPOINT = f"{OLLAMA_BASE_URL}/api/chat"

# ── Optimized System Prompts ──────────────────────────────────────────
# Compact, direct instructions tailored for Granite 3.2 2B to prevent runaway generation.
_RAG_SYSTEM_INSTRUCTIONS = (
    "You are an enterprise IT support specialist at a corporate helpdesk.\n"
    "Your task is to provide direct, actionable, and concise troubleshooting guidance.\n\n"
    "Rules:\n"
    "1. Base your answer STRICTLY on the provided Knowledge Base Context. Do NOT invent company policies, servers, or tools.\n"
    "2. Provide a concise, numbered troubleshooting guide with approximately 4 to 6 clear steps.\n"
    "3. Do NOT repeat or dump the context text verbatim. Summarize each step clearly.\n"
    "4. State verification steps and when to escalate to IT if mentioned in the context.\n"
    "5. Keep the total response focused and concise (under 250 words).\n"
    "6. Never suggest bypassing security controls or sharing passwords."
)

_FALLBACK_SYSTEM_INSTRUCTIONS = (
    "You are an enterprise IT support specialist at a corporate helpdesk.\n"
    "No specific internal knowledge-base article was found for this query.\n"
    "Provide safe, concise, general IT advice (4–6 steps). Do not invent company procedures, "
    "and advise the user to contact the internal IT support team if the issue persists."
)


# ── Public API ───────────────────────────────────────────────────────

async def generate_response(
    user_message: str,
    rag_context: Optional[str] = None,
) -> str:
    """
    Send *user_message* and optional *rag_context* to Ollama (Granite 3.2 2B)
    with strict token and temperature bounds to prevent timeouts.

    Parameters
    ----------
    user_message : str
        The raw text typed by the user in the chat UI.
    rag_context : Optional[str]
        Concise, formatted excerpts from the knowledge-base retriever.

    Returns
    -------
    str
        The model's generated reply, or a friendly error message if the call fails.
    """
    has_context = bool(rag_context and rag_context.strip())

    if has_context:
        system_content = _RAG_SYSTEM_INSTRUCTIONS
        user_content = (
            f"KNOWLEDGE BASE CONTEXT:\n"
            f"{rag_context.strip()}\n\n"
            f"USER IT SUPPORT ISSUE:\n"
            f"{user_message.strip()}\n\n"
            f"Provide a concise 4–6 step troubleshooting solution based on the context above:"
        )
    else:
        system_content = _FALLBACK_SYSTEM_INSTRUCTIONS
        user_content = user_message.strip()

    payload = {
        "model": OLLAMA_MODEL,
        "stream": False,
        "options": {
            "num_predict": OLLAMA_NUM_PREDICT,
            "temperature": OLLAMA_TEMPERATURE,
            "top_p": 0.9,
        },
        "messages": [
            {"role": "system", "content": system_content},
            {"role": "user", "content": user_content},
        ],
    }

    logger.info(
        "Calling Ollama | model=%s | has_rag_context=%s | num_predict=%d | temp=%.2f",
        OLLAMA_MODEL,
        has_context,
        OLLAMA_NUM_PREDICT,
        OLLAMA_TEMPERATURE,
    )

    t0 = time.perf_counter()

    try:
        async with httpx.AsyncClient(timeout=OLLAMA_TIMEOUT) as client:
            response = await client.post(_CHAT_ENDPOINT, json=payload)

        duration = time.perf_counter() - t0

        # ── Handle HTTP-level errors ──────────────────────────────────
        if response.status_code == 404:
            logger.error("Model not found: %s", OLLAMA_MODEL)
            return (
                f"⚠️ The AI model **{OLLAMA_MODEL}** is not available on this machine. "
                f"Please run: `ollama pull {OLLAMA_MODEL}`"
            )

        if response.status_code != 200:
            logger.error("Ollama returned HTTP %s: %s", response.status_code, response.text[:300])
            return (
                f"⚠️ The AI service returned an unexpected error (HTTP {response.status_code}). "
                "Please check the Ollama server logs."
            )

        # ── Parse response JSON ───────────────────────────────────────
        data = response.json()
        message = data.get("message", {})
        content = message.get("content", "").strip()

        if not content:
            logger.warning("Ollama returned empty content after %.2fs. Full response: %s", duration, data)
            return "⚠️ The AI model returned an empty response. Please try again."

        logger.info(
            "Ollama generation completed in %.2fs | chars=%d | model=%s",
            duration,
            len(content),
            OLLAMA_MODEL,
        )
        return content

    # ── Network / connectivity errors ────────────────────────────────
    except httpx.ConnectError:
        logger.error("Cannot connect to Ollama at %s (after %.2fs)", OLLAMA_BASE_URL, time.perf_counter() - t0)
        return (
            "🔌 Cannot connect to the Ollama server. "
            "Please make sure Ollama is running (`ollama serve`) and accessible at "
            f"`{OLLAMA_BASE_URL}`."
        )

    except httpx.TimeoutException:
        logger.error("Ollama request timed out after %ss", OLLAMA_TIMEOUT)
        return (
            f"⏱️ The AI model took longer than {OLLAMA_TIMEOUT} seconds to respond. "
            "The model may still be loading — please try again in a moment."
        )

    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        logger.error("Failed to parse Ollama response: %s", exc)
        return (
            "⚠️ Received an unexpected response format from the AI service. "
            "Please check the Ollama server logs."
        )

    except Exception as exc:  # noqa: BLE001
        logger.exception("Unexpected error calling Ollama: %s", exc)
        return (
            "⚠️ An unexpected error occurred while contacting the AI service. "
            "Please try again or contact your IT administrator."
        )
