"""Shared pytest fixtures."""

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from app.agent import AgentDependencies, FormattingAgent
from app.config import JournalSettings, RenderingSettings, Settings, ValidationSettings, get_settings
from app.formatting.rendering.latex.renderer import LatexRenderer
from app.journals.catalog import JournalCatalog
from app.journals.repository import YamlJournalProfileRepository
from app.validation import FormattingValidator, default_checks
from tests.stubs import FakeAssistant, FakeCompiler, FakeInterpreter

# Unit tests use fake (tiny) PDFs; PDF-measured checks run in the integration suites
TEXT_ONLY_VALIDATION = ValidationSettings(
    disabled_checks=["content.preserved", "layout.font_size", "layout.columns", "layout.paper_size"]
)

# Every env var the Settings object can read — cleared so the developer's
# shell or backend/.env never leaks into a test.
_SETTINGS_ENV_VARS = [
    "GROQ_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY",
    "DATABASE_URL", "MINIO_ACCESS_KEY", "MINIO_SECRET_KEY",
]


@pytest.fixture
def clean_env(monkeypatch):
    """Remove secrets and any GROUP__FIELD overrides from the environment."""
    import os

    for name in _SETTINGS_ENV_VARS:
        monkeypatch.delenv(name, raising=False)
    for name in list(os.environ):
        if "__" in name and name.split("__")[0].lower() in Settings.model_fields:
            monkeypatch.delenv(name, raising=False)
    get_settings.cache_clear()
    yield monkeypatch
    get_settings.cache_clear()


@pytest.fixture
def make_settings(clean_env):
    """Build Settings from explicit env vars only (no .env file)."""

    def _make(**env: str) -> Settings:
        for key, value in env.items():
            clean_env.setenv(key, value)
        return Settings(_env_file=None)

    return _make


@pytest.fixture(scope="session")
def catalog() -> JournalCatalog:
    """The journal profiles shipped with the app."""
    return JournalCatalog(YamlJournalProfileRepository(JournalSettings().resolved_profiles_dir), "generic")


@pytest.fixture
def make_agent(catalog):
    """A Formatting Agent wired with fakes (no LLM, no TeX)."""

    def _make(interpreter=None, assistant=None, compiler=None, max_fix_rounds=2, checkpointer=None):
        deps = AgentDependencies(
            journals=catalog,
            renderer=LatexRenderer(RenderingSettings().resolved_templates_dir),
            compiler=compiler or FakeCompiler(),
            validator=FormattingValidator(default_checks(), TEXT_ONLY_VALIDATION),
            interpreter=interpreter or FakeInterpreter(),
            assistant=assistant or FakeAssistant(),
            max_fix_rounds=max_fix_rounds,
        )
        return FormattingAgent(deps, checkpointer or InMemorySaver())

    return _make
