"""
factory.py — Build the Configured Artifact Storage
=====================================================
Backend is selected by `settings.storage.backend`. To add one (e.g. S3,
GCS): implement BaseArtifactStorage and register a builder below.
"""

from __future__ import annotations

from typing import Callable

from app.config import Settings
from app.storage.base import BaseArtifactStorage


def _build_local(settings: Settings) -> BaseArtifactStorage:
    from app.storage.local_storage import LocalArtifactStorage

    return LocalArtifactStorage(base_path=settings.storage.resolved_local_path)


def _build_minio(settings: Settings) -> BaseArtifactStorage:
    from app.storage.minio_storage import MinIOArtifactStorage

    if not (settings.minio_access_key and settings.minio_secret_key):
        raise ValueError(
            "Storage backend is 'minio' but MINIO_ACCESS_KEY / MINIO_SECRET_KEY "
            "are not set in backend/.env."
        )
    cfg = settings.storage
    return MinIOArtifactStorage(
        endpoint_url=cfg.minio_endpoint,
        access_key=settings.minio_access_key.get_secret_value(),
        secret_key=settings.minio_secret_key.get_secret_value(),
        secure=cfg.minio_secure,
        region=cfg.minio_region,
    )


_BUILDERS: dict[str, Callable[[Settings], BaseArtifactStorage]] = {
    "local": _build_local,
    "minio": _build_minio,
}


def build_storage(settings: Settings) -> BaseArtifactStorage:
    """Instantiate the storage backend selected in configuration."""
    return _BUILDERS[settings.storage.backend](settings)
