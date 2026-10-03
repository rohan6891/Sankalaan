"""
formatting.py — Pydantic Schemas for the Formatting Pipeline
===============================================================
These models serve as the communication contracts between the API,
the LLM Agent, and the Compilation Engine. They are also used
as structured output targets for the LLM (with_structured_output).
"""

from __future__ import annotations

from typing import Optional
from pydantic import BaseModel, Field


# ── Formatting Plan (LLM Structured Output) ────────────────


class SectionPlan(BaseModel):
    """Plan for a single document section."""

    heading: str = Field(..., description="Section heading text")
    level: int = Field(
        default=1,
        description="Heading level (1=section, 2=subsection, 3=subsubsection)",
    )
    content_summary: str = Field(
        default="",
        description="Brief description of what this section contains",
    )
    estimated_paragraphs: int = Field(
        default=1,
        description="Estimated number of paragraphs in this section",
    )


class FormattingPlan(BaseModel):
    """
    The LLM agent's structured analysis of a manuscript against the
    journal requirements. Layout decisions (class, packages, fonts,
    margins) are NOT here — they come from the journal profile and are
    applied by the deterministic renderer.
    """

    document_title: str = Field(..., description="Title of the document")
    sections: list[SectionPlan] = Field(
        default_factory=list,
        description="Ordered list of document sections as the agent understands them",
    )
    keywords: list[str] = Field(
        default_factory=list,
        description="Short academic keywords for the document metadata",
    )
    constraint_warnings: list[str] = Field(
        default_factory=list,
        description="Conflicts between the manuscript/user instructions and the journal requirements",
    )


# ── Compilation Results ─────────────────────────────────────


class CompilationResult(BaseModel):
    """Result of a LaTeX compilation attempt."""

    success: bool = Field(..., description="Whether compilation succeeded")
    pdf_key: Optional[str] = Field(
        default=None,
        description="Storage key (S3/local) for the compiled PDF",
    )
    tex_key: Optional[str] = Field(
        default=None,
        description="Storage key for the source .tex file",
    )
    log_output: str = Field(
        default="",
        description="Full compilation stdout/stderr log",
    )
    error_summary: Optional[str] = Field(
        default=None,
        description="Extracted LaTeX error message, if compilation failed",
    )
    page_count: Optional[int] = Field(
        default=None,
        description="Number of pages in the compiled PDF",
    )
