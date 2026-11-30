"""
catalog.py — Journal Catalog (facade used by API, agents and validators)
===========================================================================
The single entry point for "which journals exist?" (the selector) and
"what are the rules for this one?" (everything downstream).
"""

from __future__ import annotations

from typing import Any, Optional

from app.journals.models import ArticleTypeSummary, JournalRequirements, JournalSummary
from app.journals.repository import JournalProfileRepository
from app.journals.resolver import RequirementsResolver


class JournalCatalog:
    def __init__(self, repository: JournalProfileRepository, default_profile_id: str) -> None:
        self._repository = repository
        self._resolver = RequirementsResolver(repository)
        self._default_profile_id = default_profile_id

    @property
    def default_profile_id(self) -> str:
        return self._default_profile_id

    def list_journals(self) -> list[JournalSummary]:
        """Selectable journals, grouped by publisher then name."""
        summaries = [
            self.get_summary(p.id) for p in self._repository.list() if p.selectable
        ]
        return sorted(summaries, key=lambda s: (s.publisher.casefold(), s.name.casefold()))

    def get_summary(self, profile_id: str) -> JournalSummary:
        profile = self._resolver.chain(profile_id)[-1]
        default_type = self._resolver.default_article_type(profile_id)
        defaults = self._resolver.resolve(profile_id, default_type)
        return JournalSummary(
            id=profile.id,
            name=profile.name,
            publisher=profile.publisher,
            description=profile.description,
            version=profile.version,
            source_url=profile.source_url,
            default_article_type=default_type,
            article_types=[
                ArticleTypeSummary(
                    id=type_id,
                    label=layer.label or type_id,
                    description=layer.description or "",
                    document_class=self._resolver.resolve(profile_id, type_id).template.document_class,
                )
                for type_id, layer in self._resolver.article_types(profile_id).items()
            ],
            document_class=defaults.template.document_class,
            columns=defaults.layout.columns,
            font_size_pt=defaults.layout.font_size_pt,
            citation_style=defaults.citations.style,
        )

    def document_classes(self) -> list[str]:
        """Every document class used by a selectable journal (for compiler capability checks)."""
        return sorted({
            article_type.document_class
            for journal in self.list_journals()
            for article_type in journal.article_types
        })

    def resolve(
        self,
        profile_id: Optional[str] = None,
        article_type: Optional[str] = None,
        overrides: Optional[dict[str, Any]] = None,
    ) -> JournalRequirements:
        """Resolved requirements; falls back to the configured default journal."""
        return self._resolver.resolve(profile_id or self._default_profile_id, article_type, overrides)

    def validate_all(self) -> None:
        """Resolve every selectable journal × article type — fail fast on bad data."""
        for profile in self._repository.list():
            if not profile.selectable:
                continue
            for article_type in self._resolver.article_types(profile.id):
                self._resolver.resolve(profile.id, article_type)
        self._resolver.chain(self._default_profile_id)
