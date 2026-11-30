"""Fixtures for journal requirement tests."""

import shutil
from pathlib import Path

import pytest
import yaml

from app.config import JournalSettings
from app.journals.catalog import JournalCatalog
from app.journals.repository import YamlJournalProfileRepository

SHIPPED_PROFILES = JournalSettings().resolved_profiles_dir


@pytest.fixture
def profiles_dir(tmp_path: Path) -> Path:
    """A writable copy of the shipped profiles."""
    target = tmp_path / "profiles"
    shutil.copytree(SHIPPED_PROFILES, target)
    return target


@pytest.fixture
def add_profile(profiles_dir: Path):
    """Write an extra profile layer into the temp profiles dir."""

    def _add(data: dict, filename: str | None = None) -> Path:
        path = profiles_dir / "journals" / (filename or f"{data['id']}.yaml")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
        return path

    return _add


@pytest.fixture
def make_catalog(profiles_dir: Path):
    def _make(default_profile: str = "generic") -> JournalCatalog:
        return JournalCatalog(YamlJournalProfileRepository(profiles_dir), default_profile)

    return _make
