"""
worker.py — Celery Orchestrator Agent (The Worker Brain)
=========================================================
This module acts as the central pipeline controller. It imports the
modular tools from the `tools/` package and sequences them through
the four analysis phases:

  Phase A: perception.extract_document()     → Extract abstract + claims
  Phase B: retrieval.retrieve_candidates()   → Find candidate papers
  Phase C: vector_math.run_alignment()       → Dual-tier cosine similarity
  Phase D: adjudicator.explain_matches()     → AI reasoning for flagged matches

At each phase boundary, the orchestrator calls telemetry.broadcast()
to push live status updates through Redis Pub/Sub → FastAPI SSE → Client.

Start the Celery worker with:
    celery -A celery_app worker --loglevel=info --pool=solo
"""

import logging

import redis

from celery_app import celery
from config import get_settings
from models import FinalReport

# ── Import all tools ────────────────────────────────────────────────────
from tools import (
    broadcast,
    publish_result,
    publish_error,
    extract_document,
    retrieve_candidates,
    run_alignment,
    explain_matches,
    judge_overall_novelty,
    exclude_self_matches,
)

logger = logging.getLogger(__name__)
settings = get_settings()

# ── Synchronous Redis client for reading PDF bytes ──────────────────────
_redis = redis.from_url(settings.REDIS_URL, decode_responses=False)


# ═══════════════════════════════════════════════════════════════════════
#  MAIN CELERY TASK — THE ORCHESTRATOR
# ═══════════════════════════════════════════════════════════════════════


@celery.task(name="worker.process_paper", bind=True, max_retries=0)
def process_paper(self, task_id: str):
    """
    Master orchestrator for the complete plagiarism analysis pipeline.

    Reads PDF bytes from Redis, then calls each tool in sequence:
      1. perception   → abstract + claims
      2. retrieval    → candidate papers with embeddings
      3. vector_math  → dual-tier cosine similarity alignment
      4. adjudicator  → AI reasoning for flagged matches

    Progress is streamed via telemetry.broadcast() at each boundary.
    Final result is published via telemetry.publish_result().

    This runs inside the Celery worker process (solo pool) — it does
    NOT block the FastAPI event loop.
    """
    logger.info("═" * 60)
    logger.info("🚀 Pipeline starting for task: %s", task_id)
    logger.info("═" * 60)

    try:
        # ── Step 0: Retrieve PDF bytes from Redis ───────────────────────
        broadcast(task_id, "[Ingesting PDF Payload...]")

        redis_key = f"pdf:{task_id}"
        pdf_bytes = _redis.get(redis_key)

        if not pdf_bytes:
            raise RuntimeError(
                f"PDF bytes not found in Redis (key: {redis_key}). "
                "The key may have expired (TTL = 5 min)."
            )
        logger.info("[%s] Retrieved %d PDF bytes from Redis", task_id[:8], len(pdf_bytes))

        # ── PHASE A: LLM Cognitive Extraction ───────────────────────────
        broadcast(task_id, "[Extracting Abstract and Claims...]")
        extraction = extract_document(pdf_bytes)

        broadcast(
            task_id,
            f"[Extraction Complete — Abstract: {len(extraction.extracted_abstract)} chars, "
            f"Claims: {len(extraction.claims)} identified]"
        )

        # ── PHASE B: Semantic Scholar Candidate Retrieval ───────────────
        broadcast(task_id, "[Querying Semantic Scholar Index...]")
        candidates = retrieve_candidates(
            extraction.extracted_abstract,
            extraction.claims,
        )

        broadcast(
            task_id,
            f"[Candidate Retrieval Complete — {len(candidates)} unique papers discovered]"
        )

        # ── Leave out the uploaded paper itself (published version / preprint) ──
        excluded = []
        if settings.EXCLUDE_SELF_MATCHES:
            candidates, excluded = exclude_self_matches(
                extraction.extracted_title, candidates, settings.SELF_MATCH_TITLE_SIMILARITY,
            )
            if excluded:
                broadcast(
                    task_id,
                    f"[Excluded {len(excluded)} candidate(s) with the same title as the uploaded paper]",
                )

        # ── Handle edge case: no candidates found ──────────────────────
        if not candidates:
            logger.warning("[%s] No candidates found — producing empty report", task_id[:8])
            broadcast(task_id, "[No candidate papers found — analysis complete]")

            report = FinalReport(
                task_id=task_id,
                extracted_title=extraction.extracted_title,
                extracted_abstract=extraction.extracted_abstract,
                claims=extraction.claims,
                tier1_matches=[],
                tier2_matches=[],
                is_novel=None,
                final_judgement="No candidate papers were found to compare against, "
                                "so novelty could not be assessed.",
                excluded_sources=excluded,
                status="completed",
            )
            publish_result(task_id, report)
            return

        # ── PHASE C: Dual-Tier Vector Alignment ────────────────────────
        broadcast(task_id, "[Running Tier 1 Macro Abstract Check...]")
        broadcast(task_id, "[Running Tier 2 Granular Vector Mapping...]")
        # run_alignment handles both tiers internally and logs progress
        tier1_matches, tier2_matches = run_alignment(
            extraction.extracted_title,
            extraction.extracted_abstract,
            extraction.claims,
            candidates,
        )

        broadcast(
            task_id,
            f"[Vector Alignment Complete — "
            f"Tier 1 flags: {sum(1 for m in tier1_matches if m.is_flagged)}, "
            f"Tier 2 flags: {sum(1 for m in tier2_matches if m.is_flagged)}]"
        )

        # ── PHASE D: AI Reasoning for Flagged Matches ──────────────────
        broadcast(task_id, "[Generating Match Reasoning...]")
        tier1_final, tier2_final = explain_matches(tier1_matches, tier2_matches)

        # ── PHASE E: Final AI Judgement on Novelty ──────────────────────
        broadcast(task_id, "[Evaluating Overall Novelty...]")
        candidates_checked = len(tier1_final)  # candidates with an abstract + embedding
        is_novel, final_judgement = judge_overall_novelty(tier1_final, tier2_final, candidates_checked)

        broadcast(task_id, "[Pipeline Complete — Preparing Final Report...]")

        # ── Assemble & Publish Final Report ─────────────────────────────
        report = FinalReport(
            task_id=task_id,
            extracted_title=extraction.extracted_title,
            extracted_abstract=extraction.extracted_abstract,
            claims=extraction.claims,
            tier1_matches=tier1_final,
            tier2_matches=tier2_final,
            is_novel=is_novel,
            final_judgement=final_judgement,
            candidates_checked=candidates_checked,
            excluded_sources=excluded,
            status="completed",
        )
        publish_result(task_id, report)

        logger.info("═" * 60)
        logger.info("✅ Pipeline complete for task: %s", task_id)
        logger.info("═" * 60)

    except Exception as e:
        logger.error("❌ Pipeline failed for task %s: %s", task_id, e, exc_info=True)
        publish_error(task_id, str(e))

    finally:
        # ── Clean up PDF bytes on success AND failure ───────────────────
        _redis.delete(f"pdf:{task_id}")
