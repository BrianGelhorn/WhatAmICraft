import hashlib
import json
import os
from pathlib import Path

from .common import PublishRequest, json_request, request, secret

MAX_THUMBNAIL_BYTES = 2 * 1024 * 1024


REJECTED_GRANT = Path(__file__).resolve().parents[2] / "out/health/youtube-invalid-grant"
RECONNECT = "invalid_grant: renová el acceso a YouTube en el dashboard antes de reintentar"


def _access_token() -> str:
    form = {
        "client_id": secret("YOUTUBE_CLIENT_ID"),
        "client_secret": secret("YOUTUBE_CLIENT_SECRET"),
        "refresh_token": secret("YOUTUBE_REFRESH_TOKEN"),
        "grant_type": "refresh_token",
    }
    # Persist only a digest. Never resubmit a rejected grant on a scheduler tick.
    digest = hashlib.sha256(json.dumps(form, sort_keys=True).encode()).hexdigest()
    if REJECTED_GRANT.is_file() and REJECTED_GRANT.read_text() == digest:
        raise RuntimeError(RECONNECT)
    try:
        token, _ = json_request("https://oauth2.googleapis.com/token", method="POST", form=form)
    except RuntimeError as error:
        if "invalid_grant" not in str(error):
            raise
        REJECTED_GRANT.parent.mkdir(parents=True, exist_ok=True)
        REJECTED_GRANT.write_text(digest)
        raise RuntimeError(RECONNECT) from None
    REJECTED_GRANT.unlink(missing_ok=True)
    return token["access_token"]


def publish(item: PublishRequest) -> dict:
    access_token = _access_token()
    size = item.video.stat().st_size
    metadata = {
        "snippet": {
            "title": item.title[:100],
            "description": item.description[:5000],
            "tags": item.hashtags,
            "categoryId": os.getenv("YOUTUBE_CATEGORY_ID", "20"),
        },
        "status": {"privacyStatus": os.getenv("YOUTUBE_PRIVACY_STATUS", "private")},
    }
    _, headers = json_request(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        method="POST",
        headers={
            "Authorization": f"Bearer {access_token}",
            "X-Upload-Content-Length": str(size),
            "X-Upload-Content-Type": "video/mp4",
        },
        payload=metadata,
    )
    upload_url = headers.get("Location")
    if not upload_url:
        raise RuntimeError("YouTube no devolvió la URL de carga")
    _, _, body = request(
        upload_url,
        method="PUT",
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "video/mp4",
            "Content-Length": str(size),
        },
        data=item.video.read_bytes(),
    )
    result = json.loads(body)
    video_id = result["id"]
    payload = {"id": video_id, "url": f"https://www.youtube.com/shorts/{video_id}"}
    if not item.thumbnail or not item.thumbnail.is_file():
        raise RuntimeError("YouTube no recibió una miniatura vertical")
    thumbnail_size = item.thumbnail.stat().st_size
    if thumbnail_size > MAX_THUMBNAIL_BYTES:
        raise RuntimeError(f"YouTube miniatura supera 2 MB: {item.thumbnail.name}")
    try:
        _, _, thumbnail_body = request(
            f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={video_id}",
            method="POST",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "image/jpeg",
                "Content-Length": str(thumbnail_size),
            },
            data=item.thumbnail.read_bytes(),
        )
        thumbnail_result = json.loads(thumbnail_body or b"{}")
        if not thumbnail_result.get("items"):
            raise RuntimeError("YouTube no confirmó la miniatura")
        payload["thumbnail"] = item.thumbnail.name
    except Exception as error:
        raise RuntimeError(f"YouTube miniatura: {error}") from error
    return payload
