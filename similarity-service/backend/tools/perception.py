"""
perception.py — Tool 3: Groq Document Parser
================================================
Extracts text locally using PyMuPDF from raw PDF bytes, then sends
the text to Groq to extract the original abstract and novel claims.

Uses Groq's JSON mode to enforce structured output.

Flow:  PDF bytes -> local text extraction -> Groq API -> ExtractionResult
"""

import json
import logging
from functools import lru_cache
import time

import fitz  # PyMuPDF
from groq import Groq

from config import get_settings
from models import ExtractionResult

logger = logging.getLogger(__name__)
settings = get_settings()

# ── Groq client: created on first use (importing this module needs no API key) ──
@lru_cache(maxsize=1)
def _client() -> Groq:
    return Groq(api_key=settings.GROQ_API_KEY)

# ── System prompt for scientific data extraction ────────────────────────
_EXTRACTION_SYSTEM_PROMPT = """
You are a specialized scientific data extraction engine operating within a strict programmatic pipeline. 
Read the provided research paper text. Your task is threefold:
1. Identify and extract the exact title of the research paper.
2. Locate and extract the verbatim text of the paper's abstract.
3. Isolate the unique claims that define the core value proposition and original ideas of this specific paper. Disregard background context, literature reviews, and boilerplate introductory statements.

CRITICAL INSTRUCTION: You MUST extract the ENTIRE, COMPLETE abstract from start to finish. DO NOT summarize, DO NOT truncate, and DO NOT use ellipses (...). Your extracted abstract must be a 1:1 verbatim match of the entire abstract text.

You must reply in valid JSON format using this exact schema:
{
  "extracted_title": "The exact title of the research paper.",
  "extracted_abstract": "The exact, verbatim text block of the research paper's original abstract. Do not summarize or alter it. Extract every single word.",
  "claims": [
    "claim 1",
    "claim 2"
  ]
}
""".strip()

def _extract_text_from_pdf(pdf_bytes: bytes) -> str:
    """Locally extract text from raw PDF bytes using PyMuPDF."""
    text = ""
    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        for page in doc:
            text += page.get_text()
        return text
    except Exception as e:
        logger.error("PyMuPDF extraction failed: %s", e)
        raise RuntimeError(f"Local PDF text extraction failed: {e}")

def extract_document(pdf_bytes: bytes) -> ExtractionResult:
    """
    Extract text locally and send to Groq for structured extraction.
    """
    logger.info("🔬 Extracting text locally from %d bytes of PDF...", len(pdf_bytes))
    
    paper_text = _extract_text_from_pdf(pdf_bytes)
    
    # Truncate text if it's monstrously large to avoid context limits
    # Llama-3.1-70b has a large context, but we want to be fast and safe
    max_chars = 50000 
    if len(paper_text) > max_chars:
        logger.warning("Paper text is very long (%d chars). Truncating to %d chars.", len(paper_text), max_chars)
        paper_text = paper_text[:max_chars]
        
    logger.info("🤖 Sending %d characters to Groq for analysis...", len(paper_text))

    try:
        response = None
        for attempt in range(1, 4):
            try:
                response = _client().chat.completions.create(
                    model=settings.GROQ_MODEL,
                    messages=[
                        {"role": "system", "content": _EXTRACTION_SYSTEM_PROMPT},
                        {"role": "user", "content": f"Extract abstract and claims from this paper:\n\n{paper_text}"}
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

        # Parse the structured JSON response
        result_json = json.loads(response.choices[0].message.content)
        extraction = ExtractionResult(**result_json)

        logger.info(
            "✅ Extraction complete — abstract: %d chars, claims: %d",
            len(extraction.extracted_abstract),
            len(extraction.claims),
        )
        return extraction

    except json.JSONDecodeError as e:
        logger.error("Groq returned non-JSON response: %s", e)
        raise RuntimeError(f"Groq returned invalid JSON: {e}")
    except Exception as e:
        logger.error("Groq extraction failed: %s", e)
        raise RuntimeError(f"Groq extraction failed: {e}")
