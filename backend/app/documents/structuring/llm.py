"""
llm.py — LLM-assisted section detection (for unstructured text)
==================================================================
The LLM only answers "where does each part start?" by copying short
verbatim anchors. It never returns or rewrites content: the assembler
slices the original text at those anchors, and any anchor that cannot
be found in the text is reported and ignored.
"""

from __future__ import annotations

from typing import Literal

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from app.documents.models import Boundary, DocumentOutline, ExtractedDocument, PartKind
from app.documents.structuring.base import SectionDetector
from app.journals.models import StructureRules
from app.llm import AbstractLLMProvider

SYSTEM_PROMPT = """You locate the structure of a research manuscript. The text may be messy: \
lower-case, without punctuation, or without line breaks.

Return the parts IN DOCUMENT ORDER. For every part:
- `start_text`: the first 4–10 words of the part, COPIED CHARACTER-FOR-CHARACTER from the \
manuscript (same spelling, same case, same numbering). Include the heading label if the part has one.
- `label`: the heading label exactly as written at the start of the part (e.g. "1 introduction", \
"Abstract—", "II. RELATED WORK"); empty if the part has no label (title, author names).
- `clean_heading`: the same heading properly capitalised WITHOUT numbering (e.g. "Introduction"). \
Only change capitalisation/punctuation — never rename. Empty for title/authors/affiliations.
- `items`: ONLY for authors, affiliations and keywords — each item copied verbatim.

Part kinds: title, authors, affiliations, abstract, keywords, section, references.
Use `section` for every body heading (with `level` 1/2/3 for section/subsection/subsubsection).
Never invent parts that are not in the text and never paraphrase."""

USER_PROMPT = """Known section names for this journal (headings may also be numbered or use synonyms):
{known_sections}

Manuscript:
<<<
{text}
>>>"""


class OutlineEntry(BaseModel):
    kind: Literal["title", "authors", "affiliations", "abstract", "keywords", "section", "references"]
    start_text: str = Field(description="First 4–10 words of the part, copied verbatim")
    label: str = Field(default="", description="Heading label exactly as written; empty if none")
    clean_heading: str = Field(default="", description="Capitalised heading without numbering")
    level: int = Field(default=1, ge=1, le=4)
    items: list[str] = Field(default_factory=list, description="Verbatim authors/affiliations/keywords")


class LLMOutline(BaseModel):
    entries: list[OutlineEntry]


class LLMSectionDetector(SectionDetector):
    name = "llm"

    def __init__(self, llm_provider: AbstractLLMProvider, max_input_chars: int) -> None:
        self._llm = llm_provider.get_chat_model().with_structured_output(LLMOutline)
        self._max_input_chars = max_input_chars

    async def detect(self, document: ExtractedDocument, structure: StructureRules) -> DocumentOutline:
        known = ", ".join(
            f"{name} ({', '.join(structure.section_aliases.get(name, []))})"
            if structure.section_aliases.get(name) else name
            for name in dict.fromkeys([*structure.required_sections, *structure.section_aliases])
        )
        outline: LLMOutline = await self._llm.ainvoke([
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=USER_PROMPT.format(
                known_sections=known, text=document.text[: self._max_input_chars]
            )),
        ])
        return DocumentOutline(
            detector=self.name,
            boundaries=[
                Boundary(
                    kind=PartKind(entry.kind),
                    anchor=entry.start_text,
                    label=entry.label,
                    display=entry.clean_heading,
                    level=entry.level,
                    items=entry.items,
                )
                for entry in outline.entries
                if entry.start_text.strip()
            ],
        )
