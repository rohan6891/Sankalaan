"""
questions.py — How the agent asks the user (human-in-the-loop)
=================================================================
A question is asked at most once per run (its id is remembered). Every
question can be skipped: the agent then keeps things as they are and
reports the open issue instead of guessing.
"""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


class QuestionOption(BaseModel):
    id: str
    label: str


class Question(BaseModel):
    id: str = Field(description="Stable id, e.g. 'front_matter.keywords' or 'setting:columns'")
    kind: Literal["text", "choice"]
    prompt: str
    reason: str = Field(default="", description="Why the agent asks (the failed rule / conflict)")
    options: list[QuestionOption] = Field(default_factory=list)
    placeholder: str = ""
    recommended: Optional[str] = Field(default=None, description="Option id the agent recommends")
    allow_skip: bool = True
    context: dict[str, str] = Field(
        default_factory=dict, description="What the answer refers to (e.g. which affiliation); not shown"
    )


# Answers from the user: question id → text or chosen option id (None / "" = skipped)
Answers = dict[str, Optional[str]]


def answered(answers: Answers, question: Question) -> Optional[str]:
    value = answers.get(question.id)
    return value.strip() if isinstance(value, str) and value.strip() else None
