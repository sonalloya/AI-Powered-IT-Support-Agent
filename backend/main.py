"""
AI-Powered IT Support Agent — FastAPI Backend
==============================================
Phase 5A/5B: Integrated Agentic Architecture & Escalation Pipeline
  - Health check endpoint (GET /api/health)
  - Ticket management endpoints:
      - GET /api/tickets
      - GET /api/tickets/{ticket_id}
  - Chat endpoint (POST /api/chat) with:
      1. Multi-turn in-memory session history & state tracking
      2. Post-troubleshooting Resolution Detection
      3. Support Ticket Generation upon ESCALATION_RECOMMENDED
      4. IT Issue Classification
      5. Out-of-scope interception
      6. Information Sufficiency Evaluation
      7. Category-Aware Semantic RAG Retrieval
      8. Semantic Relevance Guard
      9. Grounded IT Troubleshooting Generation
"""

import datetime
import logging
import os
import re
import time
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

# Agent modules
from backend.agent.classifier import classify_issue, IssueClassification
from backend.agent.followup import evaluate_sufficiency, FollowUpDecision
from backend.agent.resolution import evaluate_resolution, ResolutionDecision
from backend.agent.session import get_session_manager
from backend.agent.ticket import (
    SupportTicket,
    determine_priority,
    generate_ticket_id,
    generate_escalation_summary,
)
from backend.agent.ticket_store import get_ticket_store
from backend.agent.dashboard import (
    get_dashboard_stats,
    get_recent_tickets,
)
from backend.llm.ollama_client import generate_response
from backend.rag.retriever import (
    get_retriever,
    build_rag_context,
    OUT_OF_SCOPE_RESPONSE,
)

# ─────────────────────────────────────────────────────────────
# Environment
# ─────────────────────────────────────────────────────────────
from dotenv import load_dotenv
load_dotenv()

# ─────────────────────────────────────────────────────────────
# Logging
# ─────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%H:%M:%S",
)

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────
# Configuration
# ─────────────────────────────────────────────────────────────

AGENT_MIN_CONFIDENCE: float = float(
    os.getenv("AGENT_MIN_CONFIDENCE", "0.70")
)

AGENT_MAX_TROUBLESHOOTING_ATTEMPTS: int = int(
    os.getenv("AGENT_MAX_TROUBLESHOOTING_ATTEMPTS", "2")
)


# ─────────────────────────────────────────────────────────────
# FastAPI Application
# ─────────────────────────────────────────────────────────────

app = FastAPI(
    title="AI IT Support Agent API",
    description=(
        "Backend for the AI-Powered IT Support Agent. "
        "Full Agentic IT Support, Troubleshooting, and Automatic Escalation."
    ),
    version="0.5.2",
)


# ─────────────────────────────────────────────────────────────
# CORS
# ─────────────────────────────────────────────────────────────

cors_origins_str = os.getenv("CORS_ORIGINS", "http://127.0.0.1:8080,http://localhost:8080")
if cors_origins_str.strip() == "*":
    cors_origins = ["*"]
else:
    cors_origins = [origin.strip() for origin in cors_origins_str.split(",") if origin.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─────────────────────────────────────────────────────────────
# Global Exception Handler
# ─────────────────────────────────────────────────────────────

@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Fallback handler to prevent leaking raw tracebacks to clients."""
    logger.exception("Unhandled server error: %s", exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred. Please try again later."},
    )


# ─────────────────────────────────────────────────────────────
# Request / Response Schemas
# ─────────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    """Payload sent by the frontend for each user message."""

    message: str
    session_id: Optional[str] = "default"


class SourceMetadata(BaseModel):
    """Attribution metadata for retrieved knowledge-base chunks."""

    chunk_id: str
    source: str
    category: str
    section: str
    step: str
    similarity: float


class ChatResponse(BaseModel):
    """
    Payload returned to the frontend.
    """

    reply: str
    timestamp: str

    category: Optional[str] = None
    confidence: Optional[float] = None

    needs_followup: Optional[bool] = None

    resolution_status: Optional[str] = None

    escalation_recommended: Optional[bool] = None

    ticket_id: Optional[str] = None
    ticket_status: Optional[str] = None
    ticket_priority: Optional[str] = None
    escalation_summary: Optional[str] = None

    session_id: Optional[str] = None

    sources: Optional[list[SourceMetadata]] = None


class HealthResponse(BaseModel):
    """Simple liveness/readiness check payload."""

    status: str
    message: str
    timestamp: str


# ─────────────────────────────────────────────────────────────
# Health Endpoint
# ─────────────────────────────────────────────────────────────

@app.get(
    "/api/health",
    response_model=HealthResponse,
    tags=["Health"],
)
async def health_check():
    """
    GET /api/health
    """

    return HealthResponse(
        status="ok",
        message="AI IT Support Agent backend is running.",
        timestamp=datetime.datetime.utcnow().isoformat() + "Z",
    )


# ─────────────────────────────────────────────────────────────
# Ticket List Endpoint
# ─────────────────────────────────────────────────────────────

@app.get(
    "/api/tickets",
    response_model=list[SupportTicket],
    tags=["Tickets"],
)
async def list_tickets_endpoint():
    """
    GET /api/tickets

    Retrieve all locally stored support tickets.
    """

    ticket_store = get_ticket_store()

    return ticket_store.list_tickets()


# ─────────────────────────────────────────────────────────────
# Single Ticket Endpoint
# ─────────────────────────────────────────────────────────────

@app.get(
    "/api/tickets/{ticket_id}",
    response_model=SupportTicket,
    tags=["Tickets"],
)
async def get_ticket_endpoint(ticket_id: str):
    """
    GET /api/tickets/{ticket_id}

    Retrieve a specific support ticket.
    """
    clean_id = ticket_id.strip()
    if not re.match(r"^IT-\d{4}-\d{6}$", clean_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid ticket ID format. Expected format: IT-YYYY-NNNNNN",
        )

    ticket_store = get_ticket_store()
    ticket = ticket_store.get_ticket(clean_id)

    if not ticket:
        raise HTTPException(
            status_code=404,
            detail=f"Ticket '{ticket_id}' not found.",
        )

    return ticket


# ─────────────────────────────────────────────────────────────
# Dashboard Endpoints
# ─────────────────────────────────────────────────────────────

@app.get("/api/dashboard/stats", tags=["Dashboard"])
async def dashboard_stats_endpoint():
    """
    GET /api/dashboard/stats
    ------------------------
    Retrieve deterministic aggregate ticket statistics.
    """
    return get_dashboard_stats()


@app.get("/api/dashboard/recent-tickets", tags=["Dashboard"])
async def dashboard_recent_tickets_endpoint(
    limit: int = 10,
    category: Optional[str] = None,
    priority: Optional[str] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
):
    """
    GET /api/dashboard/recent-tickets
    ---------------------------------
    Retrieve recently created support tickets with optional filtering.
    """
    if limit < 1 or limit > 100:
        raise HTTPException(
            status_code=400,
            detail="Limit must be between 1 and 100.",
        )

    if priority and priority.upper() not in ("ALL", "HIGH", "MEDIUM", "LOW"):
        raise HTTPException(
            status_code=400,
            detail="Invalid priority filter value.",
        )

    if status and status.upper() not in ("ALL", "OPEN", "IN_PROGRESS", "CLOSED"):
        raise HTTPException(
            status_code=400,
            detail="Invalid status filter value.",
        )

    if category and (len(category) > 100 or not re.match(r"^[a-zA-Z0-9_\-\s]+$", category)):
        raise HTTPException(
            status_code=400,
            detail="Invalid category filter value.",
        )

    if search and len(search) > 100:
        raise HTTPException(
            status_code=400,
            detail="Search query is too long.",
        )

    return get_recent_tickets(
        limit=limit,
        category=category,
        priority=priority,
        status=status,
        search=search,
    )

# Main Chat Endpoint
# ─────────────────────────────────────────────────────────────

@app.post(
    "/api/chat",
    response_model=ChatResponse,
    tags=["Chat"],
)
async def chat(request: ChatRequest):
    """
    POST /api/chat

    Full Agentic Request Pipeline:

    Active troubleshooting session:
        1. Resolution detection
        2. RESOLVED
        3. ESCALATION_RECOMMENDED
        4. STILL_TROUBLESHOOTING

    New query:
        1. Classification
        2. Follow-up check
        3. RAG retrieval
        4. Relevance guard
        5. Granite generation
    """

    req_start = time.perf_counter()

    # ─────────────────────────────────────────────────────────
    # Validate Request
    # ─────────────────────────────────────────────────────────

    if not request.message or not request.message.strip():
        raise HTTPException(
            status_code=422,
            detail="Message cannot be empty.",
        )

    if len(request.message) > 4000:
        raise HTTPException(
            status_code=422,
            detail="Message is too long. Maximum allowed length is 4000 characters.",
        )

    session_id = (request.session_id or "default").strip()
    if not re.match(r"^[a-zA-Z0-9_\-]+$", session_id) or len(session_id) > 100:
        raise HTTPException(
            status_code=422,
            detail="Invalid session_id format. Must be alphanumeric, underscores, or dashes (max 100 chars).",
        )

    clean_message = request.message.strip()

    session_mgr = get_session_manager()

    ticket_store = get_ticket_store()

    meta = session_mgr.get_metadata(session_id)

    msg_preview = (
        clean_message[:60] + "…"
        if len(clean_message) > 60
        else clean_message
    )

    logger.info(
        "Received chat request [session=%s] (len=%d): '%s'",
        session_id,
        len(clean_message),
        msg_preview,
    )


    # =========================================================
    # BRANCH A
    # Post-Troubleshooting Feedback
    # =========================================================

    if session_mgr.has_active_troubleshooting(session_id):

        t_res_start = time.perf_counter()

        resolution: ResolutionDecision = await evaluate_resolution(
            user_feedback=clean_message,
            original_issue=meta.get("original_issue"),
            category=meta.get("category"),
            previous_guidance=meta.get(
                "last_troubleshooting_guidance"
            ),
            troubleshooting_cycles=meta.get(
                "troubleshooting_cycles",
                1,
            ),
            conversation_history=session_mgr.get_history(
                session_id
            ),
        )

        res_duration = time.perf_counter() - t_res_start


        # ─────────────────────────────────────────────────────
        # CASE 1 — RESOLVED
        # ─────────────────────────────────────────────────────

        if resolution.status == "RESOLVED":

            total_duration = (
                time.perf_counter() - req_start
            )

            reply_text = (
                "Great! I am glad to hear the issue has been resolved. "
                "Please feel free to reach out if you experience any "
                "other technical problems!"
            )

            session_mgr.add_message(
                session_id,
                "user",
                clean_message,
                category=meta.get("category"),
            )

            session_mgr.add_message(
                session_id,
                "assistant",
                reply_text,
                category=meta.get("category"),
                needs_followup=False,
                resolution_status="RESOLVED",
            )

            logger.info(
                "[PERFORMANCE] resolution=%.2fs | total=%.2fs | status=RESOLVED",
                res_duration,
                total_duration,
            )

            return ChatResponse(
                reply=reply_text,
                timestamp=datetime.datetime.utcnow().isoformat() + "Z",
                category=meta.get("category"),
                confidence=resolution.confidence,
                needs_followup=False,
                resolution_status="RESOLVED",
                escalation_recommended=False,
                session_id=session_id,
                sources=None,
            )


        # ─────────────────────────────────────────────────────
        # CASE 2 — ESCALATION
        # ─────────────────────────────────────────────────────

        is_escalated = (
            resolution.status == "ESCALATION_RECOMMENDED"
            or meta.get(
                "troubleshooting_cycles",
                1,
            ) >= AGENT_MAX_TROUBLESHOOTING_ATTEMPTS
        )

        if is_escalated:

            t_ticket_start = time.perf_counter()


            # ─────────────────────────────────────────────
            # Duplicate Ticket Protection
            # ─────────────────────────────────────────────

            existing_ticket_id = (
                session_mgr.get_active_ticket_id(session_id)
            )

            if existing_ticket_id:

                existing_ticket = ticket_store.get_ticket(
                    existing_ticket_id
                )

                if existing_ticket:

                    total_duration = (
                        time.perf_counter() - req_start
                    )

                    reply_text = (
                        "Your issue has already been escalated "
                        "to the IT support team.\n\n"
                        f"• **Ticket ID**: `{existing_ticket.ticket_id}`\n"
                        f"• **Priority**: `{existing_ticket.priority}`\n"
                        f"• **Status**: `{existing_ticket.status}`\n\n"
                        "The support team is reviewing your request."
                    )

                    logger.info(
                        "[TICKET] Returning existing active ticket '%s'",
                        existing_ticket_id,
                    )

                    return ChatResponse(
                        reply=reply_text,
                        timestamp=(
                            datetime.datetime.utcnow().isoformat()
                            + "Z"
                        ),
                        category=existing_ticket.category,
                        confidence=resolution.confidence,
                        needs_followup=False,
                        resolution_status=(
                            "ESCALATION_RECOMMENDED"
                        ),
                        escalation_recommended=True,
                        ticket_id=existing_ticket.ticket_id,
                        ticket_status=existing_ticket.status,
                        ticket_priority=existing_ticket.priority,
                        escalation_summary=(
                            existing_ticket.conversation_summary
                        ),
                        session_id=session_id,
                        sources=None,
                    )


            logger.info(
                "[TICKET] Creating support ticket..."
            )


            # ─────────────────────────────────────────────
            # Record User Turn
            # ─────────────────────────────────────────────

            session_mgr.add_message(
                session_id,
                "user",
                clean_message,
                category=meta.get("category"),
            )


            # ─────────────────────────────────────────────
            # Extract Attempts
            # ─────────────────────────────────────────────

            attempts = session_mgr.extract_attempted_steps(
                session_id
            )

            cat_name = (
                meta.get("category")
                or "General IT"
            )

            orig_issue = (
                meta.get("original_issue")
                or clean_message
            )

            priority = determine_priority(
                cat_name,
                clean_message,
                attempts,
                orig_issue,
            )


            # ─────────────────────────────────────────────
            # Generate Escalation Summary
            # ─────────────────────────────────────────────

            t_sum_start = time.perf_counter()

            summary_obj = await generate_escalation_summary(
                category=cat_name,
                original_issue=orig_issue,
                troubleshooting_attempts=attempts,
                escalation_reason=(
                    resolution.escalation_reason
                    or "Issue unresolved after troubleshooting."
                ),
                conversation_history=session_mgr.get_history(
                    session_id
                ),
            )

            sum_duration = (
                time.perf_counter() - t_sum_start
            )


            # ─────────────────────────────────────────────
            # Generate Ticket
            # ─────────────────────────────────────────────

            ticket_id = generate_ticket_id()

            ticket = SupportTicket(
                ticket_id=ticket_id,
                category=cat_name,
                priority=priority,
                title=f"{cat_name} Issue - Escalation",
                description=orig_issue,
                troubleshooting_attempts=attempts,
                resolution_status=(
                    "ESCALATION_RECOMMENDED"
                ),
                escalation_reason=(
                    resolution.escalation_reason
                    or "Multiple troubleshooting attempts "
                       "completed without resolution."
                ),
                conversation_summary=summary_obj.summary,
                status="OPEN",
                created_at=(
                    datetime.datetime.utcnow().isoformat()
                    + "Z"
                ),
            )


            ticket_store.create_ticket(ticket)

            logger.info(
                "[TICKET] Created ticket_id=%s",
                ticket.ticket_id,
            )

            session_mgr.set_active_ticket_id(
                session_id,
                ticket_id,
            )

            ticket_gen_duration = (
                time.perf_counter() - t_ticket_start
            )

            total_duration = (
                time.perf_counter() - req_start
            )


            # ─────────────────────────────────────────────
            # Escalation Response
            # ─────────────────────────────────────────────

            reply_text = (
                "Your issue could not be resolved through the "
                "available troubleshooting steps, so I have "
                "escalated it to the IT support team.\n\n"
                f"• **Ticket ID**: `{ticket.ticket_id}`\n"
                f"• **Priority**: `{ticket.priority}`\n"
                f"• **Status**: `{ticket.status}`\n\n"
                "The support team can use this ticket and "
                "troubleshooting history to continue the investigation."
            )


            session_mgr.add_message(
                session_id,
                "assistant",
                reply_text,
                category=cat_name,
                needs_followup=False,
                resolution_status=(
                    "ESCALATION_RECOMMENDED"
                ),
            )


            logger.info(
                "[PERFORMANCE] resolution=%.2fs | "
                "summary=%.2fs | ticket_gen=%.2fs | "
                "total=%.2fs | ticket_id=%s",
                res_duration,
                sum_duration,
                ticket_gen_duration,
                total_duration,
                ticket.ticket_id,
            )


            return ChatResponse(
                reply=reply_text,
                timestamp=(
                    datetime.datetime.utcnow().isoformat()
                    + "Z"
                ),
                category=ticket.category,
                confidence=resolution.confidence,
                needs_followup=False,
                resolution_status=(
                    "ESCALATION_RECOMMENDED"
                ),
                escalation_recommended=True,
                ticket_id=ticket.ticket_id,
                ticket_status=ticket.status,
                ticket_priority=ticket.priority,
                escalation_summary=(
                    ticket.conversation_summary
                ),
                session_id=session_id,
                sources=None,
            )


        # ─────────────────────────────────────────────────────
        # CASE 3 — STILL TROUBLESHOOTING
        # ─────────────────────────────────────────────────────

        logger.info(
            "[RESOLUTION] Still troubleshooting "
            "(cycle %d) -> Retrieving further guidance",
            meta.get("troubleshooting_cycles", 1),
        )

        contextualized_query = (
            f"{meta.get('original_issue', '')} "
            f"(Feedback: {clean_message})"
        )


    # =========================================================
    # BRANCH B
    # Initial / New Query
    # =========================================================

    else:

        contextualized_query = (
            session_mgr.get_contextualized_query(
                session_id,
                clean_message,
            )
        )


    # =========================================================
    # STEP 1 — IT ISSUE CLASSIFICATION
    # =========================================================

    t_class_start = time.perf_counter()


    # Active troubleshooting:
    # Preserve original category.

    if (
        session_mgr.has_active_troubleshooting(session_id)
        and meta.get("category")
    ):

        classification = IssueClassification(
            category=meta.get("category"),
            confidence=float(
                meta.get(
                    "category_confidence",
                    0.98,
                )
            ),
            reason=(
                "Category preserved from active "
                "troubleshooting session."
            ),
        )

        logger.info(
            "[CLASSIFIER] Active troubleshooting session | "
            "preserving category=%s | confidence=%.2f",
            classification.category,
            classification.confidence,
        )


    # New conversation:
    # Run classifier normally.

    else:
        from backend.agent.followup import get_vague_it_question
        vague_q = get_vague_it_question(clean_message)
        if vague_q:
            classification = IssueClassification(
                category="Unknown",
                confidence=0.5,
                reason="Vague IT query detected: broad context without specific category."
            )
        else:
            classification = await classify_issue(
                contextualized_query
            )


    class_duration = (
        time.perf_counter() - t_class_start
    )

    logger.info(
        "[CLASSIFIER] category=%s | confidence=%.2f | "
        "reason='%s' | duration=%.2fs",
        classification.category,
        classification.confidence,
        classification.reason,
        class_duration,
    )


    # =========================================================
    # STEP 2 — UNKNOWN CATEGORY INTERCEPTION
    # =========================================================

    if (
        classification.category == "Unknown"
        and classification.confidence
        >= AGENT_MIN_CONFIDENCE
    ):

        total_duration = (
            time.perf_counter() - req_start
        )

        logger.info(
            "[CLASSIFIER] Intercepted Unknown query "
            "(confidence=%.2f) | Returning OUT_OF_SCOPE_RESPONSE",
            classification.confidence,
        )

        session_mgr.add_message(
            session_id,
            "user",
            clean_message,
            category=classification.category,
        )

        session_mgr.add_message(
            session_id,
            "assistant",
            OUT_OF_SCOPE_RESPONSE,
            category=classification.category,
            needs_followup=False,
        )

        return ChatResponse(
            reply=OUT_OF_SCOPE_RESPONSE,
            timestamp=(
                datetime.datetime.utcnow().isoformat()
                + "Z"
            ),
            category=classification.category,
            confidence=classification.confidence,
            needs_followup=False,
            session_id=session_id,
            sources=None,
        )


    # =========================================================
    # STEP 3 — INFORMATION SUFFICIENCY CHECK
    # =========================================================

    t_fol_start = time.perf_counter()

    followup_decision: FollowUpDecision = (
        await evaluate_sufficiency(
            clean_message,
            category=classification.category,
            contextualized_query=contextualized_query,
        )
    )

    fol_duration = (
        time.perf_counter() - t_fol_start
    )


    if (
        followup_decision.needs_followup
        and followup_decision.question
    ):

        total_duration = (
            time.perf_counter() - req_start
        )

        session_mgr.add_message(
            session_id,
            "user",
            clean_message,
            category=classification.category,
        )

        session_mgr.add_message(
            session_id,
            "assistant",
            followup_decision.question,
            category=classification.category,
            needs_followup=True,
        )

        return ChatResponse(
            reply=followup_decision.question,
            timestamp=(
                datetime.datetime.utcnow().isoformat()
                + "Z"
            ),
            category=classification.category,
            confidence=classification.confidence,
            needs_followup=True,
            session_id=session_id,
            sources=None,
        )


    # =========================================================
    # STEP 4 — CATEGORY-AWARE RAG RETRIEVAL
    # =========================================================

    effective_category: Optional[str] = (
        classification.category
        if (
            classification.confidence
            >= AGENT_MIN_CONFIDENCE
            and classification.category != "Unknown"
        )
        else None
    )


    t_ret_start = time.perf_counter()

    retriever = get_retriever()

    retrieved_chunks, is_relevant, top_similarity = (
        retriever.retrieve_with_relevance_guard(
            contextualized_query,
            category=effective_category,
        )
    )

    retrieval_duration = (
        time.perf_counter() - t_ret_start
    )


    # =========================================================
    # STEP 5 — RAG RELEVANCE GUARD
    # =========================================================

    if not is_relevant:

        total_duration = (
            time.perf_counter() - req_start
        )

        session_mgr.add_message(
            session_id,
            "user",
            clean_message,
            category=classification.category,
        )

        session_mgr.add_message(
            session_id,
            "assistant",
            OUT_OF_SCOPE_RESPONSE,
            category=classification.category,
            needs_followup=False,
        )

        return ChatResponse(
            reply=OUT_OF_SCOPE_RESPONSE,
            timestamp=(
                datetime.datetime.utcnow().isoformat()
                + "Z"
            ),
            category=classification.category,
            confidence=classification.confidence,
            needs_followup=False,
            session_id=session_id,
            sources=None,
        )


    logger.info(
        "[RELEVANCE GUARD] ACCEPTED | "
        "Proceeding to Granite generation"
    )


    # =========================================================
    # STEP 6 — GROUNDED GENERATION WITH GRANITE
    # =========================================================

    rag_context = build_rag_context(
        retrieved_chunks
    )


    sources_list = [
        SourceMetadata(
            chunk_id=c.chunk_id,
            source=c.source,
            category=c.category,
            section=c.section,
            step=c.step,
            similarity=c.similarity,
        )
        for c in retrieved_chunks
    ]


    t_llm_start = time.perf_counter()

    reply = await generate_response(
        contextualized_query,
        rag_context=rag_context,
    )

    llm_duration = (
        time.perf_counter() - t_llm_start
    )


    total_duration = (
        time.perf_counter() - req_start
    )


    logger.info(
        "[PERFORMANCE] classification=%.2fs | "
        "followup=%.2fs | retrieval=%.3fs | "
        "generation=%.2fs | total=%.2fs | reply_len=%d",
        class_duration,
        fol_duration,
        retrieval_duration,
        llm_duration,
        total_duration,
        len(reply),
    )


    # =========================================================
    # SAVE CONVERSATION STATE
    # =========================================================

    session_mgr.add_message(
        session_id,
        "user",
        clean_message,
        category=classification.category,
    )


    session_mgr.add_message(
        session_id,
        "assistant",
        reply,
        category=classification.category,
        needs_followup=False,
        resolution_status="STILL_TROUBLESHOOTING",
    )


    session_mgr.record_troubleshooting_provided(
        session_id,
        classification.category,
        clean_message,
        guidance=reply,
    )


    # =========================================================
    # RETURN RESPONSE
    # =========================================================

    return ChatResponse(
        reply=reply,
        timestamp=(
            datetime.datetime.utcnow().isoformat()
            + "Z"
        ),
        category=classification.category,
        confidence=classification.confidence,
        needs_followup=False,
        resolution_status="STILL_TROUBLESHOOTING",
        escalation_recommended=False,
        session_id=session_id,
        sources=(
            sources_list
            if sources_list
            else None
        ),
    )


# ─────────────────────────────────────────────────────────────
# Dev Entry Point
# ─────────────────────────────────────────────────────────────

if __name__ == "__main__":

    import uvicorn

    uvicorn.run(
        "backend.main:app",
        host="0.0.0.0",
        port=8000,
        reload=False,
    )