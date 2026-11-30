"""
vector_math.py — Tool 2: Local SPECTER2 Encoder & Cosine Math
===============================================================
Handles all local machine learning inference and vector mathematics:

  1. Loads the allenai/specter2_base model with two adapters, once per
     worker process (lazy singleton):
       - "proximity"   (allenai/specter2)             paper  ↔ paper
       - "adhoc_query" (allenai/specter2_adhoc_query) short query ↔ paper
  2. Encodes text into 768-dimensional vectors on CPU, taking the first
     ([CLS]) token of the last hidden state — the pooling used by the
     SPECTER2 model card and by Semantic Scholar's precomputed
     `specter_v2` embeddings, so local and remote vectors share one space.
  3. Computes cosine similarity between vector pairs.
  4. Runs the dual-tier alignment against candidate paper embeddings from
     Semantic Scholar:
       Tier 1 (Macro): "title [SEP] abstract" (proximity) vs. each candidate
       Tier 2 (Micro): each claim (adhoc_query) vs. each candidate

Mathematical foundation:
    Cosine Similarity = (A · B) / (||A|| × ||B||)

Flow:  (abstract, claims, candidates) → SPECTER2 encode → cosine sim → MatchResult[]
"""

import logging
from typing import Optional

import numpy as np
import torch
from transformers import AutoTokenizer
import adapters
from adapters import AutoAdapterModel, AdapterSetup

from config import get_settings
from models import CandidatePaper, MatchResult, MatchTier
from tools.scoring import is_flagged, report_score

logger = logging.getLogger(__name__)
settings = get_settings()

PROXIMITY = "proximity"      # paper ↔ paper (Tier 1)
ADHOC_QUERY = "adhoc_query"  # short query ↔ paper (Tier 2)

# ── Lazy-loaded model singleton ─────────────────────────────────────────
_tokenizer: Optional[AutoTokenizer] = None
_model: Optional[AutoAdapterModel] = None


def _load_specter2():
    """
    Lazy-load the SPECTER2 base model and both adapters.
    Called once per worker process, then cached in module globals.
    All inference runs strictly on CPU.
    """
    global _tokenizer, _model

    if _tokenizer is not None and _model is not None:
        return _tokenizer, _model

    logger.info("🔧 Loading SPECTER2 base model: %s", settings.SPECTER2_BASE_MODEL)
    _tokenizer = AutoTokenizer.from_pretrained(settings.SPECTER2_BASE_MODEL)
    _model = AutoAdapterModel.from_pretrained(settings.SPECTER2_BASE_MODEL)
    adapters.init(_model)

    logger.info("🔧 Loading SPECTER2 adapters: %s, %s",
                settings.SPECTER2_ADAPTER, settings.SPECTER2_QUERY_ADAPTER)
    _model.load_adapter(settings.SPECTER2_ADAPTER, source="hf", load_as=PROXIMITY)
    _model.load_adapter(settings.SPECTER2_QUERY_ADAPTER, source="hf", load_as=ADHOC_QUERY)

    _model.eval()  # inference mode (disables dropout)

    logger.info("✅ SPECTER2 model + adapters ready (CPU-only)")
    return _tokenizer, _model


# ═══════════════════════════════════════════════════════════════════════
#  VECTOR ENCODING
# ═══════════════════════════════════════════════════════════════════════


def cls_pool(last_hidden_state: torch.Tensor) -> np.ndarray:
    """
    Take the first ([CLS]) token of each sequence: (batch, seq, dim) → (batch, dim).

    This is how SPECTER2 embeddings are defined (model card) and how Semantic
    Scholar computes `embedding.specter_v2`. Mean pooling (used previously)
    gives vectors in a slightly different space, which made the cosine
    thresholds meaningless.
    """
    return last_hidden_state[:, 0, :].detach().cpu().numpy()


def encode_texts(texts: list[str], adapter: str = PROXIMITY) -> list[np.ndarray]:
    """
    Encode text strings into 768-dimensional SPECTER2 vectors.

    Args:
        texts:   Strings to encode. For papers use "title[SEP]abstract".
        adapter: PROXIMITY for papers, ADHOC_QUERY for short queries/claims.

    Returns:
        List of NumPy arrays, each of shape (768,).
    """
    if not texts:
        return []
    tokenizer, model = _load_specter2()

    inputs = tokenizer(
        texts,
        return_tensors="pt",
        padding=True,
        truncation=True,
        max_length=512,
        return_token_type_ids=False,
    )
    with torch.no_grad(), AdapterSetup(adapter):
        outputs = model(**inputs)

    return list(cls_pool(outputs.last_hidden_state))


# ═══════════════════════════════════════════════════════════════════════
#  COSINE SIMILARITY
# ═══════════════════════════════════════════════════════════════════════


def cosine_similarity(vec_a: np.ndarray, vec_b: np.ndarray) -> float:
    """
    Compute cosine similarity between two vectors:
        cos(A, B) = (A · B) / (||A|| × ||B||)

    Returns:
        Similarity score in [-1, 1]. Higher = more semantically similar.
    """
    dot_product = np.dot(vec_a, vec_b)
    norm_a = np.linalg.norm(vec_a)
    norm_b = np.linalg.norm(vec_b)

    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0

    return float(dot_product / (norm_a * norm_b))


# ═══════════════════════════════════════════════════════════════════════
#  DUAL-TIER ALIGNMENT
# ═══════════════════════════════════════════════════════════════════════


def run_alignment(
    title: str,
    abstract: str,
    claims: list[str],
    candidates: list[CandidatePaper],
) -> tuple[list[MatchResult], list[MatchResult]]:
    """
    Execute the two-tier semantic vector alignment:

    Tier 1 (Macro): uploaded "title [SEP] abstract" (proximity adapter) vs.
                    every candidate's embedding. Flagged if the score is
                    ≥ settings.TIER1_THRESHOLD.

    Tier 2 (Micro): each claim (ad-hoc query adapter) vs. every candidate's
                    embedding; reports the closest match per claim. Flagged
                    if ≥ settings.TIER2_THRESHOLD.

    Args:
        title:      Extracted title from the uploaded paper.
        abstract:   Extracted abstract text from the uploaded paper.
        claims:     Novel claim sentences from the LLM extraction.
        candidates: Candidate papers with pre-computed SPECTER v2 embeddings
                    (the uploaded paper itself already excluded).

    Returns:
        Tuple of (tier1_matches, tier2_matches) — lists of MatchResult.
    """
    valid = [c for c in candidates if c.embedding and c.abstract]
    if not valid:
        logger.warning("⚠️ No candidates with valid embeddings for alignment")
        return [], []

    candidate_vectors = np.array([c.embedding for c in valid])
    logger.info("🎯 Running alignment against %d valid candidates", len(valid))

    # ── TIER 1: Macro Abstract Check ────────────────────────────────────
    logger.info("── Tier 1: Macro Abstract-vs-Abstract ──")
    tokenizer, _ = _load_specter2()
    abstract_vec = encode_texts([f"{title}{tokenizer.sep_token}{abstract}"], PROXIMITY)[0]
    tier1_matches: list[MatchResult] = []

    for idx, candidate in enumerate(valid):
        score = cosine_similarity(abstract_vec, candidate_vectors[idx])
        tier1_matches.append(
            MatchResult(
                source_text=abstract,
                source_type=MatchTier.MACRO,
                matched_paper_title=candidate.title,
                matched_paper_abstract=candidate.abstract,
                matched_paper_url=candidate.url,
                similarity_score=report_score(score),
                is_flagged=is_flagged(score, settings.TIER1_THRESHOLD),
                ai_reasoning=None,
            )
        )

    flagged_t1 = sum(1 for m in tier1_matches if m.is_flagged)
    logger.info("   → %d flagged / %d total (threshold: %.0f%%)",
                flagged_t1, len(tier1_matches), settings.TIER1_THRESHOLD * 100)

    # ── TIER 2: Micro Claim Check ───────────────────────────────────────
    logger.info("── Tier 2: Micro Claim-vs-Abstract ──")
    claim_vectors = encode_texts(claims, ADHOC_QUERY)
    tier2_matches: list[MatchResult] = []

    for claim_text, claim_vec in zip(claims, claim_vectors):
        scores = [cosine_similarity(claim_vec, vec) for vec in candidate_vectors]
        best_idx = int(np.argmax(scores))
        best_score, best_candidate = scores[best_idx], valid[best_idx]
        tier2_matches.append(
            MatchResult(
                source_text=claim_text,
                source_type=MatchTier.MICRO,
                matched_paper_title=best_candidate.title,
                matched_paper_abstract=best_candidate.abstract,
                matched_paper_url=best_candidate.url,
                similarity_score=report_score(best_score),
                is_flagged=is_flagged(best_score, settings.TIER2_THRESHOLD),
                ai_reasoning=None,
            )
        )

    flagged_t2 = sum(1 for m in tier2_matches if m.is_flagged)
    logger.info("   → %d flagged / %d total (threshold: %.0f%%)",
                flagged_t2, len(tier2_matches), settings.TIER2_THRESHOLD * 100)

    return tier1_matches, tier2_matches
