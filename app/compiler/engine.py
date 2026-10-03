"""
engine.py — Deterministic LaTeX Compilation Engine
=====================================================
This is the execution layer — it takes a FormattingPlan from
the LLM agent and deterministically generates a .tex file.
It then delegates the compilation to a compiler backend (local or remote),
and finally uploads the artifacts to storage.

Key principle: The LLM agent REASONS about formatting.
This engine EXECUTES the plan. No LLM calls happen here.
"""

from __future__ import annotations

import abc
import asyncio
import base64
import logging
import os
import re
import tempfile
from pathlib import Path
from typing import Optional

import httpx
from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.schemas.formatting import CompilationResult, FormattingPlan
from app.storage.base import BaseArtifactStorage

logger = logging.getLogger(__name__)

# Path to Jinja2 LaTeX templates
_TEMPLATE_DIR = Path(__file__).parent / "templates"


def _latex_escape_text(value: str) -> str:
    """Escape plain text before inserting it into a LaTeX argument."""
    replacements = (
        ("\\", r"\textbackslash{}"),
        ("&", r"\&"),
        ("%", r"\%"),
        ("$", r"\$"),
        ("#", r"\#"),
        ("_", r"\_"),
        ("{", r"\{"),
        ("}", r"\}"),
        ("~", r"\textasciitilde{}"),
        ("^", r"\textasciicircum{}"),
    )
    for source, replacement in replacements:
        value = value.replace(source, replacement)
    return value


def _extract_latex_error(log: str) -> str:
    """Extract the most relevant LaTeX error from the compilation log."""
    error_lines = []
    lines = log.split("\n")
    capture = False

    for line in lines:
        if line.startswith("!"):
            capture = True
            error_lines.append(line)
        elif capture:
            error_lines.append(line)
            if line.strip() == "" or len(error_lines) > 5:
                capture = False

    if error_lines:
        return "\n".join(error_lines[:10])

    for line in lines:
        if re.search(r"(error|fatal)", line, re.IGNORECASE):
            return line.strip()

    return "Unknown compilation error. Check the full log."


class BaseLatexCompiler(abc.ABC):
    """Abstract interface for a LaTeX compiler."""
    @abc.abstractmethod
    async def compile(self, latex_source: str, timeout_seconds: int = 60) -> tuple[bool, str, str | None, bytes | None]:
        """
        Compile LaTeX source.
        Returns: (success, log_output, error_summary, pdf_data)
        """
        pass


class LocalLatexCompiler(BaseLatexCompiler):
    """Compiles LaTeX locally using a subprocess (LuaLaTeX)."""
    def __init__(self, lualatex_path: str, passes: int = 2):
        self._lualatex = lualatex_path
        self._passes = passes

    async def compile(self, latex_source: str, timeout_seconds: int = 60) -> tuple[bool, str, str | None, bytes | None]:
        with tempfile.TemporaryDirectory() as tmpdir:
            tex_path = Path(tmpdir) / "output.tex"
            pdf_path = Path(tmpdir) / "output.pdf"

            tex_path.write_text(latex_source, encoding="utf-8")
            log_output = ""

            for pass_num in range(self._passes):
                try:
                    process = await asyncio.create_subprocess_exec(
                        self._lualatex,
                        "-interaction=nonstopmode",
                        "-output-directory",
                        tmpdir,
                        str(tex_path),
                        stdout=asyncio.subprocess.PIPE,
                        stderr=asyncio.subprocess.PIPE,
                        cwd=tmpdir,
                    )

                    stdout, stderr = await asyncio.wait_for(
                        process.communicate(),
                        timeout=timeout_seconds,
                    )

                    log_output += f"\n=== Pass {pass_num + 1} ===\n" + stdout.decode("utf-8", errors="replace")
                    if stderr:
                        log_output += "\n--- STDERR ---\n" + stderr.decode("utf-8", errors="replace")

                    if process.returncode != 0 and pass_num == 0:
                        error_summary = _extract_latex_error(log_output)
                        return False, log_output, error_summary, None

                except asyncio.TimeoutError:
                    return False, log_output + "\n\nTIMEOUT: Compilation exceeded time limit.", "Compilation timed out.", None
                except FileNotFoundError:
                    return False, "lualatex not found. Is TeXLive with LuaLaTeX installed?", f"lualatex binary not found at '{self._lualatex}'. Install TeXLive or set COMPILER__LUALATEX_PATH (config.py: compiler.lualatex_path)", None

            if not pdf_path.exists():
                return False, log_output, "PDF file was not generated despite compilation completing.", None

            pdf_data = pdf_path.read_bytes()
            return True, log_output, None, pdf_data


class RemoteLatexCompiler(BaseLatexCompiler):
    """Compiles LaTeX using a remote HTTP microservice."""
    def __init__(self, endpoint_url: str):
        self._endpoint_url = endpoint_url

    async def compile(self, latex_source: str, timeout_seconds: int = 60) -> tuple[bool, str, str | None, bytes | None]:
        payload = {
            "latex_source": latex_source,
            "timeout_seconds": timeout_seconds,
        }
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(self._endpoint_url, json=payload, timeout=timeout_seconds + 5)
                response.raise_for_status()
                data = response.json()
                
                success = data.get("success", False)
                log_output = data.get("log_output", "")
                error_summary = data.get("error_summary")
                pdf_base64 = data.get("pdf_base64")
                
                pdf_data = base64.b64decode(pdf_base64) if pdf_base64 else None
                return success, log_output, error_summary, pdf_data
                
        except httpx.TimeoutException:
            return False, "TIMEOUT: Request to compiler service timed out.", "Compilation service timed out.", None
        except Exception as e:
            return False, f"Failed to connect to compiler service: {str(e)}", f"Remote compiler error: {str(e)}", None


class CompilationEngine:
    """
    Deterministic LaTeX compiler manager.
    Generates .tex from FormattingPlan, delegates to a BaseLatexCompiler,
    and uploads artifacts to storage.
    """

    def __init__(
        self,
        storage: BaseArtifactStorage,
        compiler: BaseLatexCompiler,
        output_bucket: str,
        timeout: int = 60,
    ) -> None:
        self._storage = storage
        self._compiler = compiler
        self._output_bucket = output_bucket
        self._timeout = timeout

        self._jinja_env = Environment(
            loader=FileSystemLoader(str(_TEMPLATE_DIR)),
            autoescape=select_autoescape([]),
            block_start_string="<%",
            block_end_string="%>",
            variable_start_string="<<",
            variable_end_string=">>",
            comment_start_string="<#",
            comment_end_string="#>",
        )
        self._jinja_env.filters["latex_escape"] = _latex_escape_text

    @property
    def output_bucket(self) -> str:
        return self._output_bucket

    def generate_latex(self, plan: FormattingPlan, raw_text: str) -> str:
        template_map = {
            "IEEEtran": "ieee.tex.j2",
            "acmart": "acm.tex.j2",
            "llncs": "springer.tex.j2",
        }
        template_name = template_map.get(plan.target_document_class, "article.tex.j2")
        template = self._jinja_env.get_template(template_name)

        return template.render(
            plan=plan,
            raw_text=raw_text,
            sections=plan.sections,
            packages=plan.required_packages,
        )

    async def compile_latex(
        self,
        latex_source: str,
        session_id: str,
    ) -> CompilationResult:
        success, log_output, error_summary, pdf_data = await self._compiler.compile(
            latex_source, 
            timeout_seconds=self._timeout
        )

        if not success or not pdf_data:
            return CompilationResult(
                success=False,
                log_output=log_output,
                error_summary=error_summary,
            )

        pdf_key = f"{session_id}/output.pdf"
        tex_key = f"{session_id}/output.tex"

        await self._storage.upload_file(
            bucket=self._output_bucket,
            key=pdf_key,
            data=pdf_data,
            content_type="application/pdf",
        )

        await self._storage.upload_file(
            bucket=self._output_bucket,
            key=tex_key,
            data=latex_source.encode("utf-8"),
            content_type="text/x-tex",
        )

        return CompilationResult(
            success=True,
            pdf_key=pdf_key,
            tex_key=tex_key,
            log_output=log_output,
            error_summary=None,
        )

    async def compile_from_plan(
        self,
        plan: FormattingPlan,
        raw_text: str,
        session_id: str,
    ) -> tuple[str, CompilationResult]:
        latex_source = self.generate_latex(plan, raw_text)
        result = await self.compile_latex(
            latex_source=latex_source,
            session_id=session_id,
        )
        return latex_source, result
