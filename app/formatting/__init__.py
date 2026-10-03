"""
Formatting tools — deterministic, LLM-free (architecture: "tools execute").

    DocumentRenderer   Manuscript + JournalRequirements → LaTeX source
    LatexCompiler      LaTeX source → PDF + LatexDiagnostics
    DocumentConverter  LaTeX source → DOCX

The Formatting Agent (and later the Revision Agent / final validation)
calls these; they never call an agent.
"""

from app.formatting.compilation.base import LatexCompiler
from app.formatting.compilation.models import CompileResult, LatexDiagnostics
from app.formatting.conversion.base import DocumentConverter
from app.formatting.rendering.base import DocumentRenderer, RenderedDocument

__all__ = [
    "CompileResult",
    "DocumentConverter",
    "DocumentRenderer",
    "LatexCompiler",
    "LatexDiagnostics",
    "RenderedDocument",
]
