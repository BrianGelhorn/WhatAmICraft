#!/usr/bin/env python3
"""Behavior check for YouTube video and vertical thumbnail uploads."""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from publishing.common import PublishRequest  # noqa: E402
from publishing import settings, youtube  # noqa: E402
import publish  # noqa: E402


def check_grant_recovery() -> None:
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {
        "YOUTUBE_CLIENT_ID": "test-channel", "YOUTUBE_CLIENT_SECRET": "test-secret",
        "YOUTUBE_REFRESH_TOKEN": "expired-test-token",
    }), patch.object(settings, "SECRETS_PATH", Path(tmp) / "test.json"), \
            patch.object(youtube, "REJECTED_GRANT", Path(tmp) / "health/rejected"), \
            patch.object(youtube, "json_request") as request:
        request.side_effect = [RuntimeError('HTTP 400: {"error":"invalid_grant"}'),
                               ({"access_token": "test-access"}, {})]
        for _ in range(2):
            try:
                youtube._access_token()
            except RuntimeError as exc:
                assert str(exc) == youtube.RECONNECT
            else:
                raise AssertionError("A rejected token must block the upload")
        assert request.call_count == 1
        assert "expired-test-token" not in youtube.REJECTED_GRANT.read_text()
        settings.SECRETS_PATH.write_text(json.dumps({"YOUTUBE_REFRESH_TOKEN": "renewed-test-token"}))
        settings.apply_runtime(settings.DEFAULT_CONFIG)
        assert youtube._access_token() == "test-access"
        assert request.call_args.kwargs["form"]["refresh_token"] == "renewed-test-token"
        assert not youtube.REJECTED_GRANT.exists()
        request.side_effect = [RuntimeError("HTTP 503"), ({"access_token": "retry"}, {})]
        try:
            youtube._access_token()
        except RuntimeError as exc:
            assert str(exc) == "HTTP 503"
        else:
            raise AssertionError("Transient failures must propagate")
        assert youtube._access_token() == "retry"


def main() -> None:
    check_grant_recovery()
    fixture = ROOT / "out" / "test-youtube-publishing"
    shutil.rmtree(fixture, ignore_errors=True)
    try:
        video = fixture / "episode.mp4"
        thumbnail = fixture / "episode.vertical.jpg"
        video.parent.mkdir(parents=True)
        video.write_bytes(b"video")
        thumbnail.write_bytes(b"vertical-jpeg")
        calls: list[tuple[str, dict, bytes]] = []
        original_access_token = youtube._access_token
        original_json_request = youtube.json_request
        original_request = youtube.request
        try:
            youtube._access_token = lambda: "test-token"
            youtube.json_request = lambda *_args, **_kwargs: ({}, {"Location": "https://upload.test/video"})

            def request(url: str, **kwargs):
                calls.append((url, kwargs.get("headers", {}), kwargs.get("data", b"")))
                if "thumbnails/set" in url:
                    return 200, {}, json.dumps({"items": [{"high": {"url": "https://img.test/thumb"}}]}).encode()
                return 200, {}, b'{"id":"video-1"}'

            youtube.request = request
            result = youtube.publish(PublishRequest("mc-01", video, thumbnail, "Title", "Caption", []))
            assert result["id"] == "video-1"
            assert result["thumbnail"] == thumbnail.name
            thumbnail_call = calls[-1]
            assert "thumbnails/set?videoId=video-1" in thumbnail_call[0]
            assert thumbnail_call[1]["Content-Type"] == "image/jpeg"
            assert thumbnail_call[2] == b"vertical-jpeg"
        finally:
            youtube._access_token = original_access_token
            youtube.json_request = original_json_request
            youtube.request = original_request
    finally:
        shutil.rmtree(fixture, ignore_errors=True)

    thumbnail = ROOT / "out" / "test-youtube-publishing" / "episode.vertical.jpg"
    calls: list[tuple[dict, str]] = []
    original_thumbnail_for = publish.thumbnail_for
    original_render = publish.render_thumbnails
    original_copy = publish.copy_thumbnail_config
    try:
        available = False

        def thumbnail_for(_episode):
            return thumbnail if available else None

        def render(config, stem):
            nonlocal available
            available = True
            calls.append((config, stem))
            return [thumbnail]

        publish.thumbnail_for = thumbnail_for
        publish.copy_thumbnail_config = lambda episode: {"episode": episode}
        publish.render_thumbnails = render
        episode = {"id": "mc-01", "target": {"id": "unknown"}}
        assert publish.ensure_thumbnail(episode) == thumbnail
        assert calls == [({"episode": episode}, "mc-01-unknown")]
    finally:
        publish.thumbnail_for = original_thumbnail_for
        publish.render_thumbnails = original_render
        publish.copy_thumbnail_config = original_copy

    print("ok: YouTube uploads, confirms, and backfills the vertical thumbnail")


if __name__ == "__main__":
    main()
