"""
assistant.py — Content edits the user explicitly approved
============================================================
Formatting never changes wording on its own. These helpers run ONLY when
the user picked an option such as "Shorten the abstract with AI"; the
result becomes a new version the user can compare and revert.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from langchain_core.messages import HumanMessage, SystemMessage

from app.llm import AbstractLLMProvider


class ContentAssistant(ABC):
    @abstractmethod
    async def condense(self, text: str, max_words: int) -> str:
        """Shorten `text` to at most `max_words` words, keeping its meaning."""


_CONDENSE = """Shorten the following academic abstract to at most {max_words} words.
Keep every key finding, number, method name and technical term. Do not add claims, citations or
information that is not in the original. Keep the author's terminology. Return only the abstract text."""


class LLMContentAssistant(ContentAssistant):
    def __init__(self, llm_provider: AbstractLLMProvider) -> None:
        self._llm = llm_provider.get_chat_model()

    async def condense(self, text: str, max_words: int) -> str:
        response = await self._llm.ainvoke([
            SystemMessage(content=_CONDENSE.format(max_words=max_words)),
            HumanMessage(content=text),
        ])
        return str(response.content).strip()
