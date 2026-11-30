"""local_storage.py — Filesystem storage for development (buckets are directories)."""

from __future__ import annotations

from pathlib import Path
from typing import Optional, Union

import aiofiles

from app.storage.base import BaseArtifactStorage


class LocalArtifactStorage(BaseArtifactStorage):
    def __init__(self, base_path: Union[str, Path]) -> None:
        self._base = Path(base_path).resolve()
        self._base.mkdir(parents=True, exist_ok=True)

    def _path(self, bucket: str, key: str) -> Path:
        path = (self._base / bucket / key).resolve()
        if not path.is_relative_to(self._base):  # defence in depth: no '../' escapes
            raise ValueError(f"Invalid storage key: {bucket}/{key}")
        return path

    async def prepare(self, buckets: list[str]) -> None:
        for bucket in buckets:
            (self._base / bucket).mkdir(parents=True, exist_ok=True)

    async def upload_file(
        self, bucket: str, key: str, data: bytes, content_type: str = "application/octet-stream"
    ) -> str:
        path = self._path(bucket, key)
        path.parent.mkdir(parents=True, exist_ok=True)
        async with aiofiles.open(path, "wb") as f:
            await f.write(data)
        return f"{bucket}/{key}"

    async def download_file(self, bucket: str, key: str) -> bytes:
        path = self._path(bucket, key)
        if not path.is_file():
            raise FileNotFoundError(f"Object not found: {bucket}/{key}")
        async with aiofiles.open(path, "rb") as f:
            return await f.read()

    async def list_files(self, bucket: str, prefix: Optional[str] = None) -> list[str]:
        bucket_dir = self._base / bucket
        if not bucket_dir.is_dir():
            return []
        keys = (p.relative_to(bucket_dir).as_posix() for p in bucket_dir.rglob("*") if p.is_file())
        return sorted(k for k in keys if prefix is None or k.startswith(prefix))

    async def delete_file(self, bucket: str, key: str) -> None:
        path = self._path(bucket, key)
        path.unlink(missing_ok=True)
        # like an object store: no empty "folders" left behind once their last file is gone
        bucket_dir = self._base / bucket
        for parent in path.parents:
            if parent == bucket_dir or not parent.is_relative_to(bucket_dir):
                break
            if not parent.is_dir():
                continue  # already gone (repeated delete)
            if any(parent.iterdir()):
                break
            parent.rmdir()
