"""
Formatting Agent — LangGraph workflow that reasons about journal rules,
asks the user when information is missing or conflicting, and iterates
render → compile → validate until the paper complies.

    FormattingAgent      start(run_id, state) / resume(run_id, answers) → AgentEvent stream
    AgentDependencies    the tools and LLM helpers it uses
"""

from app.agent.events import AgentEvent
from app.agent.graph import AgentDependencies, FormattingAgent
from app.agent.questions import Answers, Question
from app.agent.state import FormattingState

__all__ = ["AgentDependencies", "AgentEvent", "Answers", "FormattingAgent", "FormattingState", "Question"]
