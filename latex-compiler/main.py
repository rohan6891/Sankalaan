"""
LaTeX Compiler Service
=========================
Stateless sandbox around TeX Live + pandoc. It only EXECUTES:
log interpretation and every decision stay in the backend.

POST /compile        LaTeX source → PDF (base64) + raw log
POST /convert/docx   LaTeX source → DOCX (base64) via pandoc
GET  /capabilities   engines + which document classes are installed
"""

import asyncio
import base64
import os
import re
import shutil
import tempfile
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

# The caller chooses the engine per document (journal profiles decide);
# only these binaries may ever be executed.
Engine = Literal["lualatex", "pdflatex", "xelatex"]
ALLOWED_ENGINES: tuple[str, ...] = Engine.__args__
PANDOC = os.getenv("PANDOC_PATH", "pandoc")
MAX_TIMEOUT_SECONDS = int(os.getenv("MAX_TIMEOUT_SECONDS", "180"))
PROBED_CLASSES = ["article", "IEEEtran", "acmart", "llncs", "elsarticle", "sn-jnl"]
CLASS_NAME = re.compile(r"[A-Za-z0-9_-]{1,64}")

app = FastAPI(title="LaTeX Compiler Service")


class CompileRequest(BaseModel):
    latex_source: str
    engine: Engine
    timeout_seconds: int = Field(default=60, ge=1)
    passes: int = Field(default=2, ge=1, le=4)


class CompileResponse(BaseModel):
    success: bool
    exit_code: int | None
    log_output: str
    pdf_base64: str | None = None
    timed_out: bool = False


class ConvertRequest(BaseModel):
    latex_source: str
    timeout_seconds: int = Field(default=60, ge=1)


class ConvertResponse(BaseModel):
    success: bool
    log_output: str
    docx_base64: str | None = None


async def _run(args: list[str], cwd: str, timeout: int) -> tuple[int | None, str, bool]:
    """Run a process; returns (exit code, combined output, timed out)."""
    process = await asyncio.create_subprocess_exec(
        *args, cwd=cwd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT
    )
    try:
        stdout, _ = await asyncio.wait_for(process.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        process.kill()
        await process.wait()
        return None, "", True
    return process.returncode, stdout.decode("utf-8", errors="replace"), False


@app.post("/compile", response_model=CompileResponse)
async def compile_latex(req: CompileRequest) -> CompileResponse:
    timeout = min(req.timeout_seconds, MAX_TIMEOUT_SECONDS)
    with tempfile.TemporaryDirectory() as tmpdir:
        Path(tmpdir, "paper.tex").write_text(req.latex_source, encoding="utf-8")
        log, exit_code = "", None
        for number in range(1, req.passes + 1):
            exit_code, output, timed_out = await _run(
                [req.engine, "-interaction=nonstopmode", "-file-line-error", "paper.tex"], tmpdir, timeout
            )
            log += f"\n=== Pass {number} ===\n{output}"
            if timed_out:
                return CompileResponse(success=False, exit_code=None, log_output=log, timed_out=True)
            if exit_code != 0:
                break  # later passes cannot fix a hard error
        pdf = Path(tmpdir, "paper.pdf")
        pdf_b64 = base64.b64encode(pdf.read_bytes()).decode() if pdf.exists() else None
        return CompileResponse(
            success=exit_code == 0 and pdf_b64 is not None,
            exit_code=exit_code,
            log_output=log,
            pdf_base64=pdf_b64,
        )


@app.post("/convert/docx", response_model=ConvertResponse)
async def convert_docx(req: ConvertRequest) -> ConvertResponse:
    timeout = min(req.timeout_seconds, MAX_TIMEOUT_SECONDS)
    with tempfile.TemporaryDirectory() as tmpdir:
        Path(tmpdir, "paper.tex").write_text(req.latex_source, encoding="utf-8")
        exit_code, output, timed_out = await _run(
            [PANDOC, "paper.tex", "--from=latex", "--to=docx", "--output=paper.docx"], tmpdir, timeout
        )
        docx = Path(tmpdir, "paper.docx")
        if timed_out or exit_code != 0 or not docx.exists():
            return ConvertResponse(success=False, log_output=output or "pandoc timed out")
        return ConvertResponse(
            success=True, log_output=output, docx_base64=base64.b64encode(docx.read_bytes()).decode()
        )


async def _class_installed(name: str) -> bool:
    if not shutil.which("kpsewhich"):
        return False
    exit_code, output, _ = await _run(["kpsewhich", f"{name}.cls"], cwd=tempfile.gettempdir(), timeout=10)
    return exit_code == 0 and bool(output.strip())


@app.get("/capabilities")
async def capabilities(classes: str = "") -> dict:
    """`classes`: comma-separated document classes to probe (letters, digits, '-', '_' only)."""
    requested = [c for c in classes.split(",") if c] or PROBED_CLASSES
    invalid = [c for c in requested if not CLASS_NAME.fullmatch(c)]
    if invalid:
        raise HTTPException(status_code=422, detail=f"Invalid class name(s): {', '.join(invalid)}")
    classes = {name: await _class_installed(name) for name in requested}  # no shell involved
    engines = [engine for engine in ALLOWED_ENGINES if shutil.which(engine)]
    return {"engines": engines, "pandoc": shutil.which(PANDOC) is not None, "classes": classes}


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}
