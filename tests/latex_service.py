"""
Shared access to the real latex-compiler service for integration tests.
Tests using `requires_latex_service` are skipped when it is unreachable.

    LATEX_SERVICE_URL=http://localhost:8080 pytest -m integration
"""

import os

import httpx
import pytest

SERVICE_URL = os.getenv("LATEX_SERVICE_URL", "http://localhost:8080")


def _capabilities() -> dict | None:
    try:
        response = httpx.get(f"{SERVICE_URL}/capabilities", timeout=5)
        data = response.json()
    except (httpx.HTTPError, ValueError):
        return None
    return data if response.status_code == 200 and "classes" in data else None


CAPABILITIES = _capabilities()

requires_latex_service = [
    pytest.mark.integration,
    pytest.mark.skipif(CAPABILITIES is None, reason=f"latex-compiler not reachable at {SERVICE_URL}"),
]


def class_installed(document_class: str) -> bool:
    return bool(CAPABILITIES and CAPABILITIES["classes"].get(document_class))
