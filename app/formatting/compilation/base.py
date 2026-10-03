"""base.py — LaTeX compiler interface."""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.formatting.compilation.models import CompileResult
from app.journals.models import TexEngine


class LatexCompiler(ABC):
    """Deterministic TOOL: LaTeX source → PDF + diagnostics."""

    @abstractmethod
    async def compile(self, source: str, engine: TexEngine) -> CompileResult:
        """Compile one standalone .tex document with the given TeX engine."""
