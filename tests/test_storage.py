"""Local artifact storage."""

import pytest

from app.storage.local_storage import LocalArtifactStorage


async def test_round_trip_list_and_delete(tmp_path):
    storage = LocalArtifactStorage(tmp_path)
    await storage.upload_file("outputs", "sessions/a/v1/paper.pdf", b"%PDF")
    await storage.upload_file("outputs", "sessions/b/v1/paper.pdf", b"%PDF")
    assert await storage.download_file("outputs", "sessions/a/v1/paper.pdf") == b"%PDF"
    assert await storage.list_files("outputs", "sessions/a/") == ["sessions/a/v1/paper.pdf"]
    await storage.delete_file("outputs", "sessions/a/v1/paper.pdf")
    await storage.delete_file("outputs", "sessions/a/v1/paper.pdf")  # idempotent
    assert await storage.list_files("outputs") == ["sessions/b/v1/paper.pdf"]
    assert await storage.list_files("empty-bucket") == []
    # no empty folders left behind; the bucket itself and siblings stay
    assert not (tmp_path / "outputs" / "sessions" / "a").exists()
    assert (tmp_path / "outputs" / "sessions" / "b" / "v1").is_dir()


async def test_missing_object(tmp_path):
    with pytest.raises(FileNotFoundError):
        await LocalArtifactStorage(tmp_path).download_file("outputs", "nope.pdf")


async def test_keys_cannot_escape_the_storage_root(tmp_path):
    storage = LocalArtifactStorage(tmp_path / "root")
    with pytest.raises(ValueError):
        await storage.upload_file("outputs", "../../escape.txt", b"x")
    assert not (tmp_path / "escape.txt").exists()
