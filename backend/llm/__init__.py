"""
backend/llm/__init__.py
-----------------------
Makes `backend/llm` a Python package.
Exposes the primary public function for convenience.
"""

from .ollama_client import generate_response  # noqa: F401

__all__ = ["generate_response"]
