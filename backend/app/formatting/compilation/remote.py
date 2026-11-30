"""remote.py — Compile via the latex-compiler microservice (Docker)."""

from __future__ import annotations

import base64
from typing import Optional

import httpx

from app.formatting.compilation.base import LatexCompiler
from app.formatting.compilation.log_parser import parse_latex_log
from app.formatting.compilation.models import CompileResult, CompilerCapabilities
from app.formatting.errors import CompilerUnavailableError
from app.journals.models import TexEngine

COMPILE_PATH = "/compile"  # contract of latex-compiler/main.py
CAPABILITIES_PATH = "/capabilities"
_NETWORK_GRACE_SECONDS = 10


class RemoteLatexCompiler(LatexCompiler):
    def __init__(
        self,
        service_url: str,
        passes: int,
        timeout_seconds: int,
        transport: Optional[httpx.AsyncBaseTransport] = None,  # injectable for tests
    ) -> None:
        self._url = service_url.rstrip("/") + COMPILE_PATH
        self._capabilities_url = service_url.rstrip("/") + CAPABILITIES_PATH
        self._passes = passes
        self._timeout = timeout_seconds
        self._transport = transport

    async def compile(self, source: str, engine: TexEngine) -> CompileResult:
        payload = {
            "latex_source": source,
            "engine": engine,
            "passes": self._passes,
            "timeout_seconds": self._timeout,
        }
        try:
            timeout = self._timeout * self._passes + _NETWORK_GRACE_SECONDS
            async with httpx.AsyncClient(timeout=timeout, transport=self._transport) as client:
                response = await client.post(self._url, json=payload)
                response.raise_for_status()
        except httpx.HTTPError as exc:
            raise CompilerUnavailableError(
                f"LaTeX compiler service at {self._url} is unreachable: {exc}"
            ) from exc

        data = response.json()
        log = data.get("log_output", "")
        pdf_b64 = data.get("pdf_base64")
        return CompileResult(
            success=bool(data.get("success")),
            pdf=base64.b64decode(pdf_b64) if pdf_b64 else None,
            log=log,
            timed_out=bool(data.get("timed_out")),
            diagnostics=parse_latex_log(log),
        )

    async def capabilities(self, document_classes: list[str]) -> CompilerCapabilities:
        try:
            async with httpx.AsyncClient(timeout=_NETWORK_GRACE_SECONDS, transport=self._transport) as client:
                response = await client.get(self._capabilities_url, params={"classes": ",".join(document_classes)})
                response.raise_for_status()
        except httpx.HTTPError as exc:
            return CompilerCapabilities(available=False, error=f"Compiler service unreachable: {exc}")
        data = response.json()
        return CompilerCapabilities(available=True, engines=data.get("engines", []),
                                    pandoc=bool(data.get("pandoc")), classes=data.get("classes", {}))
