"""
tools/ — Modular Tool Suite for the Plagiarism Analysis Pipeline
=================================================================
Each tool is a self-contained module responsible for a single concern:

  perception.py   → Gemini Document Parser (PDF → abstract + claims)
  retrieval.py    → Semantic Scholar Client (queries → candidate papers)
  vector_math.py  → Local SPECTER2 Encoder & Cosine Similarity Math
  adjudicator.py  → Gemini Reasoning Layer (flagged match → explanation)
  telemetry.py    → Redis Pub/Sub Broadcaster (status → SSE stream)

The worker.py orchestrator imports these tools and decides when to call
each one based on pipeline progress.
"""

from .telemetry import broadcast, publish_result, publish_error
from .perception import extract_document
from .retrieval import retrieve_candidates
from .vector_math import encode_texts, cosine_similarity, run_alignment
from .adjudicator import explain_matches, judge_overall_novelty

__all__ = [
    "broadcast",
    "publish_result",
    "publish_error",
    "extract_document",
    "retrieve_candidates",
    "encode_texts",
    "cosine_similarity",
    "run_alignment",
    "explain_matches",
    "judge_overall_novelty",
]
