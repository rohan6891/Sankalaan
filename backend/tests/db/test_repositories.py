"""
One contract, every implementation: the memory and PostgreSQL (SQLAlchemy)
repositories must behave identically. PostgreSQL runs when TEST_DATABASE_URL
is set and the database is migrated (`make test-integration` does both):

    TEST_DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:5432/sankalan pytest tests/db
"""

import os

import pytest

from app.db.memory import InMemoryRepository
from app.db.models import ArtifactRef, ChatMessage, DocumentVersion, MessageRole, Session, SessionStatus, VersionKind

DATABASE_URL = os.getenv("TEST_DATABASE_URL")


@pytest.fixture(params=["memory", "postgres"])
async def repo(request):
    if request.param == "memory":
        repository = InMemoryRepository()
    else:
        if not DATABASE_URL:
            pytest.skip("TEST_DATABASE_URL not set")
        from app.db.sql.repository import SqlRepository

        repository = SqlRepository(DATABASE_URL)
    await repository.initialize()
    created: list[str] = []
    repository.created = created  # sessions to clean up
    yield repository
    for session_id in created:
        await repository.delete_session(session_id)
    await repository.close()


async def _session(repo, **fields) -> Session:
    session = await repo.add_session(Session(title="T", journal_id="ieee", article_type="journal", **fields))
    repo.created.append(session.id)
    return session


async def test_session_lifecycle(repo):
    session = await _session(repo)
    assert (await repo.get_session(session.id)).title == "T"
    updated = await repo.update_session(session.id, status=SessionStatus.AWAITING_INPUT, active_run_id="run-1")
    assert (updated.status, updated.active_run_id) == (SessionStatus.AWAITING_INPUT, "run-1")
    assert updated.updated_at >= session.updated_at
    cleared = await repo.update_session(session.id, active_run_id=None)
    assert cleared.active_run_id is None
    await repo.delete_session(session.id)
    assert await repo.get_session(session.id) is None
    assert await repo.get_session("missing") is None


async def test_sessions_listed_most_recent_first(repo):
    first, second = await _session(repo), await _session(repo)
    await repo.update_session(first.id, title="touched")
    ids = [s.id for s in await repo.list_sessions(500)]
    assert ids.index(first.id) < ids.index(second.id)


async def test_sessions_by_status(repo):
    running, idle = await _session(repo), await _session(repo)
    await repo.update_session(running.id, status=SessionStatus.RUNNING)
    ids = {s.id for s in await repo.list_sessions_with_status(SessionStatus.RUNNING)}
    assert running.id in ids and idle.id not in ids


async def test_messages_keep_order_and_data(repo):
    session = await _session(repo)
    for i, role in enumerate([MessageRole.USER, MessageRole.ASSISTANT, MessageRole.EVENT]):
        await repo.add_message(ChatMessage(session_id=session.id, role=role, content=f"m{i}",
                                           data={"questions": [{"id": f"q{i}"}]}))
    messages = await repo.list_messages(session.id)
    assert [m.content for m in messages] == ["m0", "m1", "m2"]
    assert messages[1].data == {"questions": [{"id": "q1"}]}


async def test_versions_and_cascade_delete(repo):
    session = await _session(repo)
    ref = ArtifactRef(bucket="outputs", key=f"sessions/{session.id}/v1/paper.tex", content_type="text/x-tex")
    v1 = await repo.add_version(DocumentVersion(session_id=session.id, number=1, kind=VersionKind.ORIGINAL,
                                                journal_id="ieee", article_type="journal"))
    v2 = await repo.add_version(DocumentVersion(session_id=session.id, number=2, kind=VersionKind.FORMATTED,
                                                parent_id=v1.id, journal_id="ieee", article_type="journal",
                                                artifacts={"tex": ref}, compiled=True, validation_passed=False,
                                                error_count=2, warning_count=1))
    assert [v.number for v in await repo.list_versions(session.id)] == [1, 2]
    loaded = await repo.get_version(v2.id)
    assert loaded.artifacts["tex"] == ref and loaded.parent_id == v1.id and loaded.error_count == 2
    await repo.delete_session(session.id)
    assert await repo.list_versions(session.id) == [] and await repo.list_messages(session.id) == []
