"""FormattingPipeline: one run end-to-end with stubbed LLM agent and compiler."""

import pytest

from app.config import JournalSettings, RenderingSettings, ValidationSettings
from app.db.memory import InMemoryRepository
from app.documents.extraction.registry import ExtractorRegistry, default_extractors
from app.documents.processor import DocumentProcessor
from app.documents.structuring.assembler import ManuscriptAssembler
from app.documents.structuring.heuristic import HeuristicSectionDetector
from app.formatting import CompileResult, LatexCompiler
from app.formatting.compilation.log_parser import parse_latex_log
from app.formatting.rendering.latex.renderer import LatexRenderer
from app.journals.catalog import JournalCatalog
from app.journals.repository import YamlJournalProfileRepository
from app.schemas.formatting import FormattingPlan
from app.services.formatting_pipeline import FormatRequest, FormattingPipeline, SessionNotFoundError
from app.storage.local_storage import LocalArtifactStorage
from app.validation import FormattingValidator, default_checks

PAPER = "Edge Caching\n\nAbstract: We cache.\n\n1 Introduction\nVideo.\n\n2 Results\nFaster."


class StubAgent:
    async def generate_formatting_plan(self, requirements, raw_text, user_instructions=""):
        return FormattingPlan(document_title="Edge Caching", constraint_warnings=["Abstract is short"])


def _tiny_pdf() -> bytes:
    import fitz

    document = fitz.open()
    document.new_page().insert_text((72, 72), "Edge Caching")
    return document.tobytes()


class StubCompiler(LatexCompiler):
    def __init__(self, succeed: bool) -> None:
        self.succeed, self.sources, self.engines = succeed, [], []

    async def compile(self, source: str, engine: str) -> CompileResult:
        self.sources.append(source)
        self.engines.append(engine)
        log = "Output written on paper.pdf (1 page, 9 bytes)." if self.succeed else "./paper.tex:3: Undefined control sequence."
        return CompileResult(success=self.succeed, pdf=_tiny_pdf() if self.succeed else None,
                             log=log, diagnostics=parse_latex_log(log))


@pytest.fixture
async def setup(tmp_path):
    repository = InMemoryRepository()
    storage = LocalArtifactStorage(tmp_path, public_url_prefix="/api/artifact-content")
    catalog = JournalCatalog(YamlJournalProfileRepository(JournalSettings().resolved_profiles_dir), "generic")
    session = await repository.create_session(journal_id="ieee", article_type="conference")

    def make(succeed: bool = True):
        compiler = StubCompiler(succeed)
        pipeline = FormattingPipeline(
            repository=repository, storage=storage, output_bucket="outputs", journals=catalog,
            documents=DocumentProcessor(ExtractorRegistry(default_extractors(), [".txt"]),
                                        HeuristicSectionDetector(), ManuscriptAssembler(), 10**6),
            agent=StubAgent(), renderer=LatexRenderer(RenderingSettings().resolved_templates_dir),
            compiler=compiler,
            validator=FormattingValidator(default_checks(), ValidationSettings()),
        )
        return pipeline, compiler

    return make, repository, storage, session.session_id


async def _run(pipeline, session_id, **kwargs):
    return [e async for e in pipeline.run(FormatRequest(session_id=session_id, raw_text=PAPER, **kwargs))]


async def test_successful_run(setup):
    make, repository, storage, session_id = setup
    pipeline, compiler = make()
    events = await _run(pipeline, session_id)

    assert [e.type for e in events][-1] == "result"
    assert any(e.type == "warning" and e.message == "Abstract is short" for e in events)
    outcome = events[-1].outcome
    assert outcome.success and (outcome.journal_id, outcome.article_type) == ("ieee", "conference")
    assert compiler.sources[0].startswith(r"\documentclass[conference]{IEEEtran}")
    assert (await storage.download_file("outputs", outcome.pdf_key)).startswith(b"%PDF")
    assert outcome.validation.journal_id == "ieee"  # every run is validated
    assert (await storage.download_file("outputs", outcome.tex_key)).decode() == outcome.latex_source

    session = await repository.get_session(session_id)
    assert session.state == "completed" and session.current_pdf_key == outcome.pdf_key
    assert session.compilation_history[-1]["page_count"] == 1


async def test_failed_compile_still_returns_source_and_diagnostics(setup):
    make, repository, storage, session_id = setup
    pipeline, _ = make(succeed=False)
    events = await _run(pipeline, session_id)

    assert [e.type for e in events][-2:] == ["error", "result"]
    outcome = events[-1].outcome
    assert not outcome.success and outcome.pdf_key is None
    assert outcome.diagnostics.errors[0].line == 3
    assert await storage.file_exists("outputs", outcome.tex_key)
    assert (await repository.get_session(session_id)).state == "error"


async def test_journal_can_be_switched_per_run(setup):
    make, _, _, session_id = setup
    pipeline, compiler = make()
    events = await _run(pipeline, session_id, journal_id="elsevier")
    assert events[-1].outcome.journal_id == "elsevier"
    assert "{elsarticle}" in compiler.sources[0].splitlines()[0]


async def test_engine_comes_from_the_journal_profile(setup):
    make, _, _, session_id = setup
    pipeline, compiler = make()
    await _run(pipeline, session_id)
    await _run(pipeline, session_id, journal_id="acm")
    assert compiler.engines == ["lualatex", "pdflatex"]


async def test_unknown_session(setup):
    make, *_ = setup
    pipeline, _ = make()
    with pytest.raises(SessionNotFoundError):
        await _run(pipeline, "missing")
