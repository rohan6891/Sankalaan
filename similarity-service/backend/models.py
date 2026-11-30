"""
models.py — Pydantic Data Contracts & Type Safety
===================================================
Every data structure that crosses a boundary (API response, Redis payload,
worker result) is defined here as a strict Pydantic model. This ensures
serialization consistency across FastAPI ↔ Celery ↔ Next.js.
"""

from __future__ import annotations
from pydantic import BaseModel, Field
from typing import Literal
from enum import Enum


# ╭──────────────────────────────────────────────────────────────────────╮
# │  Upload / Task Identification                                       │
# ╰──────────────────────────────────────────────────────────────────────╯

class UploadResponse(BaseModel):
    """Returned immediately by POST /api/upload."""
    task_id: str = Field(..., description="UUIDv4 identifying this processing job")


# ╭──────────────────────────────────────────────────────────────────────╮
# │  Phase A: LLM Extraction Result                                      │
# ╰──────────────────────────────────────────────────────────────────────╯

class ExtractionResult(BaseModel):
    """Structured output returned by the Groq extraction call (JSON mode)."""
    extracted_title: str = Field(
        ..., description="The exact title of the research paper."
    )
    extracted_abstract: str = Field(
        ..., description="Verbatim text of the paper's original abstract."
    )
    claims: list[str] = Field(
        ...,
        min_length=1,
        description="3–5 standalone scientific sentences isolating novel contributions.",
    )


# ╭──────────────────────────────────────────────────────────────────────╮
# │  Phase B: Semantic Scholar Candidate Papers                          │
# ╰──────────────────────────────────────────────────────────────────────╯

class CandidatePaper(BaseModel):
    """A single paper returned by the Semantic Scholar API, carrying its
    pre-computed SPECTER v2 embedding for local similarity computation."""
    paper_id: str = Field(..., description="Semantic Scholar corpus ID or paperId")
    title: str
    abstract: str | None = None
    url: str | None = None
    embedding: list[float] | None = Field(
        None, description="768-dim SPECTER v2 dense vector from Semantic Scholar"
    )


# ╭──────────────────────────────────────────────────────────────────────╮
# │  Phase C & D: Match Result (with optional AI Reasoning)              │
# ╰──────────────────────────────────────────────────────────────────────╯

class MatchTier(str, Enum):
    """Identifies which validation tier flagged this match."""
    MACRO = "tier1_macro"
    MICRO = "tier2_micro"


class MatchResult(BaseModel):
    """A single flagged semantic overlap between the uploaded paper and
    a discovered candidate paper, enriched with the LLM's reasoning."""
    source_text: str = Field(
        ..., description="The uploaded abstract (Tier 1) or specific claim (Tier 2)"
    )
    source_type: MatchTier
    matched_paper_title: str
    matched_paper_abstract: str | None = None
    matched_paper_url: str | None = None
    similarity_score: float = Field(
        ..., ge=0.0, le=1.0, description="Cosine similarity score [0, 1]"
    )
    is_flagged: bool = Field(
        ..., description="True when score exceeds the tier's risk threshold"
    )
    ai_reasoning: str | None = Field(
        None,
        description="2–3 sentence LLM explanation of why the overlap exists",
    )


# ╭──────────────────────────────────────────────────────────────────────╮
# │  Final Report Payload (published to Redis & streamed via SSE)        │
# ╰──────────────────────────────────────────────────────────────────────╯

class ExcludedSource(BaseModel):
    """A candidate left out of the comparison, with the reason (shown to the user)."""
    title: str
    url: str | None = None
    reason: str


class FinalReport(BaseModel):
    """Complete analysis results published on the Redis channel upon
    worker completion and consumed by the Next.js frontend.

    Every field has a default so an error report can be built from the
    task id and message alone (see telemetry.publish_error)."""
    task_id: str
    extracted_title: str = ""
    extracted_abstract: str = ""
    claims: list[str] = Field(default_factory=list)
    tier1_matches: list[MatchResult] = Field(
        default_factory=list,
        description="Macro: Abstract-vs-Abstract overlap results",
    )
    tier2_matches: list[MatchResult] = Field(
        default_factory=list,
        description="Micro: Claim-vs-Abstract overlap results",
    )
    is_novel: bool | None = Field(
        None,
        description="True: no overlap above the thresholds; False: high overlap; "
                    "None: could not be determined (no candidates, AI step failed, or error)",
    )
    final_judgement: str = Field(
        "", description="A 1-2 sentence summary of the novelty assessment"
    )
    candidates_checked: int = Field(
        0, description="Candidate papers actually compared (after exclusions)"
    )
    excluded_sources: list[ExcludedSource] = Field(
        default_factory=list,
        description="Candidates left out of the comparison, e.g. the uploaded paper itself",
    )
    status: Literal["completed", "error"] = "completed"
    error_message: str | None = None


# ╭──────────────────────────────────────────────────────────────────────╮
# │  SSE Stream Event Envelope                                           │
# ╰──────────────────────────────────────────────────────────────────────╯

class StreamEvent(BaseModel):
    """Wrapper for every message published to Redis Pub/Sub and forwarded
    through the SSE /api/stream/{task_id} endpoint."""
    event_type: Literal["status", "result", "error"] = "status"
    data: str = Field(
        ..., description="Status string OR serialized JSON for final result"
    )
