"""
backend/agent/deployment_check.py
=================================
Deployment readiness checker for Phase 8A.
Verifies directories, configurations, imports, and frontend settings.
"""

import os
import sys
import importlib
from pathlib import Path

# Ensure project root is in sys.path
_THIS_FILE = Path(__file__).resolve()
_PROJECT_ROOT = _THIS_FILE.parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

# Load environment variable files
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


def check_env_example() -> bool:
    example_path = _PROJECT_ROOT / ".env.example"
    return example_path.exists()


def check_env_ignored() -> bool:
    gitignore_path = _PROJECT_ROOT / ".gitignore"
    if not gitignore_path.exists():
        return False
    content = gitignore_path.read_text(encoding="utf-8")
    return ".env" in content.splitlines() or ".env" in content or ".env" in content.split()


def check_python_dependencies() -> bool:
    required = ["fastapi", "pydantic", "httpx", "dotenv", "chromadb", "uvicorn"]
    for pkg in required:
        try:
            import_name = "dotenv" if pkg == "dotenv" else pkg
            importlib.import_module(import_name)
        except ImportError:
            print(f"  [FAIL] Missing python dependency: {pkg}")
            return False
    return True


def check_directories() -> bool:
    # 1. ChromaDB Directory
    chroma_dir_str = os.getenv("CHROMA_PERSIST_DIR", "data/chroma")
    chroma_dir = _PROJECT_ROOT / chroma_dir_str
    try:
        chroma_dir.mkdir(parents=True, exist_ok=True)
    except Exception as err:
        print(f"  [FAIL] Cannot create ChromaDB directory: {err}")
        return False

    # 2. Tickets Directory
    tickets_dir = _PROJECT_ROOT / "data" / "tickets"
    try:
        tickets_dir.mkdir(parents=True, exist_ok=True)
    except Exception as err:
        print(f"  [FAIL] Cannot create Ticket directory: {err}")
        return False

    return True


def check_ollama_config() -> bool:
    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    model = os.getenv("OLLAMA_MODEL", "granite3.2:2b")
    embed_model = os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")
    return bool(base_url and model and embed_model)


def check_backend_config() -> bool:
    host = os.getenv("BACKEND_HOST", "0.0.0.0")
    port = os.getenv("BACKEND_PORT", "8000")
    try:
        int(port)
        return len(host.split(".")) == 4 or host == "localhost"
    except ValueError:
        return False


def check_frontend_config() -> bool:
    config_path = _PROJECT_ROOT / "frontend" / "js" / "config.js"
    if not config_path.exists():
        print("  [FAIL] frontend/js/config.js is missing.")
        return False
    content = config_path.read_text(encoding="utf-8")
    return "API_BASE" in content


def run_checks():
    print("========================================")
    print("DEPLOYMENT READINESS CHECK")
    print("========================================")

    checks = {
        "Environment configuration": check_backend_config(),
        "Ollama configuration": check_ollama_config(),
        "ChromaDB directory": check_directories(),
        "Ticket storage": check_directories(),
        "Python dependencies": check_python_dependencies(),
        "Frontend API configuration": check_frontend_config(),
        ".env protection": check_env_ignored() and check_env_example(),
    }

    all_pass = True
    for label, status in checks.items():
        symbol = "[PASS]" if status else "[FAIL]"
        if not status:
            all_pass = False
        print(f"{symbol:<7} {label}")

    print("----------------------------------------")
    if all_pass:
        print("STATUS: READY")
    else:
        print("STATUS: NOT READY")
    print("----------------------------------------")
    return all_pass


if __name__ == "__main__":
    success = run_checks()
    sys.exit(0 if success else 1)
