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
    assert any("can't do this here: rewrite the introduction" in n for n in state["notes"])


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


# ── content edits: only the named part changes ────────────────

def _with_intro(manuscript, intro):
    sections = list(manuscript.sections)
    sections[0] = sections[0].model_copy(update={"content": intro})
    return manuscript.model_copy(update={"sections": sections})


async def test_content_edit_changes_only_the_named_paragraph(make_agent, manuscript):
    paper = _with_intro(manuscript, "One [1].\n\nTwo is here.\n\nThree [2].")
    assistant, interpreter = FakeAssistant(), FakeInterpreter(edits=[("section:0", 2, "make it formal")])
    agent = make_agent(interpreter=interpreter, assistant=assistant)
    events = await drain(agent.start("r1", initial_state(paper, instructions="formalise para 2 of the intro")))
    assert events[-1].type == "done"
    state = await agent.state("r1")
    result = manuscript_of(state)
    assert result.sections[0].content == "One [1].\n\nTWO IS HERE.\n\nThree [2]."
    assert result.model_copy(update={"sections": paper.sections}) == paper  # everything else untouched
    assert result.sections[1:] == paper.sections[1:]
    # the assistant saw that paragraph only; the interpreter saw the outline, never the text
    assert assistant.rewrites == [("paragraph 2 of the “Introduction” section", "Two is here.", "make it formal")]
    assert all(not hasattr(p, "content") for p in interpreter.outlines[0])
    [edit] = state["edits"]
    assert (edit["before"], edit["after"], edit["warnings"]) == ("Two is here.", "TWO IS HERE.", [])
    assert "TWO IS HERE." in state["latex_source"]


async def test_edit_of_a_missing_part_is_reported_not_guessed(make_agent, manuscript):
    agent = make_agent(interpreter=FakeInterpreter(edits=[("section:42", None, "shorten")]))
    await drain(agent.start("r1", initial_state(manuscript, instructions="shorten section 42")))
    state = await agent.state("r1")
    assert manuscript_of(state) == manuscript and state["edits"] == []
    assert any("Couldn't rewrite" in n and "no section section:42" in n for n in state["notes"])


async def test_dropped_citations_are_flagged(make_agent, manuscript):
    class Dropper(FakeAssistant):
        async def rewrite(self, text, instruction, part, content_format):
            return text.replace(" [1]", "")

    agent = make_agent(interpreter=FakeInterpreter(edits=[("section:1", None, "simplify")]), assistant=Dropper())
    await drain(agent.start("r1", initial_state(manuscript, instructions="simplify the methodology")))
    state = await agent.state("r1")
    assert "no longer cites [1]" in state["edits"][0]["warnings"][0]
    assert any("no longer cites [1]" in n for n in state["notes"])


async def test_a_message_with_nothing_doable_creates_no_new_version(make_agent, manuscript):
    agent = make_agent(interpreter=FakeInterpreter(out_of_scope=["write a new results section"]))
    state = {**initial_state(manuscript, instructions="write a new results section"), "base_formatted": True}
    events = await drain(agent.start("r1", state))
    result = await agent.state("r1")
    assert events[-1].type == "done" and result["unchanged"] is True
    assert "latex_source" not in result  # nothing rebuilt
    assert result["summary"].startswith("No changes made") and "write a new results section" in result["summary"]


async def test_first_formatting_still_happens_whatever_the_message_says(make_agent, manuscript):
    agent = make_agent(interpreter=FakeInterpreter(out_of_scope=["write a new results section"]))
    await drain(agent.start("r1", initial_state(manuscript, instructions="write a new results section")))
    result = await agent.state("r1")
    assert result["unchanged"] is False and result["latex_source"]


async def test_new_content_through_the_whole_run(make_agent, manuscript):
    from app.agent.instructions import ContentOperation as Op

    ops = [Op(op="add_section", part="section:3", heading="Limitations", instruction="what the study cannot show"),
           Op(op="add_reference", instruction="Z. New, A fresh paper, 2025")]
    agent = make_agent(interpreter=FakeInterpreter(ops=ops))
    events = await drain(agent.start("r1", initial_state(manuscript, instructions="add a limitations section and a ref")))
    state = await agent.state("r1")
    result = manuscript_of(state)
    assert events[-1].type == "done"
    assert [s.heading for s in result.sections][-1] == "Limitations"
    assert result.references[-1] == "Formatted: Z. New, A fresh paper, 2025"
    assert result.model_copy(update={"sections": manuscript.sections, "references": manuscript.references}) == manuscript
    assert [e["title"] for e in state["edits"]] == [
        "Added reference [2]", "Added a new section “Limitations” after the “Conclusion” section"]
    assert "Limitations" in state["latex_source"] and "Formatted: Z. New" in state["latex_source"]
