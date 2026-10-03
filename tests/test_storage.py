"""
One contract, every artifact store: local and MinIO behave identically.
MinIO runs when TEST_MINIO_ENDPOINT is set (credentials: TEST_MINIO_ACCESS_KEY /
TEST_MINIO_SECRET_KEY), e.g. against `docker compose up minio`:

    TEST_MINIO_ENDPOINT=127.0.0.1:9000 TEST_MINIO_ACCESS_KEY=… TEST_MINIO_SECRET_KEY=… pytest tests/test_storage.py
"""

import json
import os
import urllib.error
import urllib.request
import uuid

import pytest

from app.storage.local_storage import LocalArtifactStorage

MINIO_ENDPOINT = os.getenv("TEST_MINIO_ENDPOINT")


@pytest.fixture(params=["local", "minio"])
async def store(request, tmp_path):
    """(storage, bucket) — MinIO gets a throwaway bucket, removed afterwards."""
    bucket = f"test-{uuid.uuid4().hex[:12]}"
    if request.param == "local":
        yield LocalArtifactStorage(tmp_path), bucket
        return
    if not MINIO_ENDPOINT:
        pytest.skip("TEST_MINIO_ENDPOINT not set")
    from app.storage.minio_storage import MinIOArtifactStorage

    storage = MinIOArtifactStorage(MINIO_ENDPOINT, os.environ["TEST_MINIO_ACCESS_KEY"],
                                   os.environ["TEST_MINIO_SECRET_KEY"], secure=False, region="us-east-1")
    yield storage, bucket
    for key in await storage.list_files(bucket):
        await storage.delete_file(bucket, key)
    storage._client.delete_bucket(Bucket=bucket)


async def test_round_trip_list_and_delete(store):
    storage, bucket = store
    await storage.prepare([bucket])
    await storage.upload_file(bucket, "sessions/a/v1/paper.pdf", b"%PDF", "application/pdf")
    await storage.upload_file(bucket, "sessions/b/v1/paper.pdf", b"%PDF", "application/pdf")
    assert await storage.download_file(bucket, "sessions/a/v1/paper.pdf") == b"%PDF"
    assert await storage.list_files(bucket, "sessions/a/") == ["sessions/a/v1/paper.pdf"]
    await storage.delete_file(bucket, "sessions/a/v1/paper.pdf")
    await storage.delete_file(bucket, "sessions/a/v1/paper.pdf")  # idempotent
    assert await storage.list_files(bucket) == ["sessions/b/v1/paper.pdf"]


async def test_missing_object(store):
    storage, bucket = store
    await storage.prepare([bucket])
    with pytest.raises(FileNotFoundError):
        await storage.download_file(bucket, "nope.pdf")


async def test_local_leaves_no_empty_folders(tmp_path):
    storage = LocalArtifactStorage(tmp_path)
    await storage.upload_file("outputs", "sessions/a/v1/paper.pdf", b"%PDF")
    await storage.upload_file("outputs", "sessions/b/v1/paper.pdf", b"%PDF")
    await storage.delete_file("outputs", "sessions/a/v1/paper.pdf")
    assert not (tmp_path / "outputs" / "sessions" / "a").exists()
    assert (tmp_path / "outputs" / "sessions" / "b" / "v1").is_dir()


async def test_local_keys_cannot_escape_the_storage_root(tmp_path):
    storage = LocalArtifactStorage(tmp_path / "root")
    with pytest.raises(ValueError):
        await storage.upload_file("outputs", "../../escape.txt", b"x")
    assert not (tmp_path / "escape.txt").exists()


@pytest.mark.skipif(not MINIO_ENDPOINT, reason="TEST_MINIO_ENDPOINT not set")
async def test_minio_buckets_are_private_after_prepare(store):
    storage, bucket = store
    if isinstance(storage, LocalArtifactStorage):
        pytest.skip("MinIO only")
    await storage.prepare([bucket])
    await storage.upload_file(bucket, "paper.pdf", b"%PDF")
    public_read = {"Version": "2012-10-17", "Statement": [{
        "Effect": "Allow", "Principal": {"AWS": ["*"]}, "Action": ["s3:GetObject"],
        "Resource": [f"arn:aws:s3:::{bucket}/*"]}]}
    storage._client.put_bucket_policy(Bucket=bucket, Policy=json.dumps(public_read))
    assert urllib.request.urlopen(f"http://{MINIO_ENDPOINT}/{bucket}/paper.pdf").read() == b"%PDF"  # was public

    await storage.prepare([bucket])  # startup: private again
    with pytest.raises(urllib.error.HTTPError) as denied:
        urllib.request.urlopen(f"http://{MINIO_ENDPOINT}/{bucket}/paper.pdf")
    assert denied.value.code == 403
