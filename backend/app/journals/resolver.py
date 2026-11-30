"""
resolver.py — Layered Requirement Resolution
===============================================
Turns a profile id (+ article type + user overrides) into one complete,
validated `JournalRequirements`:

    base  →  publisher  →  journal  →  article type  →  user overrides
    (root)                 (optional)                    (per request)

Each `extends` hop adds a layer; article-type layers are collected along
the same chain (a journal can refine its publisher's 'research' type).
"""

from __future__ import annotations

from typing import Any, Optional

from pydantic import ValidationError

from app.journals.errors import (
    ArticleTypeNotFoundError,
    InvalidRequirementsError,
    JournalNotFoundError,
    ProfileConfigurationError,
)
from app.journals.merge import deep_merge
from app.journals.models import ArticleTypeLayer, JournalProfile, JournalRequirements
from app.journals.repository import JournalProfileRepository


class RequirementsResolver:
    """Merges profile layers into resolved requirements."""

    def __init__(self, repository: JournalProfileRepository) -> None:
        self._repository = repository

    # ── Public API ────────────────────────────────────────────

    def chain(self, profile_id: str) -> list[JournalProfile]:
        """Inheritance chain, root first (e.g. [base, elsevier, pattern-recognition])."""
        chain: list[JournalProfile] = []
        seen: set[str] = set()
        current: Optional[str] = profile_id
        while current is not None:
            if current in seen:
                raise ProfileConfigurationError(
                    f"Inheritance cycle: {' → '.join([*seen, current])}"
                )
            profile = self._repository.get(current)
            if profile is None:
                if current == profile_id:
                    raise JournalNotFoundError(profile_id)
                raise ProfileConfigurationError(
                    f"'{chain[-1].id}' extends unknown profile '{current}'"
                )
            seen.add(current)
            chain.append(profile)
            current = profile.extends
        return list(reversed(chain))

    def article_types(self, profile_id: str) -> dict[str, ArticleTypeLayer]:
        """Article types available for a profile (merged along the chain)."""
        merged: dict[str, ArticleTypeLayer] = {}
        for layer in self.chain(profile_id):
            for type_id, type_layer in layer.article_types.items():
                previous = merged.get(type_id)
                merged[type_id] = (
                    type_layer
                    if previous is None
                    else ArticleTypeLayer(
                        label=type_layer.label or previous.label,
                        description=type_layer.description or previous.description,
                        requirements=deep_merge(previous.requirements, type_layer.requirements),
                    )
                )
        return merged

    def default_article_type(self, profile_id: str) -> str:
        """Most specific `default_article_type` along the chain."""
        for layer in reversed(self.chain(profile_id)):
            if layer.default_article_type:
                return layer.default_article_type
        available = list(self.article_types(profile_id))
        if not available:
            raise ProfileConfigurationError(f"Profile '{profile_id}' defines no article types")
        return available[0]

    def resolve(
        self,
        profile_id: str,
        article_type: Optional[str] = None,
        overrides: Optional[dict[str, Any]] = None,
    ) -> JournalRequirements:
        """Resolve the complete requirements for one journal + article type."""
        chain = self.chain(profile_id)
        types = self.article_types(profile_id)
        article_type = article_type or self.default_article_type(profile_id)
        if article_type not in types:
            raise ArticleTypeNotFoundError(profile_id, article_type, list(types))

        rules: dict[str, Any] = {}
        layers: list[str] = []
        for layer in chain:
            rules = deep_merge(rules, layer.requirements)
            layers.append(layer.id)

        type_layer = types[article_type]
        rules = deep_merge(rules, type_layer.requirements)
        layers.append(f"{profile_id}:{article_type}")

        if overrides:
            rules = deep_merge(rules, overrides)
            layers.append("user-overrides")

        profile = chain[-1]
        try:
            return JournalRequirements.model_validate(
                {
                    **rules,
                    "profile_id": profile.id,
                    "profile_version": profile.version,
                    "name": profile.name,
                    "publisher": profile.publisher,
                    "article_type": article_type,
                    "article_type_label": type_layer.label or article_type,
                    "source_url": profile.source_url,
                    "layers": layers,
                }
            )
        except ValidationError as exc:
            source = "user overrides" if overrides else f"profile '{profile_id}'"
            raise InvalidRequirementsError(
                f"Requirements from {source} ({article_type}) are invalid: {exc}"
            ) from exc
