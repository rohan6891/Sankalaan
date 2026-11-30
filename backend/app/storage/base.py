"""
base.py — Artifact storage interface
=======================================
Object storage for document files (uploads, .tex, PDFs, JSON reports).
Implementations: local filesystem (development) and MinIO/S3.

Clients never receive raw bucket/key URLs: files are streamed through the
API's session- and version-scoped endpoints — so buckets are always private.
"""

from abc import ABC, abstractmethod
from typing import Optional


class BaseArtifactStorage(ABC):
    async def prepare(self, buckets: list[str]) -> None:
        """Startup: make sure the buckets exist and are private (fails fast if storage is unreachable)."""

    @abstractmethod
    async def upload_file(
        self, bucket: str, key: str, data: bytes, content_type: str = "application/octet-stream"
    ) -> str:
        """Store bytes; returns '{bucket}/{key}'."""

    @abstractmethod
    async def download_file(self, bucket: str, key: str) -> bytes:
        """Read bytes. Raises FileNotFoundError if the object does not exist."""

    @abstractmethod
    async def list_files(self, bucket: str, prefix: Optional[str] = None) -> list[str]:
        """Keys in a bucket, optionally only those starting with `prefix`."""

    @abstractmethod
    async def delete_file(self, bucket: str, key: str) -> None:
        """Delete an object (no error if it does not exist)."""
