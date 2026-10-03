"""FormattingService: sessions, uploads, runs with questions, versions, edits — end to end with fakes."""

import pytest

from app.db.memory import InMemoryRepository
from app.db.models import MessageRole, SessionStatus, VersionKind
from app.documents.extraction.registry import ExtractorRegistry, default_extractors
from app.documents.processor import DocumentProcessor
from app.documents.structuring.assembler import ManuscriptAssembler
from app.documents.structuring.heuristic import HeuristicSectionDetector
from app.services.errors import NoDocumentError, NotAwaitingInputError, SessionNotFoundError
from app.services.formatting_service import FormattingService
from app.storage.local_storage import LocalArtifactStorage
from app.versions import PDF, REPORT, SOURCE, TEX, VersionStore
from tests.conftest import TEXT_ONLY_VALIDATION
from tests.samples import PAPER
from tests.stubs import FakeCompiler

@pytest.fixture
def service(tmp_path, make_agent, catalog):
    from app.validation import FormattingValidator, default_checks

    def _make(compiler=None):
        repository = InMemoryRepository()
        storage = LocalArtifactStorage(tmp_path, public_url_prefix="/api/artifact-content")
        compiler = compiler or FakeCompiler()
        return FormattingService(
            repository=repository,
            versions=VersionStore(repository, storage, "papers", "outputs"),
            journals=catalog,
            documents=DocumentProcessor(ExtractorRegistry(default_extractors(), [".txt", ".md"]),
                                        HeuristicSectionDetector(), ManuscriptAssembler(), 10**6),
            agent=make_agent(compiler=compiler),
            compiler=compiler,
            validator=FormattingValidator(default_checks(), TEXT_ONLY_VALIDATION),
            max_sessions_listed=50,
            default_title="Untitled paper",
        )

    return _make


async def _drain(stream):
    return [e async for e in stream]


async def test_upload_creates_immutable_original_version(service):
    ws = service()
    session = await ws.create_session(journal_id="generic")
    version, structure = await ws.add_text(session.id, PAPER)
    assert (version.number, version.kind) == (1, VersionKind.ORIGINAL)
    assert version.artifacts[SOURCE].bucket == "papers"  # originals live apart from outputs
    assert structure.report.coverage == 1.0
    session = await ws.get_session(session.id)
    assert session.title == "Edge Caching for Video" and session.current_version_id == version.id
    assert (await ws.messages(session.id))[0].role == MessageRole.EVENT


async def test_run_creates_a_validated_formatted_version(service):
    ws = service()
    session = await ws.create_session(journal_id="generic")
    original, _ = await ws.add_text(session.id, PAPER)
    events = await _drain(ws.run(session.id))
    assert [e.type for e in events][-2:] == ["version", "done"]

    [_, formatted] = await ws.versions(session.id)
    assert (formatted.number, formatted.kind, formatted.parent_id) == (2, VersionKind.FORMATTED, original.id)
    assert {TEX, PDF, REPORT} <= set(formatted.artifacts) and formatted.validation_passed
    report = await ws._versions.read_report(formatted)
    assert report.version_id == formatted.id  # the PASS belongs to exactly this version
    session = await ws.get_session(session.id)
    assert (session.status, session.current_version_id, session.active_run_id) == (SessionStatus.COMPLETED, formatted.id, None)
    roles = [m.role for m in await ws.messages(session.id)]
    assert roles == [MessageRole.EVENT, MessageRole.USER, MessageRole.ASSISTANT]


async def test_questions_pause_the_session_until_answered(service):
    ws = service()
    session = await ws.create_session(journal_id="elsevier")
    await ws.add_text(session.id, PAPER)
    events = await _drain(ws.run(session.id))
    assert events[-1].type == "questions"
    session = await ws.get_session(session.id)
    assert session.status == SessionStatus.AWAITING_INPUT and session.active_run_id
    questions = await ws.pending_questions(session.id)
    assert any(q.id == "front_matter.highlights:highlights" for q in questions)

    events = await _drain(ws.answer(session.id, {q.id: "Not applicable." for q in questions}))
    assert events[-1].type == "done"
    assert (await ws.get_session(session.id)).status == SessionStatus.COMPLETED
    assert await ws.pending_questions(session.id) == []


async def test_switching_journal_in_a_run(service):
    ws = service()
    session = await ws.create_session(journal_id="generic")
    await ws.add_text(session.id, PAPER)
    await _drain(ws.run(session.id, journal_id="ieee"))
    session = await ws.get_session(session.id)
    assert (session.journal_id, session.article_type) == ("ieee", "journal")
    assert (await ws.versions(session.id))[-1].journal_id == "ieee"


async def test_recompiling_edits_creates_an_edited_version(service):
    ws = service()
    session = await ws.create_session(journal_id="generic")
    await ws.add_text(session.id, PAPER)
    await _drain(ws.run(session.id))
    formatted = (await ws.versions(session.id))[-1]
    edited_tex = (await ws._versions.read_text(formatted, TEX)).replace("It works.", "It works well.")
    version, result, report = await ws.recompile(session.id, edited_tex)
    assert (version.number, version.kind, version.parent_id) == (3, VersionKind.EDITED, formatted.id)
    assert result.success and report.version_id == version.id
    assert "It works well." in await ws._versions.read_text(version, TEX)


async def test_guard_rails(service):
    ws = service()
    with pytest.raises(SessionNotFoundError):
        await ws.get_session("missing")
    session = await ws.create_session()
    with pytest.raises(NoDocumentError):
        await _drain(ws.run(session.id))
    with pytest.raises(NotAwaitingInputError):
        await _drain(ws.answer(session.id, {}))


async def test_a_crashing_run_marks_the_session_failed(service):
    ws = service(compiler=FakeCompiler(crash=True))
    session = await ws.create_session()
    await ws.add_text(session.id, PAPER)
    events = await _drain(ws.run(session.id))
    assert events[-1].type == "error" and "compiler exploded" in events[-1].message
    session = await ws.get_session(session.id)
    assert (session.status, session.active_run_id) == (SessionStatus.FAILED, None)
