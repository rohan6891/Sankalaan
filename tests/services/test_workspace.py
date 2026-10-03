"""Workspace services end to end (fake agent/compiler/converter, memory + local storage)."""

import pytest

from app.db.models import MessageRole, SessionStatus, VersionKind
from app.services.errors import (
    ArtifactNotFoundError,
    NoDocumentError,
    NotAwaitingInputError,
    SessionNotFoundError,
    VersionNotFoundError,
)
from app.versions import PDF, REPORT, SOURCE, TEX
from tests.samples import PAPER
from tests.stubs import FakeCompiler, FakeConverter


async def _drain(stream):
    return [e async for e in stream]


async def _formatted(ws, journal="generic"):
    session = await ws.sessions.create(journal_id=journal)
    original, _ = await ws.intake.add_text(session.id, PAPER)
    await _drain(ws.runs.start(session.id))
    return session, original, (await ws.versions.list(session.id))[-1]


# ── intake ────────────────────────────────────────────────────

async def test_upload_creates_immutable_original_version(make_workspace):
    ws = make_workspace()
    session = await ws.sessions.create(journal_id="generic")
    version, structure = await ws.intake.add_text(session.id, PAPER)
    assert (version.number, version.kind) == (1, VersionKind.ORIGINAL)
    assert version.artifacts[SOURCE].bucket == "papers"  # originals live apart from outputs
    assert structure.report.coverage == 1.0
    session = await ws.sessions.get(session.id)
    assert session.title == "Edge Caching for Video" and session.current_version_id == version.id
    assert (await ws.sessions.messages(session.id))[0].role == MessageRole.EVENT


# ── runs ──────────────────────────────────────────────────────

async def test_run_creates_a_validated_formatted_version(make_workspace):
    ws = make_workspace()
    session, original, formatted = await _formatted(ws)
    assert (formatted.number, formatted.kind, formatted.parent_id) == (2, VersionKind.FORMATTED, original.id)
    assert {TEX, PDF, REPORT} <= set(formatted.artifacts) and formatted.validation_passed
    assert (await ws.versions.report(session.id, formatted.id)).version_id == formatted.id
    session = await ws.sessions.get(session.id)
    assert (session.status, session.current_version_id, session.active_run_id) == (SessionStatus.COMPLETED, formatted.id, None)
    roles = [m.role for m in await ws.sessions.messages(session.id)]
    assert roles == [MessageRole.EVENT, MessageRole.USER, MessageRole.ASSISTANT]


async def test_questions_pause_the_session_until_answered(make_workspace):
    ws = make_workspace()
    session = await ws.sessions.create(journal_id="elsevier")
    await ws.intake.add_text(session.id, PAPER)
    events = await _drain(ws.runs.start(session.id))
    assert events[-1].type == "questions"
    assert (await ws.sessions.get(session.id)).status == SessionStatus.AWAITING_INPUT
    questions = await ws.runs.pending_questions(session.id)
    assert any(q.id == "front_matter.highlights:highlights" for q in questions)

    events = await _drain(ws.runs.answer(session.id, {q.id: "Not applicable." for q in questions}))
    assert events[-1].type == "done"
    assert (await ws.sessions.get(session.id)).status == SessionStatus.COMPLETED
    assert await ws.runs.pending_questions(session.id) == []


async def test_switching_journal_in_a_run(make_workspace):
    ws = make_workspace()
    session = await ws.sessions.create(journal_id="generic")
    await ws.intake.add_text(session.id, PAPER)
    await _drain(ws.runs.start(session.id, journal_id="ieee"))
    session = await ws.sessions.get(session.id)
    assert (session.journal_id, session.article_type) == ("ieee", "journal")
    assert (await ws.versions.list(session.id))[-1].journal_id == "ieee"


async def test_a_crashing_run_marks_the_session_failed(make_workspace):
    ws = make_workspace(compiler=FakeCompiler(crash=True))
    session = await ws.sessions.create()
    await ws.intake.add_text(session.id, PAPER)
    events = await _drain(ws.runs.start(session.id))
    assert events[-1].type == "error" and "compiler exploded" in events[-1].message
    session = await ws.sessions.get(session.id)
    assert (session.status, session.active_run_id) == (SessionStatus.FAILED, None)


# ── versions ──────────────────────────────────────────────────

async def test_version_files_have_friendly_names(make_workspace):
    ws = make_workspace()
    session, original, formatted = await _formatted(ws)
    pdf = await ws.versions.file(session.id, formatted.id, PDF)
    assert pdf.data.startswith(b"%PDF") and pdf.media_type == "application/pdf"
    assert pdf.filename == "edge-caching-for-video-v2.pdf"
    source = await ws.versions.file(session.id, original.id, SOURCE)
    assert source.filename == "pasted-text.txt" and source.data.decode() == PAPER
    with pytest.raises(ArtifactNotFoundError):
        await ws.versions.file(session.id, original.id, PDF)  # the original has no PDF


async def test_docx_export_converts_the_version_latex(make_workspace):
    converter = FakeConverter()
    ws = make_workspace(converter=converter)
    session, _, formatted = await _formatted(ws)
    docx = await ws.versions.docx(session.id, formatted.id)
    assert docx.filename == "edge-caching-for-video-v2.docx" and docx.data == b"PK fake docx"
    assert converter.sources[0].startswith(r"\documentclass")


async def test_recompiling_edits_creates_an_edited_version(make_workspace):
    ws = make_workspace()
    session, _, formatted = await _formatted(ws)
    edited = (await ws.versions.file(session.id, formatted.id, TEX)).data.decode().replace("It works.", "It works well.")
    result = await ws.versions.recompile(session.id, edited)
    assert (result.version.number, result.version.kind, result.version.parent_id) == (3, VersionKind.EDITED, formatted.id)
    assert result.compile.success and result.report.version_id == result.version.id
    assert "It works well." in (await ws.versions.file(session.id, result.version.id, TEX)).data.decode()
    assert (await ws.sessions.get(session.id)).current_version_id == result.version.id


async def test_versions_are_scoped_to_their_session(make_workspace):
    ws = make_workspace()
    session, _, formatted = await _formatted(ws)
    other = await ws.sessions.create()
    with pytest.raises(VersionNotFoundError):
        await ws.versions.get(other.id, formatted.id)


async def test_deleting_a_session_removes_its_files(make_workspace, tmp_path):
    from app.storage.local_storage import LocalArtifactStorage

    storage = LocalArtifactStorage(tmp_path / "storage")
    ws = make_workspace(storage=storage)
    session, _, _ = await _formatted(ws)
    assert await storage.list_files("outputs", f"sessions/{session.id}/")
    await ws.sessions.delete(session.id)
    for bucket in ("papers", "outputs"):
        assert await storage.list_files(bucket, f"sessions/{session.id}/") == []


# ── guard rails ───────────────────────────────────────────────

async def test_guard_rails(make_workspace):
    ws = make_workspace()
    with pytest.raises(SessionNotFoundError):
        await ws.sessions.get("missing")
    session = await ws.sessions.create()
    with pytest.raises(NoDocumentError):
        await _drain(ws.runs.start(session.id))
    with pytest.raises(NotAwaitingInputError):
        await _drain(ws.runs.answer(session.id, {}))
    with pytest.raises(NoDocumentError):
        await ws.versions.recompile(session.id, r"\documentclass{article}")
