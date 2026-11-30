"""Workspace services end to end (fake agent/compiler/converter, memory + local storage)."""

import asyncio

import pytest

from app.db.models import MessageRole, SessionStatus, VersionKind
from app.services.errors import (
    ArtifactNotFoundError,
    NoDocumentError,
    NotAwaitingInputError,
    RunInProgressError,
    SessionNotFoundError,
    VersionNotFoundError,
)
from app.versions import PDF, REPORT, SOURCE, TEX
from tests.samples import PAPER
from tests.stubs import FakeCompiler, FakeConverter, FakeInterpreter


async def _run(ws, session_id, **options):
    await ws.runs.start(session_id, **options)
    return await ws.runs.wait(session_id)


async def _answer(ws, session_id, answers):
    await ws.runs.answer(session_id, answers)
    return await ws.runs.wait(session_id)


async def _formatted(ws, journal="generic"):
    session = await ws.sessions.create(journal_id=journal)
    original, _ = await ws.intake.add_text(session.id, PAPER)
    await _run(ws, session.id)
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
    events = await _run(ws, session.id)
    assert events[-1].type == "questions"
    assert (await ws.sessions.get(session.id)).status == SessionStatus.AWAITING_INPUT
    questions = await ws.runs.pending_questions(session.id)
    assert any(q.id == "front_matter.highlights:highlights" for q in questions)

    events = await _answer(ws, session.id, {q.id: "Not applicable." for q in questions})
    assert events[-1].type == "done"
    assert (await ws.sessions.get(session.id)).status == SessionStatus.COMPLETED
    assert await ws.runs.pending_questions(session.id) == []


async def test_switching_journal_in_a_run(make_workspace):
    ws = make_workspace()
    session = await ws.sessions.create(journal_id="generic")
    await ws.intake.add_text(session.id, PAPER)
    await _run(ws, session.id, journal_id="ieee")
    session = await ws.sessions.get(session.id)
    assert (session.journal_id, session.article_type) == ("ieee", "journal")
    assert (await ws.versions.list(session.id))[-1].journal_id == "ieee"


async def test_a_crashing_run_marks_the_session_failed(make_workspace):
    ws = make_workspace(compiler=FakeCompiler(crash=True))
    session = await ws.sessions.create()
    await ws.intake.add_text(session.id, PAPER)
    events = await _run(ws, session.id)
    assert events[-1].type == "error" and "compiler exploded" in events[-1].message
    session = await ws.sessions.get(session.id)
    assert (session.status, session.active_run_id) == (SessionStatus.FAILED, None)


# ── runs live in the background ───────────────────────────────

async def _held_run(make_workspace):
    """A run paused at its first compile, with one event subscriber attached."""
    gate = asyncio.Event()
    ws = make_workspace(compiler=FakeCompiler(gate=gate))
    session = await ws.sessions.create()
    await ws.intake.add_text(session.id, PAPER)
    await ws.runs.start(session.id)
    subscriber = ws.runs.events(session.id)
    first = await asyncio.wait_for(anext(subscriber), 1)
    return ws, session, gate, subscriber, first


async def test_a_run_outlives_its_subscriber(make_workspace):
    ws, session, gate, subscriber, first = await _held_run(make_workspace)
    assert first.type == "status"
    await subscriber.aclose()  # the client went away (reload, closed tab)
    gate.set()
    events = await ws.runs.wait(session.id)
    assert [e.type for e in events][-2:] == ["version", "done"]
    assert (await ws.sessions.get(session.id)).status == SessionStatus.COMPLETED


async def test_a_late_subscriber_catches_up_on_the_run_in_progress(make_workspace):
    ws, session, gate, subscriber, first = await _held_run(make_workspace)
    late = ws.runs.events(session.id)
    assert (await asyncio.wait_for(anext(late), 1)) == first
    gate.set()
    await ws.runs.wait(session.id)
    for stream in (subscriber, late):
        await stream.aclose()


async def test_one_run_at_a_time(make_workspace):
    ws, session, gate, subscriber, _ = await _held_run(make_workspace)
    with pytest.raises(RunInProgressError):
        await ws.runs.start(session.id)
    gate.set()
    await ws.runs.wait(session.id)
    await subscriber.aclose()


async def test_shutdown_marks_the_run_interrupted(make_workspace):
    ws, session, _, subscriber, _ = await _held_run(make_workspace)
    await ws.aclose()
    while (event := await asyncio.wait_for(anext(subscriber), 1)).type == "status":
        pass
    assert event.type == "error" and "interrupted" in event.message
    session = await ws.sessions.get(session.id)
    assert (session.status, session.active_run_id) == (SessionStatus.FAILED, None)
    assert (await ws.sessions.messages(session.id))[-1].data["error"] is True
    await subscriber.aclose()


async def test_deleting_a_session_stops_its_run(make_workspace):
    ws, session, _, subscriber, _ = await _held_run(make_workspace)
    await ws.delete_session(session.id)
    with pytest.raises(SessionNotFoundError):
        await ws.sessions.get(session.id)
    await subscriber.aclose()


async def test_runs_left_running_by_a_restart_are_marked_interrupted(make_workspace):
    ws = make_workspace()
    session = await ws.sessions.create()
    await ws.sessions.update(session.id, status=SessionStatus.RUNNING, active_run_id="lost")
    await ws.runs.recover_interrupted()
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


async def test_edits_become_the_papers_content(make_workspace):
    """Validation sees what the user added, and the next agent run builds on it."""
    ws = make_workspace()
    session, _, formatted = await _formatted(ws)
    tex = (await ws.versions.file(session.id, formatted.id, TEX)).data.decode()
    edited = tex.replace(r"\end{document}", "\\section*{Funding}\nNot applicable.\n\n\\end{document}")
    result = await ws.versions.recompile(session.id, edited)
    manuscript = await ws.versions.manuscript(session.id, result.version.id)
    assert manuscript.sections[-1].heading == "Funding" and manuscript.title == "Edge Caching for Video"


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
        await ws.runs.start(session.id)
    with pytest.raises(NotAwaitingInputError):
        await ws.runs.answer(session.id, {})
    with pytest.raises(NoDocumentError):
        await ws.versions.recompile(session.id, r"\documentclass{article}")


# ── content edits through the workspace ───────────────────────

async def test_a_content_edit_is_a_new_version_with_its_diff(make_workspace):
    ws = make_workspace(interpreter=FakeInterpreter(edits=[("abstract", None, "shout it")]))
    session, _, formatted = await _formatted(ws)
    events = await _run(ws, session.id, instructions="shout the abstract")
    assert [e.type for e in events][-2:] == ["version", "done"]
    edited = (await ws.versions.list(session.id))[-1]
    assert edited.number == formatted.number + 1
    before = await ws.versions.manuscript(session.id, formatted.id)
    after = await ws.versions.manuscript(session.id, edited.id)
    assert after.abstract == before.abstract.upper()
    assert after.model_copy(update={"abstract": before.abstract}) == before  # nothing else changed
    [edit] = (await ws.sessions.messages(session.id))[-1].data["edits"]
    assert (edit["part"], edit["after"]) == ("the abstract", after.abstract)


async def test_a_message_with_nothing_doable_adds_no_version(make_workspace):
    ws = make_workspace(interpreter=FakeInterpreter(out_of_scope=["invent new results"]))
    session, _, formatted = await _formatted(ws)  # V1 → V2 (the first run formats; nothing to skip)
    events = await _run(ws, session.id, instructions="invent new results")
    assert events[-1].type == "done" and events[-1].data["version_id"] is None
    assert "version" not in [e.type for e in events]
    assert (await ws.versions.list(session.id))[-1].id == formatted.id
    session = await ws.sessions.get(session.id)
    assert (session.status, session.current_version_id) == (SessionStatus.COMPLETED, formatted.id)
    reply = (await ws.sessions.messages(session.id))[-1]
    assert reply.data["unchanged"] is True and reply.content.startswith("No changes made")
