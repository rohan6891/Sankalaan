"""
container.py — Composition Root
==================================
The ONE place where concrete implementations are chosen and wired
together from configuration. Everything else depends on abstractions.

The container is framework-independent: the FastAPI app holds one in
`app.state.container`, and a future workflow orchestrator (or a test,
or a CLI) can build its own with `await Container.build(settings)` and
use the Formatting Agent without any HTTP layer.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from app.agent.formatting_agent import FormattingAgentService
from app.compiler.engine import CompilationEngine
from app.compiler.factory import build_compilation_engine
from app.config import Settings
from app.db.base import BaseDatabaseRepository
from app.db.factory import build_repository
from app.documents import DocumentProcessor
from app.documents.factory import build_document_processor
from app.journals import JournalCatalog
from app.journals.factory import build_journal_catalog
from app.llm import AbstractLLMProvider, build_llm_provider
from app.storage.base import BaseArtifactStorage
from app.storage.factory import build_storage

logger = logging.getLogger(__name__)


@dataclass
class Container:
    """Fully wired application services."""

    settings: Settings
    storage: BaseArtifactStorage
    repository: BaseDatabaseRepository
    llm_provider: AbstractLLMProvider
    compiler: CompilationEngine
    journals: JournalCatalog
    documents: DocumentProcessor

    @classmethod
    async def build(cls, settings: Settings) -> "Container":
        """Build every component from configuration and open connections."""
        storage = build_storage(settings)
        repository = build_repository(settings)
        llm_provider = build_llm_provider(settings)
        compiler = build_compilation_engine(settings, storage)
        journals = build_journal_catalog(settings)
        documents = build_document_processor(settings, llm_provider)

        await repository.initialize()
        logger.info(
            "Container ready: storage=%s db=%s llm=%s compiler=%s journals=%d",
            settings.storage.backend,
            settings.database.backend,
            llm_provider.describe(),
            settings.compiler.backend,
            len(journals.list_journals()),
        )
        return cls(
            settings=settings,
            storage=storage,
            repository=repository,
            llm_provider=llm_provider,
            compiler=compiler,
            journals=journals,
            documents=documents,
        )

    def formatting_agent(self) -> FormattingAgentService:
        """A Formatting Agent bound to the configured LLM provider."""
        return FormattingAgentService(llm_provider=self.llm_provider)

    async def aclose(self) -> None:
        """Release external resources (DB pools, ...)."""
        await self.repository.close()
