"""
adjudicator.py — Tool 4: Groq Reasoning Layer
=================================================
For every match flagged in Tier 1 or Tier 2, this tool sends the source
text (abstract or claim) alongside the matched paper's title and abstract
to Groq for a concise 2–3 sentence explanation of the intellectual
overlap.

This prevents a "black box" experience — users understand *why* a
semantic match was flagged, not just that it crossed a numerical threshold.

Flow:  flagged MatchResult → Groq API → MatchResult.ai_reasoning populated
"""

import json
import logging
from functools import lru_cache
import time
from copy import deepcopy

from groq import Groq

from config import get_settings
from models import MatchResult

logger = logging.getLogger(__name__)
settings = get_settings()

# ── Groq client: created on first use (importing this module needs no API key) ──
@lru_cache(maxsize=1)
def _client() -> Groq:
    return Groq(api_key=settings.GROQ_API_KEY)

# ── System prompt for academic integrity adjudication ───────────────────
_ADJUDICATION_SYSTEM_PROMPT = """
You are an expert academic integrity adjudicator. 
Text A represents a claim or abstract from a newly uploaded document. Text B is an abstract from an existing published paper.
Explain concisely (in 2-3 sentences maximum) exactly how these two texts describe the same underlying scientific concept, methodology, or core research idea, despite using completely different phrasing or vocabulary. Focus exclusively on the overlapping intellectual core.
""".strip()

_NOVELTY_SYSTEM_PROMPT = """
You are an expert scientific adjudicator evaluating the novelty of a newly uploaded paper based on semantic similarity search results against published literature.

You will receive a summary of matches found. A high number of flagged matches or high similarity scores indicates the ideas are NOT novel (they already exist in the literature). 
A low number of matches or low similarity scores indicates the ideas ARE novel.

Return a valid JSON object matching exactly this schema:
{
  "is_novel": true or false,
  "final_judgement": "A crisp, 1-2 sentence final verdict on whether the core ideas are novel or if they heavily overlap with existing literature."
}
""".strip()



def _explain_single_match(match: MatchResult) -> MatchResult:
    """
    Generate an AI reasoning explanation for a single flagged match.
    """
    if not match.is_flagged:
        return match

    prompt = (
        f"**Text A (Uploaded Document):**\n"
        f"{match.source_text}\n\n"
        f"**Text B (Published Paper: \"{match.matched_paper_title}\"):**\n"
        f"{match.matched_paper_abstract or 'Abstract not available.'}"
    )

    try:
        response = None
        for attempt in range(1, 4):
            try:
                response = _client().chat.completions.create(
                    model=settings.GROQ_MODEL,
                    messages=[
                        {"role": "system", "content": _ADJUDICATION_SYSTEM_PROMPT},
                        {"role": "user", "content": prompt}
                    ],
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

        match.ai_reasoning = response.choices[0].message.content.strip()
        logger.info(
            "💡 Reasoning generated for: %s (%.1f%%)",
            match.matched_paper_title[:40],
            match.similarity_score * 100,
        )
    except Exception as e:
        logger.warning(
            "⚠️ Groq reasoning failed for '%s': %s",
            match.matched_paper_title[:40], e,
        )
        match.ai_reasoning = "AI reasoning unavailable due to a processing error."

    return match


def explain_matches(
    tier1_matches: list[MatchResult],
    tier2_matches: list[MatchResult],
) -> tuple[list[MatchResult], list[MatchResult]]:
    """
    Enrich all flagged matches from both tiers with AI-generated
    reasoning explanations from Groq.
    """
    # Deep copy to avoid mutating the caller's data
    t1 = [deepcopy(m) for m in tier1_matches]
    t2 = [deepcopy(m) for m in tier2_matches]

    flagged_count = sum(1 for m in t1 + t2 if m.is_flagged)
    logger.info("🧠 Generating AI reasoning for %d flagged matches...", flagged_count)

    t1_explained = [_explain_single_match(m) for m in t1]
    t2_explained = [_explain_single_match(m) for m in t2]

    logger.info("✅ All reasoning explanations generated")
    return t1_explained, t2_explained


def judge_overall_novelty(
    tier1_matches: list[MatchResult],
    tier2_matches: list[MatchResult],
    candidates_checked: int,
) -> tuple[bool | None, str]:
    """
    Summarise the novelty assessment.

    Returns (is_novel, judgement):
      True  — nothing crossed the thresholds (worded as "no overlap found",
              never as proof of novelty: only abstracts of the retrieved
              papers were compared)
      False — the LLM judged the flagged overlap to be high
      None  — could not be determined (the LLM step failed / gave no verdict)
    """
    logger.info("🧠 Generating final AI judgement on novelty...")
    t1_flags = [m for m in tier1_matches if m.is_flagged]
    t2_flags = [m for m in tier2_matches if m.is_flagged]

    if candidates_checked == 0:
        return None, ("None of the retrieved papers had an abstract and embedding to compare "
                      "against, so novelty could not be assessed.")

    if not t1_flags and not t2_flags:
        logger.info("✅ No flags found. Fast-pathing to NOVEL.")
        return True, (
            f"No abstract or claim overlap above the thresholds among the {candidates_checked} "
            "retrieved papers. Only their abstracts were compared, so this is not proof of novelty."
        )

    prompt = (
        f"Tier 1 (Macro Abstract) Flags: {len(t1_flags)}\n"
        f"Tier 2 (Micro Claim) Flags: {len(t2_flags)}\n\n"
        "Highest overlaps:\n"
    )
    for m in (t1_flags + t2_flags)[:5]:  # Send top 5 for context
        prompt += f"- {m.matched_paper_title} (Score: {m.similarity_score * 100:.1f}%)\n"

    try:
        response = None
        for attempt in range(1, 4):
            try:
                response = _client().chat.completions.create(
                    model=settings.GROQ_MODEL,
                    messages=[
                        {"role": "system", "content": _NOVELTY_SYSTEM_PROMPT},
                        {"role": "user", "content": prompt}
                    ],
                    response_format={"type": "json_object"},
                    temperature=0.1,
                )
                break
            except Exception as e:
                if "429" in str(e) and attempt < 3:
                    wait_time = 2 ** attempt
                    time.sleep(wait_time)
                else:
                    raise

        result = json.loads(response.choices[0].message.content)
        verdict = result.get("is_novel")
        is_novel = verdict if isinstance(verdict, bool) else None
        judgement = result.get("final_judgement") or "See the flagged matches below."

        logger.info("✅ Final Judgement: %s",
                    {True: "NOVEL", False: "NOT NOVEL", None: "UNDETERMINED"}[is_novel])
        return is_novel, judgement
        
    except Exception as e:
        logger.warning("⚠️ Groq novelty judgement failed: %s", e)
        # an AI failure is not evidence of overlap: report "undetermined", not "not novel"
        return None, (
            f"Novelty could not be assessed automatically (AI step failed). "
            f"{len(t1_flags) + len(t2_flags)} match(es) crossed the thresholds — review them below."
        )
