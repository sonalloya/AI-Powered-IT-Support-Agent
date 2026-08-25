"""
backend/rag/document_loader.py
==============================
Loads Markdown knowledge-base documents from the knowledge_base/ directory
and returns structured Document objects.

Design principles
-----------------
- No side effects: the original files are never modified.
- No external dependencies: only Python standard library (pathlib, re).
- Decoupled from ChromaDB and any vector-store concerns.
- Returns clean dataclass objects so every downstream component
  (chunker, embedder, store) can rely on a stable contract.

Public API
----------
    from backend.rag.document_loader import load_documents, Document

    docs = load_documents()          # uses default knowledge_base/ path
    docs = load_documents(kb_path)   # explicit path for testing
"""

import re
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# ── Path resolution ──────────────────────────────────────────────────────────
# This file lives at  backend/rag/document_loader.py
# The project root is  ../../  from here.
# The knowledge base   is at   <project_root>/knowledge_base/
_THIS_FILE   = Path(__file__).resolve()
_PROJECT_ROOT = _THIS_FILE.parent.parent.parent
DEFAULT_KB_PATH: Path = _PROJECT_ROOT / "knowledge_base"

# ── Category mapping ──────────────────────────────────────────────────────────
# Maps document stem → human-readable category.
# Used to populate Document.category and later Chunk.metadata["category"].
CATEGORY_MAP: dict[str, str] = {
    "vpn_troubleshooting":      "VPN",
    "password_reset":           "Password",
    "network_troubleshooting":  "Network",
    "outlook_troubleshooting":  "Outlook",
    "software_installation":    "Software Installation",
    "access_issues":            "Access",
    "common_it_errors":         "Common IT Errors",
}

# Fallback: convert "my_document_name" → "My Document Name"
def _stem_to_category(stem: str) -> str:
    """Derive a human-readable category from a filename stem."""
    return CATEGORY_MAP.get(stem, stem.replace("_", " ").title())


# ── Data model ────────────────────────────────────────────────────────────────

@dataclass
class Document:
    """
    A single knowledge-base document loaded from disk.

    Attributes
    ----------
    source : str
        The filename (basename only, e.g. "vpn_troubleshooting.md").
    source_path : Path
        The absolute path to the file on disk (for debugging).
    category : str
        Human-readable category inferred from the filename.
    title : str
        The document title extracted from the first `# Heading` in the file.
        Empty string if no H1 heading is found.
    content : str
        The full UTF-8 text of the file, exactly as stored on disk.
    """
    source:      str
    source_path: Path
    category:    str
    title:       str
    content:     str


# ── Loader ────────────────────────────────────────────────────────────────────

def _extract_title(content: str) -> str:
    """
    Extract the document title from the first `# Heading` line.
    Returns an empty string if no H1 heading is found.
    """
    match = re.search(r'^#\s+(.+)$', content, re.MULTILINE)
    return match.group(1).strip() if match else ""


def load_documents(kb_path: Optional[Path] = None) -> list[Document]:
    """
    Discover and load all Markdown files from the knowledge-base directory.

    Parameters
    ----------
    kb_path : Path, optional
        Directory to search for .md files.
        Defaults to <project_root>/knowledge_base/.

    Returns
    -------
    list[Document]
        One Document per .md file found, sorted alphabetically by filename.
        Empty list if the directory does not exist or contains no .md files.

    Notes
    -----
    - Only files with a .md extension are loaded (case-insensitive).
    - README.md and other non-article files are included if present;
      the chunker will simply produce fewer or smaller chunks for them.
    - Files that cannot be read (permission errors, encoding errors) are
      logged as warnings and skipped rather than raising an exception.
    """
    path = Path(kb_path) if kb_path else DEFAULT_KB_PATH

    if not path.exists():
        logger.error("Knowledge-base directory not found: %s", path)
        return []

    if not path.is_dir():
        logger.error("Knowledge-base path is not a directory: %s", path)
        return []

    md_files = sorted(path.glob("*.md"))

    if not md_files:
        logger.warning("No .md files found in: %s", path)
        return []

    documents: list[Document] = []

    for md_file in md_files:
        try:
            content = md_file.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            logger.warning("Skipping %s — could not read file: %s", md_file.name, exc)
            continue

        stem     = md_file.stem                  # e.g. "vpn_troubleshooting"
        category = _stem_to_category(stem)        # e.g. "VPN"
        title    = _extract_title(content)        # e.g. "VPN Troubleshooting"

        doc = Document(
            source=md_file.name,
            source_path=md_file,
            category=category,
            title=title,
            content=content,
        )
        documents.append(doc)
        logger.info("Loaded: %-40s  category=%-25s  chars=%d",
                    md_file.name, category, len(content))

    logger.info("Document loader: %d document(s) loaded from %s", len(documents), path)
    return documents
