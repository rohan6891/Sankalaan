"""Fixtures for formatting tool tests."""

import pytest

from app.config import JournalSettings, RenderingSettings
from app.documents.models import Manuscript, Section
from app.formatting.rendering.latex.renderer import LatexRenderer
from app.journals.catalog import JournalCatalog
from app.journals.repository import YamlJournalProfileRepository


@pytest.fixture(scope="session")
def catalog() -> JournalCatalog:
    return JournalCatalog(YamlJournalProfileRepository(JournalSettings().resolved_profiles_dir), "generic")


@pytest.fixture(scope="session")
def renderer() -> LatexRenderer:
    return LatexRenderer(RenderingSettings().resolved_templates_dir)


@pytest.fixture
def manuscript() -> Manuscript:
    return Manuscript(
        content_format="plain",
        title="Edge Caching: 50% Faster & Cheaper",
        authors=["Jane Doe", "John Smith"],
        affiliations=["School of Computing, Example University, India"],
        abstract="We cut cost by 50% with $ and _ chars.\n\nSecond abstract paragraph.",
        keywords=["caching", "video_streaming"],
        sections=[
            Section(heading="Introduction", source_heading="1 Introduction", level=1,
                    content="Video is big &\nwrapped across lines.\n\nNew paragraph."),
            Section(heading="Data", source_heading="1.1 Data", level=2, content="We used data."),
            Section(heading="Acknowledgements", source_heading="Acknowledgements", level=1, content="Thanks."),
        ],
        references=["A. B, Caching #1, 2020.", "C. D, Video, 2021."],
    )
