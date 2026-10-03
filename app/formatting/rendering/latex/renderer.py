"""
renderer.py — Jinja-based LaTeX renderer
===========================================
The template is chosen by the journal profile (`template.template`), never
by an LLM. Adding a journal class = add a template that extends
`_base.tex.j2` and reference it from a profile.
"""

from __future__ import annotations

import dataclasses
import re
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined, TemplateNotFound

from app.documents.models import Manuscript
from app.formatting.errors import TemplateNotFoundError
from app.formatting.rendering.base import DocumentRenderer, RenderedDocument
from app.formatting.rendering.latex.context import build_context
from app.journals.models import JournalRequirements


class LatexRenderer(DocumentRenderer):
    def __init__(self, templates_dir: Path) -> None:
        self._env = Environment(
            loader=FileSystemLoader(str(templates_dir)),
            block_start_string="<%",
            block_end_string="%>",
            variable_start_string="<<",
            variable_end_string=">>",
            comment_start_string="<#",
            comment_end_string="#>",
            trim_blocks=True,
            lstrip_blocks=True,
            keep_trailing_newline=True,
            undefined=StrictUndefined,  # a typo in a template fails loudly
            autoescape=False,  # values are escaped in context.py
        )

    def render(self, manuscript: Manuscript, requirements: JournalRequirements) -> RenderedDocument:
        name = requirements.template.template
        try:
            template = self._env.get_template(name)
        except TemplateNotFound as exc:
            raise TemplateNotFoundError(name, requirements.profile_id) from exc
        context = dataclasses.asdict(build_context(manuscript, requirements))
        source = re.sub(r"\n{3,}", "\n\n", template.render(**context)).lstrip()
        return RenderedDocument(
            source=source, source_format="latex", template=name, engine=requirements.template.engine
        )
