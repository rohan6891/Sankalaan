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
    The structured output from the LLM agent. This is the
    'blueprint' that the deterministic compiler uses to
    generate the final LaTeX document. The LLM never directly
    writes LaTeX — it produces this typed plan instead.
    """

    document_title: str = Field(
        ..., description="Title of the document"
    )
    authors: list[str] = Field(
        default_factory=list,
        description="List of author names",
    )
    affiliations: list[str] = Field(
        default_factory=list,
        description="List of institutional affiliations",
    )
    target_document_class: str = Field(
        default="article",
        description="LaTeX document class to use",
    )
    required_packages: list[str] = Field(
        default_factory=list,
        description="LaTeX packages to include (e.g., ['amsmath', 'graphicx', 'hyperref'])",
    )
    font_config: str = Field(
        default="",
        description="Font configuration commands (e.g., '\\usepackage{times}')",
    )
    geometry: str = Field(
        default="margin=1in",
        description="Page geometry specification",
    )
    bibliography_style: str = Field(
        default="plain",
        description="Bibliography style (e.g., 'IEEEtran', 'plain', 'apa')",
    )
    sections: list[SectionPlan] = Field(
        default_factory=list,
        description="Ordered list of document sections",
    )
    keywords: list[str] = Field(
        default_factory=list,
        description="Short academic keywords for the document metadata",
    )
    formatting_notes: str = Field(
        default="",
        description="Additional formatting instructions for the compiler",
    )
    constraint_warnings: list[str] = Field(
        default_factory=list,
        description="Warnings about conflicts between user text and journal guidelines",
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


# ── API Request / Response Models ───────────────────────────


class FormattingRequest(BaseModel):
    """Incoming request to the /api/format endpoint."""

    session_id: str = Field(..., description="Active workspace session ID")
    raw_text: str = Field(..., description="Raw manuscript text to format")
    journal_id: Optional[str] = Field(
        default=None,
        description="Journal profile id; defaults to the session's journal",
    )
    article_type: Optional[str] = Field(
        default=None,
        description="Article type; defaults to the session's article type",
    )
    user_instructions: str = Field(
        default="",
        description="Optional natural language instructions from the user",
    )


class FormattingResponse(BaseModel):
    """Response from the formatting pipeline."""

    session_id: str
    plan: FormattingPlan
    compilation: CompilationResult
    latex_source: str = Field(
        default="",
        description="The generated LaTeX source code",
    )
