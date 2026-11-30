"""
repository.py — Where Journal Profiles Come From
===================================================
`JournalProfileRepository` is the port. Today profiles are YAML files
shipped with the app; later the Requirement Parser (architecture §2)
can store parsed journal guidelines in PostgreSQL behind the same
interface — nothing downstream changes.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional

import yaml
from pydantic import ValidationError

from app.journals.errors import ProfileConfigurationError
from app.journals.models import JournalProfile


class JournalProfileRepository(ABC):
    """Read access to journal profile layers."""

    @abstractmethod
    def get(self, profile_id: str) -> Optional[JournalProfile]:
        """Return one profile layer, or None if unknown."""

    @abstractmethod
    def list(self) -> list[JournalProfile]:
        """Return every profile layer (selectable or not)."""


class YamlJournalProfileRepository(JournalProfileRepository):
    """
    Loads every `*.yaml` under a directory (recursively) once, at
    construction. Sub-folders are just organisation, e.g.
    `profiles/journals/elsevier/pattern-recognition.yaml`.
    """

    def __init__(self, profiles_dir: Path) -> None:
        if not profiles_dir.is_dir():
            raise ProfileConfigurationError(f"Profiles directory not found: {profiles_dir}")
        self._profiles = self._load(profiles_dir)

    def get(self, profile_id: str) -> Optional[JournalProfile]:
        return self._profiles.get(profile_id)

    def list(self) -> list[JournalProfile]:
        return list(self._profiles.values())

    @staticmethod
    def _load(profiles_dir: Path) -> dict[str, JournalProfile]:
        profiles: dict[str, JournalProfile] = {}
        for path in sorted(profiles_dir.rglob("*.yaml")):
            try:
                data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
                profile = JournalProfile.model_validate(data)
            except (yaml.YAMLError, ValidationError) as exc:
                raise ProfileConfigurationError(f"Invalid profile file {path.name}: {exc}") from exc
            if profile.id in profiles:
                raise ProfileConfigurationError(
                    f"Duplicate profile id '{profile.id}' in {path.name}"
                )
            profiles[profile.id] = profile
        return profiles
