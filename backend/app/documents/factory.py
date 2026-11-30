"""factory.py — Build the document processor from configuration."""

from __future__ import annotations

from app.config import Settings
from app.documents.extraction.registry import ExtractorRegistry, default_extractors
from app.documents.processor import DocumentProcessor
from app.documents.structuring.assembler import ManuscriptAssembler
from app.documents.structuring.auto import AutoSectionDetector
from app.documents.structuring.base import SectionDetector
from app.documents.structuring.heuristic import HeuristicSectionDetector
from app.documents.structuring.llm import LLMSectionDetector
from app.llm import AbstractLLMProvider


def build_section_detector(settings: Settings, llm_provider: AbstractLLMProvider) -> SectionDetector:
    cfg = settings.documents
    rule_based = HeuristicSectionDetector()
    llm_based = LLMSectionDetector(llm_provider, max_input_chars=cfg.llm_max_input_chars)
    strategies: dict[str, SectionDetector] = {
        "heuristic": rule_based,
        "llm": llm_based,
        "auto": AutoSectionDetector(rule_based, llm_based, min_sections=cfg.min_detected_sections),
    }
    return strategies[cfg.section_detection]


def build_document_processor(settings: Settings, llm_provider: AbstractLLMProvider) -> DocumentProcessor:
    cfg = settings.documents
    return DocumentProcessor(
        extractors=ExtractorRegistry(default_extractors(), cfg.allowed_extensions),
        detector=build_section_detector(settings, llm_provider),
        assembler=ManuscriptAssembler(),
        max_upload_bytes=cfg.max_upload_mb * 1_048_576,
    )
