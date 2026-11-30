"""
tools/ — Modular Tool Suite for the Plagiarism Analysis Pipeline
=================================================================
Each tool is a self-contained module responsible for a single concern:

  perception.py   → Groq Document Parser (PDF → abstract + claims)
  retrieval.py    → Semantic Scholar Client (queries → candidate papers)
  vector_math.py  → Local SPECTER2 Encoder & Cosine Similarity Math
  adjudicator.py  → Groq Reasoning Layer (flagged match → explanation)
  self_match.py   → Leaves the uploaded paper itself out of the candidates
  telemetry.py    → Redis Pub/Sub Broadcaster (status → SSE stream)

The worker.py orchestrator imports these tools and decides when to call
each one based on pipeline progress.
"""

import importlib

from .telemetry import broadcast, publish_result, publish_error
from .perception import extract_document
from .retrieval import retrieve_candidates
from .adjudicator import explain_matches, judge_overall_novelty
from .self_match import exclude_self_matches

# vector_math needs torch + the SPECTER2 stack: import it only when one of its
# functions is first used, so the lightweight tools (and their tests) load without it.
_LAZY = {name: "vector_math" for name in ("encode_texts", "cosine_similarity", "run_alignment")}


def __getattr__(name: str):
    if name in _LAZY:
        return getattr(importlib.import_module(f".{_LAZY[name]}", __name__), name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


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
    "exclude_self_matches",
]
