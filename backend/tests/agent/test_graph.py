"""The Formatting Agent workflow: conflicts, questions, answers, fix loop, finish."""

from app.agent.state import manuscript_of, report_of
from tests.agent.conftest import drain, initial_state
from tests.stubs import FakeAssistant, FakeCompiler, FakeInterpreter


def _types(events):
    return [e.type for e in events]


async def test_compliant_paper_finishes_without_questions(make_agent, manuscript):
    agent = make_agent()
    events = await drain(agent.start("r1", initial_state(manuscript)))
    assert _types(events)[-1] == "done" and "questions" not in _types(events)
    state = await agent.state("r1")
    assert report_of(state).passed
    assert state["latex_source"].startswith(r"\documentclass") and state["pdf"].startswith(b"%PDF")
    assert "All journal checks passed" in events[-1].message


async def test_instruction_conflict_is_asked_and_journal_rule_kept(make_agent, manuscript):
    interpreter = FakeInterpreter(columns="2", out_of_scope=["rewrite the introduction"])
    agent = make_agent(interpreter=interpreter)
    events = await drain(agent.start("r1", initial_state(manuscript, instructions="two columns; rewrite intro")))
    [question] = events[-1].data["questions"]
    assert question["id"] == "setting:columns" and question["recommended"] == "journal"
    assert [q.id for q in await agent.pending_questions("r1")] == ["setting:columns"]

    events = await drain(agent.resume("r1", {"setting:columns": "journal"}))
    state = await agent.state("r1")
    assert "twocolumn" not in state["latex_source"].splitlines()[0]
    assert any("left it alone: rewrite the introduction" in n for n in state["notes"])


async def test_instruction_override_when_user_insists(make_agent, manuscript):
    agent = make_agent(interpreter=FakeInterpreter(columns="2"))
    await drain(agent.start("r1", initial_state(manuscript, instructions="two columns")))
    await drain(agent.resume("r1", {"setting:columns": "request"}))
    state = await agent.state("r1")
    assert state["overrides"] == {"layout": {"columns": 2}}
    assert "twocolumn" in state["latex_source"].splitlines()[0]


async def test_matching_instruction_needs_no_question(make_agent, manuscript):
    agent = make_agent(interpreter=FakeInterpreter(columns="1"))
    events = await drain(agent.start("r1", initial_state(manuscript, instructions="single column")))
    assert "questions" not in _types(events)
    assert "already 1" in " ".join((await agent.state("r1"))["notes"])


async def test_no_instructions_means_no_llm_call(make_agent, manuscript):
    interpreter = FakeInterpreter(columns="2")
    await drain(make_agent(interpreter=interpreter).start("r1", initial_state(manuscript)))
    assert interpreter.calls == 0


async def test_missing_information_is_asked_then_applied(make_agent, manuscript):
    agent = make_agent()
    events = await drain(agent.start("r1", initial_state(manuscript, "elsevier")))
    ids = {q["id"] for q in events[-1].data["questions"]}
    assert {"front_matter.highlights:highlights", "statements.mandatory:funding",
            "statements.mandatory:data_availability"} <= ids

    answers = {qid: "Not applicable." for qid in ids}
    answers["front_matter.highlights:highlights"] = "Caching cuts latency\nWorks for video\nCheap"
    answers["statements.mandatory:funding"] = None  # skipped
    events = await drain(agent.resume("r1", answers))
    state = await agent.state("r1")
    headings = [s.heading for s in manuscript_of(state).sections]
    assert headings[0] == "Highlights" and "Data Availability" in headings and "Funding" not in headings
    open_items = [f.message for f in report_of(state).failures if f.severity == "error"]
    assert open_items == ["Missing statement: Funding."]  # the skipped one stays open, not guessed
    assert _types(events)[-1] == "done" and "Still open" in events[-1].message


async def test_questions_are_never_repeated_and_rounds_are_bounded(make_agent, manuscript):
    agent = make_agent(max_fix_rounds=1)
    events = await drain(agent.start("r1", initial_state(manuscript, "elsevier")))
    skip_all = {q["id"]: None for q in events[-1].data["questions"]}
    events = await drain(agent.resume("r1", skip_all))
    assert _types(events)[-1] == "done"  # finished instead of asking the same things again


async def test_abstract_is_condensed_only_with_consent(make_agent, manuscript):
    long = manuscript.model_copy(update={"abstract": "word " * 300})
    for choice, expected_words, expected_calls in (("keep", 300, []), ("condense", 250, [250])):
        assistant = FakeAssistant()
        agent = make_agent(assistant=assistant)
        events = await drain(agent.start("r", initial_state(long, "ieee")))
        question = next(q for q in events[-1].data["questions"] if q["id"] == "front_matter.abstract:too_long")
        answers = {q["id"]: None for q in events[-1].data["questions"]} | {question["id"]: choice}
        await drain(agent.resume("r", answers))
        assert len(manuscript_of(await agent.state("r")).abstract.split()) == expected_words
        assert assistant.calls == expected_calls


async def test_affiliation_country_question_for_acm(make_agent, manuscript):
    agent = make_agent()
    no_country = manuscript.model_copy(update={"affiliations": ["Example University"]})
    events = await drain(agent.start("r1", initial_state(no_country, "acm")))
    question = next(q for q in events[-1].data["questions"] if q["id"].startswith("front_matter.authors:country"))
    answers = {q["id"]: None for q in events[-1].data["questions"]} | {question["id"]: "India"}
    await drain(agent.resume("r1", answers))
    state = await agent.state("r1")
    assert manuscript_of(state).affiliations == ["Example University, India"]
    assert r"\country{India}" in state["latex_source"]


async def test_compile_failure_is_reported_not_crashing(make_agent, manuscript):
    agent = make_agent(compiler=FakeCompiler(fail=True))
    events = await drain(agent.start("r1", initial_state(manuscript)))
    assert any(e.type == "warning" and "Compilation failed" in e.message for e in events)
    assert _types(events)[-1] == "done" and not report_of(await agent.state("r1")).passed
