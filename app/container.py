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
from app.config import Settings
from app.db.base import BaseDatabaseRepository
from app.db.factory import build_repository
from app.documents import DocumentProcessor
from app.documents.factory import build_document_processor
from app.formatting import DocumentConverter, DocumentRenderer, LatexCompiler
from app.formatting.factory import build_compiler, build_converter, build_renderer
from app.journals import JournalCatalog
from app.journals.factory import build_journal_catalog
from app.llm import AbstractLLMProvider, build_llm_provider
from app.services.formatting_pipeline import FormattingPipeline
from app.storage.base import BaseArtifactStorage
from app.storage.factory import build_storage
from app.validation import FormattingValidator
from app.validation.factory import build_validator

logger = logging.getLogger(__name__)


@dataclass
class Container:
    """Fully wired application services."""

    settings: Settings
    storage: BaseArtifactStorage
    repository: BaseDatabaseRepository
    llm_provider: AbstractLLMProvider
    journals: JournalCatalog
    documents: DocumentProcessor
    renderer: DocumentRenderer
    compiler: LatexCompiler
    converter: DocumentConverter
    validator: FormattingValidator

    @classmethod
    async def build(cls, settings: Settings) -> "Container":
        """Build every component from configuration and open connections."""
        llm_provider = build_llm_provider(settings)
        container = cls(
            settings=settings,
            storage=build_storage(settings),
            repository=build_repository(settings),
            llm_provider=llm_provider,
            journals=build_journal_catalog(settings),
            documents=build_document_processor(settings, llm_provider),
            renderer=build_renderer(settings),
            compiler=build_compiler(settings),
            converter=build_converter(settings),
            validator=build_validator(settings),
        )
        await container.repository.initialize()
        logger.info(
            "Container ready: storage=%s db=%s llm=%s compiler=%s journals=%d",
            settings.storage.backend,
            settings.database.backend,
            llm_provider.describe(),
            settings.compiler.backend,
            len(container.journals.list_journals()),
        )
        return container

    def formatting_agent(self) -> FormattingAgentService:
        """A Formatting Agent bound to the configured LLM provider."""
        return FormattingAgentService(llm_provider=self.llm_provider)

    def formatting_pipeline(self) -> FormattingPipeline:
        return FormattingPipeline(
            repository=self.repository,
            storage=self.storage,
            output_bucket=self.settings.storage.buckets.outputs,
            journals=self.journals,
            documents=self.documents,
            agent=self.formatting_agent(),
            renderer=self.renderer,
            compiler=self.compiler,
            validator=self.validator,
        )

    async def aclose(self) -> None:
        """Release external resources (DB pools, ...)."""
        await self.repository.close()
