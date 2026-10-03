"""base.py — LaTeX compiler interface."""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.formatting.compilation.models import CompileResult, CompilerCapabilities
from app.journals.models import TexEngine


class LatexCompiler(ABC):
    """Deterministic TOOL: LaTeX source → PDF + diagnostics."""

    @abstractmethod
    async def compile(self, source: str, engine: TexEngine) -> CompileResult:
        """Compile one standalone .tex document with the given TeX engine."""

    @abstractmethod
    async def capabilities(self, document_classes: list[str]) -> CompilerCapabilities:
        """Which engines, pandoc and of the given document classes are installed (never raises)."""
