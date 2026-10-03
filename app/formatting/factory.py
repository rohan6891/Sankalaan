"""
factory.py — Build the formatting tools from configuration
=============================================================
To add a backend (e.g. a cloud LaTeX API): implement the interface and
register it in the matching dictionary below.
"""

from __future__ import annotations

from typing import Callable

from app.config import Settings
from app.formatting.compilation.base import LatexCompiler
from app.formatting.compilation.local import LocalLatexCompiler
from app.formatting.compilation.remote import RemoteLatexCompiler
from app.formatting.conversion.base import DocumentConverter
from app.formatting.conversion.pandoc import LocalPandocConverter, RemotePandocConverter
from app.formatting.rendering.base import DocumentRenderer
from app.formatting.rendering.latex.renderer import LatexRenderer

_COMPILERS: dict[str, Callable[[Settings], LatexCompiler]] = {
    "local": lambda s: LocalLatexCompiler(
        s.compiler.engine_paths, s.compiler.passes, s.compiler.timeout_seconds, s.compiler.pandoc_path
    ),
    "remote": lambda s: RemoteLatexCompiler(s.compiler.service_url, s.compiler.passes, s.compiler.timeout_seconds),
}

_CONVERTERS: dict[str, Callable[[Settings], DocumentConverter]] = {
    "local": lambda s: LocalPandocConverter(s.compiler.pandoc_path, s.compiler.timeout_seconds),
    "remote": lambda s: RemotePandocConverter(s.compiler.service_url, s.compiler.timeout_seconds),
}


def build_renderer(settings: Settings) -> DocumentRenderer:
    return LatexRenderer(settings.rendering.resolved_templates_dir)


def build_compiler(settings: Settings) -> LatexCompiler:
    return _COMPILERS[settings.compiler.backend](settings)


def build_converter(settings: Settings) -> DocumentConverter:
    return _CONVERTERS[settings.compiler.backend](settings)
