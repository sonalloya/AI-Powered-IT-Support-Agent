"""
backend/rag/test_ingestion.py
=============================
Standalone validation script for the Phase 3B ingestion pipeline.

What it tests
-------------
1. Document discovery — all .md files in knowledge_base/ are found.
2. Document loading   — files are read correctly (UTF-8, title, category).
3. Chunking           — every document produces meaningful chunks.
4. Chunk metadata     — every chunk has all required metadata fields.
5. Sample output      — prints human-readable chunk previews.

What it does NOT do
-------------------
- Does NOT call an LLM.
- Does NOT create or modify a vector database.
- Does NOT modify any knowledge-base files.

Usage
-----
Run from the project root:

    python -m backend.rag.test_ingestion

Or directly (Python will add the project root to sys.path automatically
because of the __main__ guard at the bottom):

    python backend/rag/test_ingestion.py
"""

import sys
import logging
from pathlib import Path
from collections import defaultdict

# ── Ensure the project root is on sys.path so imports resolve correctly ──────
# This allows the script to be run directly (python backend/rag/test_ingestion.py)
# as well as via -m (python -m backend.rag.test_ingestion).
_THIS_FILE    = Path(__file__).resolve()
_PROJECT_ROOT = _THIS_FILE.parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from backend.rag.document_loader import load_documents, Document
from backend.rag.chunker import chunk_all_documents, Chunk

# ── Logging — visible in the terminal when the script runs ───────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("test_ingestion")

# ── Required metadata fields ─────────────────────────────────────────────────
REQUIRED_METADATA_FIELDS = {"source", "category", "title", "section", "step", "chunk_id"}

# ── Visual helpers ────────────────────────────────────────────────────────────
DIVIDER       = "─" * 72
THICK_DIVIDER = "═" * 72

def _header(title: str) -> None:
    print(f"\n{THICK_DIVIDER}")
    print(f"  {title}")
    print(THICK_DIVIDER)

def _section(title: str) -> None:
    print(f"\n{DIVIDER}")
    print(f"  {title}")
    print(DIVIDER)


# ── Validation helpers ────────────────────────────────────────────────────────

def _validate_documents(docs: list[Document]) -> bool:
    """Check that every document has the expected fields populated."""
    ok = True
    for doc in docs:
        if not doc.source:
            logger.error("Document missing 'source': %r", doc)
            ok = False
        if not doc.category:
            logger.error("Document '%s' missing 'category'", doc.source)
            ok = False
        if not doc.content:
            logger.error("Document '%s' has empty content", doc.source)
            ok = False
        if not doc.title:
            logger.warning("Document '%s' has no H1 title (may be expected for README)", doc.source)
    return ok


def _validate_chunks(chunks: list[Chunk]) -> bool:
    """Check that every chunk has all required metadata fields and non-empty content."""
    ok = True
    for chunk in chunks:
        missing = REQUIRED_METADATA_FIELDS - set(chunk.metadata.keys())
        if missing:
            logger.error(
                "Chunk '%s' is missing metadata fields: %s",
                chunk.metadata.get("chunk_id", "?"),
                missing,
            )
            ok = False
        if not chunk.content or not chunk.content.strip():
            logger.error(
                "Chunk '%s' has empty content",
                chunk.metadata.get("chunk_id", "?"),
            )
            ok = False
    return ok


# ── Main test routine ─────────────────────────────────────────────────────────

def run_tests() -> int:
    """
    Run the full ingestion test suite.

    Returns
    -------
    int
        0 if all checks pass, 1 if any check fails.
    """
    _header("AI IT Support Agent — Phase 3B: Ingestion Pipeline Test")
    print(f"  Project root : {_PROJECT_ROOT}")
    all_passed = True

    # ── Step 1: Load documents ────────────────────────────────────────────────
    _section("Step 1 — Document Loading")

    docs = load_documents()

    if not docs:
        logger.error("No documents loaded. Check that knowledge_base/ exists and contains .md files.")
        return 1

    print(f"\n  ✅ Documents loaded: {len(docs)}\n")
    print(f"  {'Filename':<45} {'Category':<25} {'Title'}")
    print(f"  {'-'*45} {'-'*25} {'-'*30}")
    for doc in docs:
        print(f"  {doc.source:<45} {doc.category:<25} {doc.title or '(no H1 title)'}")

    doc_ok = _validate_documents(docs)
    if not doc_ok:
        all_passed = False
        print("\n  ❌ Document validation FAILED — see log above.")
    else:
        print("\n  ✅ Document validation passed.")

    # ── Step 2: Chunk all documents ───────────────────────────────────────────
    _section("Step 2 — Chunking")

    chunks = chunk_all_documents(docs)

    if not chunks:
        logger.error("Chunker produced zero chunks.")
        return 1

    print(f"\n  ✅ Total chunks produced: {len(chunks)}\n")

    chunk_ok = _validate_chunks(chunks)
    if not chunk_ok:
        all_passed = False
        print("\n  ❌ Chunk metadata validation FAILED — see log above.")
    else:
        print("  ✅ All chunks have complete metadata.")

    # ── Step 3: Summary grouped by source ────────────────────────────────────
    _section("Step 3 — Chunks per Source File")

    by_source: dict[str, list[Chunk]] = defaultdict(list)
    for chunk in chunks:
        by_source[chunk.metadata["source"]].append(chunk)

    print(f"\n  {'Source File':<45} {'Category':<25} {'Chunks':>6}")
    print(f"  {'-'*45} {'-'*25} {'-'*6}")
    for source, source_chunks in sorted(by_source.items()):
        category = source_chunks[0].metadata.get("category", "—")
        print(f"  {source:<45} {category:<25} {len(source_chunks):>6}")

    # ── Step 4: Section distribution ─────────────────────────────────────────
    _section("Step 4 — Section Distribution (top 10)")

    section_counts: dict[str, int] = defaultdict(int)
    for chunk in chunks:
        label = f"{chunk.metadata['category']} › {chunk.metadata['section']}"
        section_counts[label] += 1

    top_sections = sorted(section_counts.items(), key=lambda x: -x[1])[:10]
    print(f"\n  {'Section (category › heading)':<55} {'Chunks':>6}")
    print(f"  {'-'*55} {'-'*6}")
    for label, count in top_sections:
        print(f"  {label:<55} {count:>6}")

    # ── Step 5: Sample chunks ─────────────────────────────────────────────────
    _section("Step 5 — Sample Chunk Inspection")

    # Pick 3 illustrative chunks: first, a mid-document step, and the last
    sample_indices = [0, len(chunks) // 3, len(chunks) // 2, len(chunks) - 1]
    seen = set()
    samples = []
    for idx in sample_indices:
        if idx not in seen and 0 <= idx < len(chunks):
            seen.add(idx)
            samples.append((idx, chunks[idx]))

    for idx, chunk in samples:
        m = chunk.metadata
        print(f"\n  ── Chunk #{idx + 1}  (chunk_id: {m['chunk_id']}) ──")
        print(f"     source   : {m['source']}")
        print(f"     category : {m['category']}")
        print(f"     section  : {m['section']}")
        print(f"     step     : {m['step'] or '(none — section-level chunk)'}")
        print(f"     content  : {len(chunk.content)} chars")
        print()
        # Indent and wrap the preview
        preview = chunk.preview(chars=350)
        for line in preview.split("\n"):
            print(f"     │ {line}")

    # ── Step 6: Final verdict ─────────────────────────────────────────────────
    _header("Result")

    if all_passed:
        print(f"""
  ✅  ALL CHECKS PASSED

  Documents loaded : {len(docs)}
  Chunks produced  : {len(chunks)}
  Avg chunk size   : {sum(len(c.content) for c in chunks) // max(len(chunks), 1)} chars
  Largest chunk    : {max(len(c.content) for c in chunks)} chars
  Smallest chunk   : {min(len(c.content) for c in chunks)} chars

  Phase 3B pipeline is ready.
  Next step: generate embeddings and store in ChromaDB (Phase 3C).
""")
        return 0
    else:
        print("""
  ❌  ONE OR MORE CHECKS FAILED
  Review the log output above for details.
""")
        return 1


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    exit_code = run_tests()
    sys.exit(exit_code)
