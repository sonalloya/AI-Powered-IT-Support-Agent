"""
backend/rag/test_vector_store.py
=================================
Phase 3C validation script.

What it does
------------
1. Runs the full ingestion pipeline (load → chunk → embed → store).
2. Prints a detailed ingestion summary.
3. Executes three semantic search tests and prints the top-3 results for each.

What it does NOT do
-------------------
- Does NOT call granite3.2:2b (the chat model).
- Does NOT modify the frontend, /api/chat, or any existing code.
- Does NOT create LangGraph agents, tickets, or agentic workflows.

Prerequisite
------------
    ollama pull nomic-embed-text      # embedding model
    ollama serve                      # ensure Ollama is running

Usage
-----
    python -m backend.rag.test_vector_store
    # or
    python backend/rag/test_vector_store.py
"""

import logging
import sys
from pathlib import Path

# ── sys.path fix so the script works both as -m and directly ──────────────────
_THIS_FILE    = Path(__file__).resolve()
_PROJECT_ROOT = _THIS_FILE.parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from backend.rag.ingest import run_ingestion
from backend.rag.embeddings import embed_query
from backend.rag.vector_store import ITSupportVectorStore

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("test_vector_store")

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

# ── Search test definitions ───────────────────────────────────────────────────
SEARCH_TESTS = [
    {
        "id":    "TEST 1",
        "query": "My VPN is showing an authentication error",
        "hint":  "Expected: VPN-related chunks should rank highly",
    },
    {
        "id":    "TEST 2",
        "query": "I forgot my company password and can't log in",
        "hint":  "Expected: Password-related chunks should rank highly",
    },
    {
        "id":    "TEST 3",
        "query": "Outlook keeps crashing every time I open it",
        "hint":  "Expected: Outlook-related chunks should rank highly",
    },
]


# ── Main test routine ─────────────────────────────────────────────────────────

def run_tests() -> int:
    """
    Run the full Phase 3C validation.
    Returns 0 on success, 1 on failure.
    """
    _header("AI IT Support Agent — Phase 3C: Vector Store Test")
    print(f"  Project root : {_PROJECT_ROOT}\n")

    all_passed = True

    # ── Part 1: Ingestion ─────────────────────────────────────────────────────
    _section("Part 1 — Knowledge-Base Ingestion")

    print()
    print("  Running ingestion pipeline …")
    print("  (First run may take 30–90 s while nomic-embed-text loads)")
    print()

    try:
        stats = run_ingestion()
    except ConnectionError as exc:
        print(f"\n  ❌ Cannot reach Ollama: {exc}")
        print("     Make sure Ollama is running: ollama serve")
        return 1
    except ValueError as exc:
        print(f"\n  ❌ Model error: {exc}")
        print(f"     Pull the embedding model: ollama pull nomic-embed-text")
        return 1
    except RuntimeError as exc:
        print(f"\n  ❌ Runtime error: {exc}")
        return 1

    print(f"\n  ┌─ Ingestion Summary {'─'*50}")
    print(f"  │  Source documents indexed  : {stats['documents_loaded']}")
    print(f"  │  Excluded files            : {', '.join(stats['excluded_sources']) or 'none'}")
    print(f"  │  Chunks produced           : {stats['chunks_total']}")
    print(f"  │  Chunks upserted           : {stats['chunks_indexed']}")
    print(f"  │  Total vectors in store    : {stats['total_in_store']}")
    print(f"  │  Embedding dimensionality  : {stats['embedding_dim']}")
    print(f"  │  ChromaDB collection       : {stats['collection_name']}")
    print(f"  │  ChromaDB path             : {stats['persist_path']}")
    print(f"  └{'─'*68}")

    # Validate exclusions
    if "README.md" in stats["excluded_sources"]:
        print("\n  ✅ README.md correctly excluded from ingestion.")
    else:
        print("\n  ⚠️  README.md was not found in the excluded list.")

    if stats["chunks_indexed"] > 0:
        print(f"  ✅ {stats['chunks_indexed']} chunks indexed successfully.")
    else:
        print("  ❌ Zero chunks were indexed.")
        all_passed = False

    # ── Part 2: Semantic Search Tests ────────────────────────────────────────
    _section("Part 2 — Semantic Search Tests")

    store = ITSupportVectorStore()

    for test in SEARCH_TESTS:
        print(f"\n  {test['id']}: \"{test['query']}\"")
        print(f"  {test['hint']}")
        print()

        try:
            query_vec = embed_query(test["query"])
            results   = store.query(query_vec, n_results=3)
        except (ConnectionError, ValueError, RuntimeError) as exc:
            print(f"  ❌ Search failed: {exc}")
            all_passed = False
            continue

        if not results:
            print("  ❌ No results returned.")
            all_passed = False
            continue

        print(f"  {'Rank':<5} {'chunk_id':<30} {'category':<25} {'similarity':>10}")
        print(f"  {'----':<5} {'--------':<30} {'--------':<25} {'----------':>10}")

        for rank, result in enumerate(results, start=1):
            m = result.metadata
            print(
                f"  #{rank:<4} {result.chunk_id:<30} "
                f"{m.get('category', '—'):<25} "
                f"{result.similarity:>10.4f}"
            )
            print(f"         section : {m.get('section', '—')}")
            if m.get("step"):
                print(f"         step    : {m.get('step')}")
            print(f"         preview : {result.preview(chars=150)}")
            print()

        # Light relevance check: top result should be from expected category
        top = results[0]
        top_cat = top.metadata.get("category", "").lower()

        expected_keywords = {
            "TEST 1": "vpn",
            "TEST 2": "password",
            "TEST 3": "outlook",
        }
        expected = expected_keywords[test["id"]]

        if expected in top_cat:
            print(f"  ✅ Top result is from the expected category ('{top_cat}').")
        else:
            print(
                f"  ⚠️  Top result category is '{top_cat}' — expected '{expected}'. "
                "Retrieval may still be correct; check the previews above."
            )

    # ── Part 3: Idempotency check ─────────────────────────────────────────────
    _section("Part 3 — Idempotency Check (Re-run Ingestion)")

    print("\n  Running ingestion a second time to verify upsert is safe …\n")

    try:
        stats2 = run_ingestion()
        count_after = stats2["total_in_store"]
        count_before = stats["total_in_store"]

        if count_after == count_before:
            print(
                f"  ✅ Count unchanged after re-run: {count_before} → {count_after}. "
                "No duplicates created."
            )
        else:
            print(
                f"  ❌ Count changed from {count_before} to {count_after} after re-run. "
                "Possible duplicate insertion."
            )
            all_passed = False

    except Exception as exc:
        print(f"  ❌ Second ingestion run failed: {exc}")
        all_passed = False

    # ── Final verdict ─────────────────────────────────────────────────────────
    _header("Result")

    if all_passed:
        print(f"""
  ✅  ALL CHECKS PASSED

  Documents indexed : {stats['documents_loaded']}
  Chunks in store   : {stats['total_in_store']}
  Embedding model   : nomic-embed-text (via Ollama)
  Chat model        : granite3.2:2b (unchanged, not used here)
  ChromaDB path     : {stats['persist_path']}
  Collection        : {stats['collection_name']}

  Phase 3C complete.
  Next step: connect RAG retrieval to /api/chat (Phase 3D).
""")
        return 0
    else:
        print("""
  ❌  ONE OR MORE CHECKS FAILED
  Review the output above for details.
""")
        return 1


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    exit_code = run_tests()
    sys.exit(exit_code)
