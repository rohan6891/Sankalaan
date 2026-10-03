"""factory.py — Build the journal catalog from configuration."""

from __future__ import annotations

from app.config import Settings
from app.journals.catalog import JournalCatalog
from app.journals.repository import YamlJournalProfileRepository


def build_journal_catalog(settings: Settings) -> JournalCatalog:
    cfg = settings.journals
    catalog = JournalCatalog(
        repository=YamlJournalProfileRepository(cfg.resolved_profiles_dir),
        default_profile_id=cfg.default_profile,
    )
    if cfg.validate_on_startup:
        catalog.validate_all()
    return catalog
