"""artifacts.py — Access to stored artifacts (PDF / TeX)."""

from fastapi import APIRouter, HTTPException, Response

from app.api.dependencies import SettingsDep, StorageDep

router = APIRouter(tags=["Artifacts"])

_MEDIA_TYPES = {".pdf": "application/pdf", ".tex": "text/x-tex"}


@router.get("/artifacts/{bucket}/{key:path}")
async def get_artifact_url(
    bucket: str, key: str, storage: StorageDep, settings: SettingsDep
) -> dict[str, str]:
    """Temporary download URL for an artifact."""
    if not await storage.file_exists(bucket, key):
        raise HTTPException(status_code=404, detail="Artifact not found")
    url = await storage.get_presigned_url(
        bucket, key, expires_in=settings.storage.presigned_url_expiry_seconds
    )
    return {"url": url}


@router.get("/artifact-content/{bucket}/{key:path}")
async def get_artifact_content(bucket: str, key: str, storage: StorageDep) -> Response:
    """Stream an artifact through the API (used by browser clients)."""
    try:
        data = await storage.download_file(bucket, key)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Artifact not found") from exc

    suffix = key[key.rfind("."):].lower() if "." in key else ""
    return Response(content=data, media_type=_MEDIA_TYPES.get(suffix, "text/plain"))
