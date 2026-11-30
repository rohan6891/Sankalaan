"""
A run waiting for the user's answers survives a restart when paused runs are
kept in PostgreSQL (agent.checkpointer = 'postgres'). Needs TEST_DATABASE_URL.
"""

import os
import uuid
from contextlib import AsyncExitStack

import pytest

from app.agent.state import report_of
from app.config import Settings
from tests.agent.conftest import drain, initial_state

DATABASE_URL = os.getenv("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not DATABASE_URL, reason="TEST_DATABASE_URL not set")


async def _agent_with_postgres(make_agent, stack: AsyncExitStack):
    from app.agent.factory import build_checkpointer

    settings = Settings(_env_file=None, database_url=DATABASE_URL, agent={"checkpointer": "postgres"})
    return make_agent(checkpointer=await build_checkpointer(settings, stack))


async def test_paused_run_survives_restart(make_agent, manuscript):
    run_id = f"test-{uuid.uuid4()}"
    async with AsyncExitStack() as first_process:
        agent = await _agent_with_postgres(make_agent, first_process)
        events = await drain(agent.start(run_id, initial_state(manuscript, "elsevier")))
        questions = events[-1].data["questions"]
        assert events[-1].type == "questions"
    # first "process" is gone — a brand-new agent and DB connection resume the run
    async with AsyncExitStack() as second_process:
        agent = await _agent_with_postgres(make_agent, second_process)
        assert [q.id for q in await agent.pending_questions(run_id)] == [q["id"] for q in questions]
        events = await drain(agent.resume(run_id, {q["id"]: "Not applicable." for q in questions}))
        assert events[-1].type == "done"
        assert report_of(await agent.state(run_id)) is not None


async def test_questions_are_announced_once_saved(make_agent, manuscript):
    """Clients fetch the pending questions as soon as the event arrives — they must already be stored."""
    async with AsyncExitStack() as stack:
        agent = await _agent_with_postgres(make_agent, stack)
        run_id = f"test-{uuid.uuid4()}"
        async for event in agent.start(run_id, initial_state(manuscript, "elsevier")):
            if event.type == "questions":
                assert [q.id for q in await agent.pending_questions(run_id)] == [q["id"] for q in event.data["questions"]]
                break
        else:
            pytest.fail("the run asked no questions")
