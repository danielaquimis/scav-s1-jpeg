"""Limit of the length of the videos (issue #1)."""
import struct

import pytest

from app import config, deps


def make_video(name, seconds, *options):
    """Bytes of a tiny video at 1 fps. The file is deleted."""
    path = config.TMP / name
    try:
        deps.ffmpeg.run(["-f", "lavfi", "-i",
                         f"color=s=64x64:r=1:d={seconds}", "-c:v", "libx264",
                         "-pix_fmt", "yuv420p", *options, path])
        return path.read_bytes()
    finally:
        path.unlink(missing_ok=True)


@pytest.fixture(scope="module")
def long_video():
    """Bytes of a video of 10 minutes and 5 seconds, tiny and at 1 fps."""
    return make_video("long.mp4", 605)


def upload(client, body):
    """Upload some bytes as a video."""
    return client.post("/videos", files={"file": body})


def test_more_than_10_minutes(client, long_video):
    before = set(config.VIDEOS.iterdir())
    answer = upload(client, long_video)
    assert answer.status_code == 413
    assert "too long" in answer.json()["detail"]
    # The refused video is not kept
    assert set(config.VIDEOS.iterdir()) == before


def test_the_limit_can_be_changed(client, long_video, monkeypatch):
    monkeypatch.setattr(config, "MAX_VIDEO_SECONDS", 11 * 60)
    assert upload(client, long_video).status_code == 201


def test_exactly_the_limit_is_accepted(client, video_file, monkeypatch):
    seconds = deps.videos.info(video_file)["duration_s"]
    monkeypatch.setattr(config, "MAX_VIDEO_SECONDS", seconds)
    assert upload(client, video_file.read_bytes()).status_code == 201


def test_unknown_length(client):
    """Without this check, a video without length would skip the limit."""
    body = make_video("live.mkv", 1, "-f", "matroska", "-live", 1)
    assert upload(client, body).status_code == 400


def test_false_length(client):
    """605 seconds, but the file says 1. Found by CodeRabbit in PR #2."""
    body = bytearray(make_video("false.mkv", 605))
    # 0x4489 is the Duration field of Matroska: a double, in milliseconds
    start = body.index(b"\x44\x89\x88") + 3
    body[start:start + 8] = struct.pack(">d", 1000.0)
    assert upload(client, bytes(body)).status_code == 413
