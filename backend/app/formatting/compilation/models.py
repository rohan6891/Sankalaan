"""models.py — Compilation results and structured diagnostics."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class LatexMessage(BaseModel):
    message: str
    line: Optional[int] = None


class LatexDiagnostics(BaseModel):
    """What the LaTeX log says, in machine-readable form (input to validation)."""

    errors: list[LatexMessage] = Field(default_factory=list)
    missing_files: list[str] = Field(default_factory=list, description="e.g. 'sn-jnl.cls'")
    undefined_citations: list[str] = Field(default_factory=list)
    undefined_references: list[str] = Field(default_factory=list)
    overfull_boxes: int = 0
    warnings: list[str] = Field(default_factory=list)
    page_count: Optional[int] = None


class CompilerCapabilities(BaseModel):
    """What the compiler can build right now."""

    available: bool
    engines: list[str] = Field(default_factory=list)
    pandoc: bool = False
    classes: dict[str, bool] = Field(default_factory=dict, description="document class → installed")
    error: Optional[str] = None


class CompileResult(BaseModel):
    success: bool
    pdf: Optional[bytes] = Field(default=None, exclude=True)  # never serialised into JSON
    log: str = Field(default="", exclude=True)
    diagnostics: LatexDiagnostics
    timed_out: bool = False

    @property
    def summary(self) -> str:
        """One-line human explanation of a failure."""
        d = self.diagnostics
        if self.timed_out:
            return "Compilation timed out."
        if d.missing_files:
            return f"Missing LaTeX file(s): {', '.join(d.missing_files)}"
        if d.errors:
            first = d.errors[0]
            return f"Line {first.line}: {first.message}" if first.line else first.message
        return "Compilation succeeded." if self.success else "Compilation failed (see log)."
