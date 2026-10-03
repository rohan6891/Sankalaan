"""
factory.py — Build the Configured LaTeX Compilation Engine
=============================================================
Compiler backend is selected by `settings.compiler.backend`. To add one:
implement BaseLatexCompiler and register a builder below.
"""

from __future__ import annotations

from typing import Callable

from app.compiler.engine import (
    BaseLatexCompiler,
    CompilationEngine,
    LocalLatexCompiler,
    RemoteLatexCompiler,
)
from app.config import Settings
from app.storage.base import BaseArtifactStorage


def _build_local(settings: Settings) -> BaseLatexCompiler:
    return LocalLatexCompiler(
        lualatex_path=settings.compiler.lualatex_path,
        passes=settings.compiler.passes,
    )


def _build_remote(settings: Settings) -> BaseLatexCompiler:
    return RemoteLatexCompiler(endpoint_url=settings.compiler.remote_url)


_BUILDERS: dict[str, Callable[[Settings], BaseLatexCompiler]] = {
    "local": _build_local,
    "remote": _build_remote,
}


def build_compilation_engine(
    settings: Settings,
    storage: BaseArtifactStorage,
) -> CompilationEngine:
    """Instantiate the compilation engine with the configured backend."""
    return CompilationEngine(
        storage=storage,
        compiler=_BUILDERS[settings.compiler.backend](settings),
        output_bucket=settings.storage.buckets.outputs,
        timeout=settings.compiler.timeout_seconds,
    )
