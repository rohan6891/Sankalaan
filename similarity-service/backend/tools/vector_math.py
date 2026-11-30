"""
vector_math.py — Tool 2: Local SPECTER2 Encoder & Cosine Math
===============================================================
Handles all local machine learning inference and vector mathematics:

  1. Loads the allenai/specter2_base model + allenai/specter2 proximity
     adapter once per worker process (lazy singleton pattern).
  2. Encodes text strings into 768-dimensional dense vectors on CPU.
  3. Computes cosine similarity between vector pairs.
  4. Runs the dual-tier alignment (Macro + Micro) against candidate
     paper embeddings from Semantic Scholar.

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
from decimal import Decimal, ROUND_HALF_UP

from config import get_settings
from models import CandidatePaper, MatchResult, MatchTier

logger = logging.getLogger(__name__)
settings = get_settings()

# ── Lazy-loaded model singleton ─────────────────────────────────────────
_tokenizer: Optional[AutoTokenizer] = None
_model: Optional[AutoAdapterModel] = None


def _load_specter2():
    """
    Lazy-load SPECTER2 base model + proximity/retrieval adapter.
    Called once per worker process, then cached in module globals.
    All inference runs strictly on CPU.
    """
    global _tokenizer, _model

    if _tokenizer is not None and _model is not None:
        return _tokenizer, _model

    logger.info("🔧 Loading SPECTER2 base model: %s", settings.SPECTER2_BASE_MODEL)
    _tokenizer = AutoTokenizer.from_pretrained(settings.SPECTER2_BASE_MODEL)
    # 1. Load base model
    _model = AutoAdapterModel.from_pretrained(settings.SPECTER2_BASE_MODEL)

    # 2. Init adapters
    adapters.init(_model)

    # 3. Load the adapter
    logger.info("🔧 Loading SPECTER2 adapter: %s", settings.SPECTER2_ADAPTER)
    _model.load_adapter(settings.SPECTER2_ADAPTER, source="hf", load_as="proximity")
    
    _model.eval()  # Switch to inference mode (disables dropout, etc.)

    logger.info("✅ SPECTER2 model + adapter ready (CPU-only)")
    return _tokenizer, _model


# ═══════════════════════════════════════════════════════════════════════
#  VECTOR ENCODING
# ═══════════════════════════════════════════════════════════════════════


def encode_texts(texts: list[str]) -> list[np.ndarray]:
    """
    Encode a batch of text strings into 768-dimensional SPECTER2 vectors.
    Uses mean pooling of the last hidden state (standard SPECTER2 practice).

    Args:
        texts: List of text strings to encode.

    Returns:
        List of NumPy arrays, each of shape (768,).
    """
    tokenizer, model = _load_specter2()
    vectors: list[np.ndarray] = []

    for text in texts:
        inputs = tokenizer(
            text,
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=512,
        )

        # Force the forward pass through the proximity adapter
        with torch.no_grad(), AdapterSetup("proximity"):
            outputs = model(**inputs)

        # ── Mean pooling (masked) ───────────────────────────────────────
        # Only pool over real tokens, not padding tokens.
        attention_mask = inputs["attention_mask"]
        token_embeddings = outputs.last_hidden_state  # (1, seq_len, 768)
        mask_expanded = attention_mask.unsqueeze(-1).expand(token_embeddings.size()).float()
        sum_embeddings = torch.sum(token_embeddings * mask_expanded, dim=1)
        sum_mask = torch.clamp(mask_expanded.sum(dim=1), min=1e-9)
        mean_pooled = (sum_embeddings / sum_mask).squeeze().numpy()

        vectors.append(mean_pooled)

    return vectors


# ═══════════════════════════════════════════════════════════════════════
#  COSINE SIMILARITY
# ═══════════════════════════════════════════════════════════════════════


def cosine_similarity(vec_a: np.ndarray, vec_b: np.ndarray) -> float:
    """
    Compute cosine similarity between two vectors:
        cos(A, B) = (A · B) / (||A|| × ||B||)

    Args:
        vec_a: First vector (typically the uploaded paper's embedding).
        vec_b: Second vector (typically a candidate paper's embedding).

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

    Tier 1 (Macro): Uploaded abstract vs. every candidate's embedding.
                    Flagged if cosine similarity ≥ 0.89 (89%).

    Tier 2 (Micro): Each claim vs. every candidate's embedding.
                    Reports the closest match per claim.
                    Flagged if cosine similarity ≥ 0.82 (82%).

    Args:
        title:      Extracted title from the uploaded paper.
        abstract:   Extracted abstract text from the uploaded paper.
        claims:     List of novel claim strings from Gemini extraction.
        candidates: Candidate papers with pre-computed SPECTER v2 embeddings.

    Returns:
        Tuple of (tier1_matches, tier2_matches) — lists of MatchResult.
    """
    # ── Filter candidates with valid embeddings + abstracts ─────────────
    valid = [c for c in candidates if c.embedding and c.abstract]
    if not valid:
        logger.warning("⚠️ No candidates with valid embeddings for alignment")
        return [], []

    candidate_vectors = np.array([c.embedding for c in valid])
    logger.info("🎯 Running alignment against %d valid candidates", len(valid))

    # ── TIER 1: Macro Abstract Check ────────────────────────────────────
    logger.info("── Tier 1: Macro Abstract-vs-Abstract ──")
    tokenizer, _ = _load_specter2()
    macro_text = f"{title}{tokenizer.sep_token}{abstract}"
    abstract_vec = encode_texts([macro_text])[0]
    tier1_matches: list[MatchResult] = []

    for idx, candidate in enumerate(valid):
        score = cosine_similarity(abstract_vec, candidate_vectors[idx])
        rounded_score = round(score, 4)
        
        # Match JS .toFixed(1) using Decimal ROUND_HALF_UP
        val = Decimal(str(rounded_score)) * Decimal("100")
        display_percent = float(val.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
        is_flagged = display_percent >= (settings.TIER1_THRESHOLD * 100)

        tier1_matches.append(
            MatchResult(
                source_text=abstract,
                source_type=MatchTier.MACRO,
                matched_paper_title=candidate.title,
                matched_paper_abstract=candidate.abstract,
                matched_paper_url=candidate.url,
                similarity_score=round(score, 4),
                is_flagged=is_flagged,
                ai_reasoning=None,
            )
        )

    flagged_t1 = sum(1 for m in tier1_matches if m.is_flagged)
    logger.info("   → %d flagged / %d total (threshold: %.0f%%)",
                flagged_t1, len(tier1_matches), settings.TIER1_THRESHOLD * 100)

    # ── TIER 2: Micro Claim Check ───────────────────────────────────────
    logger.info("── Tier 2: Micro Claim-vs-Abstract ──")
    tokenizer, _ = _load_specter2()
    claim_texts_with_title = [f"{title}{tokenizer.sep_token}{claim}" for claim in claims]
    claim_vectors = encode_texts(claim_texts_with_title)
    tier2_matches: list[MatchResult] = []

    for claim_idx, (claim_text, claim_vec) in enumerate(zip(claims, claim_vectors)):
        # Find the single closest candidate for each claim
        best_score = -1.0
        best_candidate: Optional[CandidatePaper] = None

        for cand_idx, candidate in enumerate(valid):
            score = cosine_similarity(claim_vec, candidate_vectors[cand_idx])
            if score > best_score:
                best_score = score
                best_candidate = candidate

        if best_candidate is not None:
            rounded_best_score = round(best_score, 4)
            val = Decimal(str(rounded_best_score)) * Decimal("100")
            display_percent = float(val.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
            is_flagged = display_percent >= (settings.TIER2_THRESHOLD * 100)
            
            tier2_matches.append(
                MatchResult(
                    source_text=claim_text,
                    source_type=MatchTier.MICRO,
                    matched_paper_title=best_candidate.title,
                    matched_paper_abstract=best_candidate.abstract,
                    matched_paper_url=best_candidate.url,
                    similarity_score=round(best_score, 4),
                    is_flagged=is_flagged,
                    ai_reasoning=None,
                )
            )

    flagged_t2 = sum(1 for m in tier2_matches if m.is_flagged)
    logger.info("   → %d flagged / %d total (threshold: %.0f%%)",
                flagged_t2, len(tier2_matches), settings.TIER2_THRESHOLD * 100)

    return tier1_matches, tier2_matches
