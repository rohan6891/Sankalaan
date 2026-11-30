"""
minio_storage.py — MinIO / S3-compatible storage (boto3)
===========================================================
boto3 is synchronous, so calls run in a worker thread to keep the event
loop responsive.
"""

from __future__ import annotations

import asyncio
from typing import Optional

import boto3
from botocore.exceptions import ClientError

from app.storage.base import BaseArtifactStorage


class MinIOArtifactStorage(BaseArtifactStorage):
    def __init__(self, endpoint_url: str, access_key: str, secret_key: str, secure: bool, region: str) -> None:
        protocol = "https" if secure else "http"
        self._client = boto3.client(
            "s3",
            endpoint_url=f"{protocol}://{endpoint_url}",
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name=region,
        )
        self._known_buckets: set[str] = set()

    async def _ensure_bucket(self, bucket: str) -> None:
        if bucket in self._known_buckets:
            return
        try:
            await asyncio.to_thread(self._client.head_bucket, Bucket=bucket)
        except ClientError as exc:
            if exc.response["Error"]["Code"] not in ("404", "NoSuchBucket"):
                raise  # e.g. 403: wrong credentials — not a missing bucket
            await asyncio.to_thread(self._client.create_bucket, Bucket=bucket)
        self._known_buckets.add(bucket)

    async def prepare(self, buckets: list[str]) -> None:
        for bucket in buckets:
            await self._ensure_bucket(bucket)
            # private by design: drop any policy that would let a client read objects directly
            await asyncio.to_thread(self._client.delete_bucket_policy, Bucket=bucket)

    async def upload_file(
        self, bucket: str, key: str, data: bytes, content_type: str = "application/octet-stream"
    ) -> str:
        await self._ensure_bucket(bucket)
        await asyncio.to_thread(self._client.put_object, Bucket=bucket, Key=key, Body=data, ContentType=content_type)
        return f"{bucket}/{key}"

    async def download_file(self, bucket: str, key: str) -> bytes:
        try:
            response = await asyncio.to_thread(self._client.get_object, Bucket=bucket, Key=key)
        except ClientError as exc:
            if exc.response["Error"]["Code"] in ("NoSuchKey", "NoSuchBucket"):
                raise FileNotFoundError(f"Object not found: {bucket}/{key}") from exc
            raise
        return await asyncio.to_thread(response["Body"].read)

    async def list_files(self, bucket: str, prefix: Optional[str] = None) -> list[str]:
        await self._ensure_bucket(bucket)
        paginator = self._client.get_paginator("list_objects_v2")

        def collect() -> list[str]:
            pages = paginator.paginate(Bucket=bucket, **({"Prefix": prefix} if prefix else {}))
            return [obj["Key"] for page in pages for obj in page.get("Contents", [])]

        return await asyncio.to_thread(collect)

    async def delete_file(self, bucket: str, key: str) -> None:
        await asyncio.to_thread(self._client.delete_object, Bucket=bucket, Key=key)
