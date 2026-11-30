"""
retrieval.py — Tool 1: Semantic Scholar Client
================================================
Queries the Semantic Scholar Academic Graph Search API to discover
candidate papers that may overlap with the uploaded document.

Uses Groq as an AI query optimizer — instead of naively truncating
text, Groq distills the abstract and each claim into concise,
keyword-rich search queries that maximize recall from the Semantic
Scholar index. Think of Groq as a "search query MCP" that understands
the scientific content and crafts the ideal API queries.

Flow:
  (abstract, claims)
       → Groq AI (distill into optimized search queries)
       → Semantic Scholar API (per-query retrieval)
       → list[CandidatePaper] (de-duplicated, with SPECTER v2 embeddings)

API Docs: https://api.semanticscholar.org/api-docs/graph
"""

import json
import time
import logging
from functools import lru_cache

import httpx
from groq import Groq

from config import get_settings
from models import CandidatePaper
from tools.rate_limit import MinIntervalThrottle

logger = logging.getLogger(__name__)
settings = get_settings()

# ── Groq client: created on first use (importing this module needs no API key) ──
@lru_cache(maxsize=1)
def _client() -> Groq:
    return Groq(api_key=settings.GROQ_API_KEY)


# ── Semantic Scholar pacing: one shared gap for every request (retries included) ──
@lru_cache(maxsize=1)
def _s2_throttle() -> MinIntervalThrottle:
    return MinIntervalThrottle(settings.SEMANTIC_SCHOLAR_REQUEST_DELAY_SECONDS)

# ── API Configuration ───────────────────────────────────────────────────
_BASE_URL = "https://api.semanticscholar.org/graph/v1/paper/search"
_FIELDS = "title,abstract,url,embedding.specter_v2"

# ── Groq system prompt for query distillation ─────────────────────────
_QUERY_DISTILL_PROMPT = """
You are an expert academic search query optimizer. Your job is to take
scientific text (an abstract or a research claim) and distill it into a
concise, high-signal search query optimized for the Semantic Scholar
academic paper search API.

Rules:
- Output ONLY the search query string, nothing else.
- Keep it under 200 characters per query.
- Extract the core scientific concepts, methods, and domain-specific
  terminology that would match relevant papers in the index.
- Strip all academic boilerplate ("In this paper we propose...",
  "We demonstrate that...", "Recent advances in...").
- Preserve technical terms, model names, algorithm names, dataset names,
  and domain keywords exactly as written.
- Focus on WHAT the research is about, not how the authors describe it.
- Use natural keyword phrasing, not boolean operators.

You must reply in valid JSON format using this schema:
{
  "queries": [
    "query 1",
    "query 2"
  ]
}
""".strip()

def _distill_queries_via_groq(
    abstract: str, claims: list[str]
) -> list[str]:
    """
    Use Groq as an AI-powered search query optimizer.

    Sends the abstract and all claims in a single batch request to Groq,
    which returns concise, keyword-rich search queries optimized for the
    Semantic Scholar API — one query per input text.

    This replaces naive character truncation with genuine semantic
    understanding of the scientific content.
    """
    # Build the batch input for Groq
    input_texts = [f"ABSTRACT: {abstract}"]
    for i, claim in enumerate(claims, 1):
        input_texts.append(f"CLAIM {i}: {claim}")

    prompt = (
        "Distill each of the following scientific texts into an optimized "
        "search query for the Semantic Scholar academic paper API. "
        f"Return exactly {len(input_texts)} queries in the JSON array, "
        "one per input text, in the same order.\n\n"
        + "\n\n".join(input_texts)
    )

    try:
        response = None
        for attempt in range(1, 4):
            try:
                response = _client().chat.completions.create(
                    model=settings.GROQ_MODEL,
                    messages=[
                        {"role": "system", "content": _QUERY_DISTILL_PROMPT},
                        {"role": "user", "content": prompt}
                    ],
                    response_format={"type": "json_object"},
                    temperature=0.1,
                )
                break
            except Exception as e:
                if "429" in str(e) and attempt < 3:
                    wait_time = 2 ** attempt
                    logger.warning("⚠️ Groq rate limit hit (429). Retrying in %ds...", wait_time)
                    time.sleep(wait_time)
                else:
                    raise

        result = json.loads(response.choices[0].message.content)
        queries = result.get("queries", [])

        # Validate we got the right number of queries back
        if len(queries) != len(input_texts):
            logger.warning(
                "⚠️ Groq returned %d queries, expected %d — padding/trimming",
                len(queries), len(input_texts),
            )
            # Pad with truncated fallbacks if too few
            while len(queries) < len(input_texts):
                idx = len(queries)
                fallback = " ".join(abstract.split()[:15]) if idx == 0 else " ".join(claims[idx - 1].split()[:10])
                queries.append(fallback)
            # Trim if too many
            queries = queries[:len(input_texts)]

        logger.info("🤖 Groq distilled %d search queries:", len(queries))
        for i, q in enumerate(queries):
            label = "abstract" if i == 0 else f"claim {i}"
            logger.info("   [%s] → \"%s\"", label, q[:80])

        return queries

    except Exception as e:
        logger.warning(
            "⚠️ Groq query distillation failed (%s) — falling back to word truncation", e
        )
        # Graceful fallback: Semantic Scholar API expects short keywords.
        def _fallback_distill(text: str, max_words: int = 15) -> str:
            return " ".join(text.split()[:max_words])

        return [_fallback_distill(abstract)] + [_fallback_distill(c, 10) for c in claims]

def retrieve_candidates(
    abstract: str,
    claims: list[str],
) -> list[CandidatePaper]:
    """
    Query the Semantic Scholar API using AI-optimized search queries.
    """
    headers = {}
    if settings.SEMANTIC_SCHOLAR_API_KEY:
        headers["x-api-key"] = settings.SEMANTIC_SCHOLAR_API_KEY

    queries = _distill_queries_via_groq(abstract, claims)

    seen: dict[str, CandidatePaper] = {}

    with httpx.Client(timeout=30.0) as http_client:
        for idx, query_text in enumerate(queries):
            query_label = "abstract" if idx == 0 else f"claim {idx}"

            max_attempts = settings.SEMANTIC_SCHOLAR_MAX_RETRIES
            for attempt in range(1, max_attempts + 1):
                try:
                    _s2_throttle().wait()
                    response = http_client.get(
                        _BASE_URL,
                        params={
                            "query": query_text,
                            "limit": settings.SEARCH_LIMIT,
                            "fields": _FIELDS,
                            "sort": "citationCount:desc",
                        },
                        headers=headers,
                    )
                    response.raise_for_status()
                    data = response.json()

                    papers_found = 0
                    for paper in data.get("data", []):
                        paper_id = paper.get("paperId", "")
                        if not paper_id or paper_id in seen:
                            continue

                        embedding_obj = paper.get("embedding")
                        embedding_vec = None
                        if isinstance(embedding_obj, dict):
                            embedding_vec = embedding_obj.get("vector")

                        seen[paper_id] = CandidatePaper(
                            paper_id=paper_id,
                            title=paper.get("title", "Unknown Title"),
                            abstract=paper.get("abstract"),
                            url=paper.get("url"),
                            embedding=embedding_vec,
                        )
                        papers_found += 1

                    logger.info(
                        "🔍 Query %d/%d (%s): +%d papers (total unique: %d)",
                        idx + 1, len(queries), query_label,
                        papers_found, len(seen),
                    )
                    break # Success!

                except httpx.HTTPStatusError as e:
                    if e.response.status_code == 429 and attempt < max_attempts:
                        wait_time = settings.SEMANTIC_SCHOLAR_RETRY_BACKOFF_SECONDS * attempt
                        logger.warning("⚠️ Semantic Scholar 429 for %s. Retrying in %.1fs...", query_label, wait_time)
                        time.sleep(wait_time)
                        continue
                        
                    logger.warning(
                        "⚠️ Semantic Scholar HTTP %d for %s: %s",
                        e.response.status_code, query_label, e,
                    )
                    break

                except httpx.RequestError as e:
                    logger.warning(
                        "⚠️ Semantic Scholar network error for %s: %s",
                        query_label, e,
                    )
                    break

    candidates = list(seen.values())
    logger.info("✅ Retrieval complete: %d unique candidate papers", len(candidates))
    return candidates
