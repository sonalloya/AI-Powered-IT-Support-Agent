"""
backend/rag/chunker.py
======================
Converts loaded Documents into smaller, semantically meaningful Chunk objects
that preserve the heading hierarchy of the knowledge-base Markdown files.

Chunking strategy
-----------------
The knowledge-base documents were authored with a deliberate heading structure:

    # Document Title
    ## Major Section  (Overview, Common Symptoms, Troubleshooting Steps, …)
    ### Step N — Description   (numbered troubleshooting steps)

The chunker exploits this structure in three passes:

    Pass 1 — Heading parse
        Scan the document for H1 (#), H2 (##), and H3 (###) headings and
        record the content that belongs to each heading.

    Pass 2 — Chunk assembly
        • H1  → provides the document title (not a chunk on its own).
        • H2  → becomes a chunk when it has no H3 children, OR its
                 introductory content (text before the first H3) is non-trivial.
        • H3  → always becomes its own chunk; the parent H2 heading is
                 prepended so the chunk is self-contained.

    Pass 3 — Size safety
        Any chunk whose content exceeds MAX_CHUNK_CHARS is split into
        overlapping sub-chunks of roughly MAX_CHUNK_CHARS characters,
        with OVERLAP_CHARS of overlap at each boundary.

Chunk metadata
--------------
Every Chunk carries a metadata dict with:

    source      filename,         e.g. "vpn_troubleshooting.md"
    category    inferred label,   e.g. "VPN"
    title       document H1,      e.g. "VPN Troubleshooting"
    section     H2 heading,       e.g. "Troubleshooting Steps"
    step        H3 heading,       e.g. "Step 3 — Restart the VPN Client"
                (empty string when the chunk comes from an H2 section with no H3)
    chunk_id    unique ID,        e.g. "vpn_troubleshooting_003"

No external dependencies — only Python standard library (re, dataclasses).

Public API
----------
    from backend.rag.chunker import chunk_document, chunk_all_documents, Chunk

    chunks = chunk_all_documents(docs)
"""

import re
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from .document_loader import Document

logger = logging.getLogger(__name__)

# ── Configurable constants ────────────────────────────────────────────────────
# Adjust these to tune chunk quality for the embedding model used in Phase 3C.

MAX_CHUNK_CHARS: int = 1500   # Hard upper limit; chunks above this are split further.
OVERLAP_CHARS:   int = 150    # Characters of overlap between split sub-chunks.
MIN_CHUNK_CHARS: int = 80     # Sections shorter than this are merged upward.


# ── Data model ────────────────────────────────────────────────────────────────

@dataclass
class Chunk:
    """
    A single retrievable unit of knowledge extracted from a Document.

    Attributes
    ----------
    content : str
        The text that will be embedded and shown to the LLM.
        Includes the relevant heading(s) so the chunk is self-contained.
    metadata : dict
        Structured information about where this chunk came from.
        All values are JSON-serialisable (str / int).
    """
    content:  str
    metadata: dict = field(default_factory=dict)

    def preview(self, chars: int = 200) -> str:
        """Return a short preview of the chunk content for logging/debugging."""
        text = self.content.strip()
        return text[:chars] + ("…" if len(text) > chars else "")


# ── Internal helpers ──────────────────────────────────────────────────────────

@dataclass
class _RawSection:
    """
    Intermediate representation of a parsed heading + its immediate content.
    'Immediate content' means text between this heading and the next heading
    of ANY level.
    """
    level:   int   # 1, 2, or 3
    heading: str   # heading text without the # prefix
    content: str   # text immediately following the heading line


def _parse_sections(text: str) -> list[_RawSection]:
    """
    Parse a Markdown document into a flat list of (level, heading, content)
    tuples by scanning for H1–H3 headings.

    Content for each section is defined as all text between the end of
    the heading line and the start of the next heading line (any level).

    Preamble text that appears before the first heading is attached to a
    synthetic level-0 section and is excluded from chunking.
    """
    # Match lines that START a heading (levels 1–3 only).
    # We deliberately ignore H4+ to avoid overly-granular splits.
    heading_re = re.compile(r'^(#{1,3})\s+(.+)$', re.MULTILINE)

    matches = list(heading_re.finditer(text))

    if not matches:
        # Document has no headings — treat the whole text as one section
        return [_RawSection(level=2, heading="Content", content=text.strip())]

    sections: list[_RawSection] = []

    for i, m in enumerate(matches):
        level   = len(m.group(1))         # number of # characters
        heading = m.group(2).strip()

        # Content runs from end of this heading line to start of next heading
        content_start = m.end()
        content_end   = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        content       = text[content_start:content_end].strip()

        sections.append(_RawSection(level=level, heading=heading, content=content))

    return sections


def _split_large_text(
    text: str,
    source_heading: str,
    max_chars: int = MAX_CHUNK_CHARS,
    overlap:   int = OVERLAP_CHARS,
) -> list[str]:
    """
    Split a text block that exceeds max_chars into overlapping sub-chunks.

    Each sub-chunk is prefixed with `source_heading` so it remains
    self-contained if retrieved individually.

    Strategy:
        1. Try to split at paragraph boundaries (blank lines) first.
        2. If a paragraph is itself too large, split at sentence boundaries.
        3. Fall back to hard character splits only as a last resort.

    Parameters
    ----------
    text         : Text to split (should already be clean, no leading heading).
    source_heading : Heading string to prepend to each sub-chunk.
    max_chars    : Maximum characters per sub-chunk.
    overlap      : Characters of overlap between consecutive sub-chunks.
    """
    if len(text) <= max_chars:
        return [text]

    sub_chunks: list[str] = []
    # Split into paragraphs first (blank-line separated blocks)
    paragraphs = [p.strip() for p in re.split(r'\n{2,}', text) if p.strip()]

    current: list[str] = []
    current_len = 0

    for para in paragraphs:
        para_len = len(para)

        if current_len + para_len + 2 <= max_chars:
            # Paragraph fits into current sub-chunk
            current.append(para)
            current_len += para_len + 2
        else:
            # Flush current accumulation
            if current:
                sub_chunks.append("\n\n".join(current))

            if para_len <= max_chars:
                # Start fresh with this paragraph
                current = [para]
                current_len = para_len
            else:
                # Paragraph is itself too large — split by sentences
                sentences = re.split(r'(?<=[.!?])\s+', para)
                sent_chunk: list[str] = []
                sent_len = 0
                for sent in sentences:
                    if sent_len + len(sent) + 1 <= max_chars:
                        sent_chunk.append(sent)
                        sent_len += len(sent) + 1
                    else:
                        if sent_chunk:
                            sub_chunks.append(" ".join(sent_chunk))
                        sent_chunk = [sent]
                        sent_len = len(sent)
                if sent_chunk:
                    sub_chunks.append(" ".join(sent_chunk))
                current = []
                current_len = 0

    if current:
        sub_chunks.append("\n\n".join(current))

    # Apply overlap: append the tail of chunk[i] to the head of chunk[i+1]
    if overlap > 0 and len(sub_chunks) > 1:
        overlapped: list[str] = [sub_chunks[0]]
        for i in range(1, len(sub_chunks)):
            tail = sub_chunks[i - 1][-overlap:]
            overlapped.append(tail + "\n\n" + sub_chunks[i])
        sub_chunks = overlapped

    return sub_chunks


def _build_chunk_content(
    doc_title:    str,
    section_h2:   str,
    step_h3:      str,
    body:         str,
) -> str:
    """
    Compose the final chunk text by prepending breadcrumb headings.

    Format:
        ## <section_h2>

        [### <step_h3>]

        <body>

    Including the heading(s) in the chunk text means a chunk retrieved
    from a vector store is self-contained — the reader (LLM) knows exactly
    which section and step the text belongs to without needing extra context.
    """
    lines: list[str] = []

    if section_h2:
        lines.append(f"## {section_h2}")
        lines.append("")

    if step_h3:
        lines.append(f"### {step_h3}")
        lines.append("")

    lines.append(body)

    return "\n".join(lines).strip()


# ── Public API ────────────────────────────────────────────────────────────────

def chunk_document(doc: Document) -> list[Chunk]:
    """
    Convert a single Document into a list of Chunk objects.

    The function respects the H1 → H2 → H3 heading hierarchy present in
    the knowledge-base documents.  See module docstring for full strategy.

    Parameters
    ----------
    doc : Document
        A loaded document from document_loader.load_documents().

    Returns
    -------
    list[Chunk]
        Ordered list of chunks.  Each chunk carries complete metadata.
    """
    source_stem = Path(doc.source).stem     # "vpn_troubleshooting"
    sections    = _parse_sections(doc.content)

    chunks: list[Chunk] = []
    chunk_counter = 0                        # monotonic counter within this document

    # ── Track heading context ─────────────────────────────────────────────
    current_h2: str = ""                     # most recent ## heading
    pending_h2_body: str = ""               # text under ## before first ###

    def _flush_pending_h2():
        """Emit a chunk for H2 introductory text accumulated before any H3."""
        nonlocal pending_h2_body, chunk_counter
        body = pending_h2_body.strip()
        if not body or len(body) < MIN_CHUNK_CHARS:
            pending_h2_body = ""
            return

        sub_texts = _split_large_text(body, source_heading=f"## {current_h2}")

        for idx, sub in enumerate(sub_texts):
            chunk_counter += 1
            chunk_id = f"{source_stem}_{chunk_counter:03d}"
            content  = _build_chunk_content(
                doc_title=doc.title,
                section_h2=current_h2,
                step_h3="",
                body=sub,
            )
            chunks.append(Chunk(
                content=content,
                metadata={
                    "source":    doc.source,
                    "category":  doc.category,
                    "title":     doc.title,
                    "section":   current_h2,
                    "step":      "",
                    "chunk_id":  chunk_id,
                    "sub_index": idx,        # 0 for unsplit chunks
                },
            ))

        pending_h2_body = ""

    # ── Process each parsed section ───────────────────────────────────────
    for sec in sections:

        if sec.level == 1:
            # H1 is the document title — already captured in doc.title.
            # Any preamble text (front-matter like **Issue Category:**) is
            # attached as the H1 body; we skip it as it is metadata, not
            # troubleshooting content.
            continue

        if sec.level == 2:
            # Flush any H2 intro content from the previous section before
            # starting a new H2 section.
            _flush_pending_h2()
            current_h2   = sec.heading
            pending_h2_body = sec.content   # may be "" if H3s follow immediately

        elif sec.level == 3:
            # Before creating the H3 chunk, flush any H2 intro body
            # (text between ## heading and first ###).
            _flush_pending_h2()

            body = sec.content.strip()
            if not body:
                logger.debug("Skipping empty H3 section: %s > %s", current_h2, sec.heading)
                continue

            sub_texts = _split_large_text(body, source_heading=f"### {sec.heading}")

            for idx, sub in enumerate(sub_texts):
                chunk_counter += 1
                chunk_id = f"{source_stem}_{chunk_counter:03d}"
                content  = _build_chunk_content(
                    doc_title=doc.title,
                    section_h2=current_h2,
                    step_h3=sec.heading,
                    body=sub,
                )
                chunks.append(Chunk(
                    content=content,
                    metadata={
                        "source":    doc.source,
                        "category":  doc.category,
                        "title":     doc.title,
                        "section":   current_h2,
                        "step":      sec.heading,
                        "chunk_id":  chunk_id,
                        "sub_index": idx,
                    },
                ))

    # Flush any remaining H2 content at end of document
    _flush_pending_h2()

    logger.info("Chunked %-40s  →  %d chunk(s)", doc.source, len(chunks))
    return chunks


def chunk_all_documents(documents: list[Document]) -> list[Chunk]:
    """
    Chunk every document in the provided list and return a flat list of Chunks.

    Parameters
    ----------
    documents : list[Document]
        Output of document_loader.load_documents().

    Returns
    -------
    list[Chunk]
        All chunks from all documents, in document order.
    """
    all_chunks: list[Chunk] = []
    for doc in documents:
        all_chunks.extend(chunk_document(doc))

    logger.info(
        "Chunker complete: %d document(s) → %d total chunk(s)",
        len(documents),
        len(all_chunks),
    )
    return all_chunks
