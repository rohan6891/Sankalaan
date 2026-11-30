"""Agent test helpers (the `make_agent` fixture lives in tests/conftest.py)."""

import asyncio
import sys

import pytest

from app.documents.models import Manuscript, Section


def pytest_asyncio_loop_factories(config, item):
    """psycopg's async driver (PostgreSQL checkpointer) needs a selector loop on Windows."""
    if sys.platform == "win32":
        return {"selector": asyncio.SelectorEventLoop}
    return {"default": asyncio.new_event_loop}


@pytest.fixture
def manuscript() -> Manuscript:
    return Manuscript(
        content_format="plain",
        title="Edge Caching for Video",
        authors=["Jane Doe"],
        affiliations=["Example University, India"],
        abstract="We cache video at the network edge. " * 25,
        keywords=["caching", "video"],
        sections=[Section(heading=h, source_heading=h, content="Text with a citation [1].")
                  for h in ["Introduction", "Methodology", "Results", "Conclusion"]],
        references=["A. B, Caching, 2020."],
    )


def initial_state(manuscript, journal="generic", article_type=None, instructions=""):
    return {
        "session_id": "s1",
        "base_version_id": "v1",
        "journal_id": journal,
        "article_type": article_type,
        "instructions": instructions,
        "manuscript": manuscript.model_dump(mode="json"),
    }


async def drain(stream) -> list:
    return [event async for event in stream]
