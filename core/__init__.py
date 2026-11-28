"""Shared, dependency-light PDF engine.

Runs unchanged on CPython (FastAPI backend) and inside Pyodide (VS Code
extension). Only depends on `pypdf`, which is pure Python.
"""

from .engine import analyze_pdf, PdfError, PdfErrorCode

__all__ = ["analyze_pdf", "PdfError", "PdfErrorCode"]
