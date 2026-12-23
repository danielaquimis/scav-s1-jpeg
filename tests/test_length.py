"""Limit of the length of the videos (issue #1)."""
import pytest

from app import config, deps


@pytest.fixture(scope="module")
def long_video():
    """Bytes of a video of 10 minutes and 5 seconds, tiny and at 1 fps."""
    path = config.TMP / "long.mp4"
    deps.ffmpeg.run(["-f", "lavfi", "-i", "color=s=64x64:r=1:d=605",
                     "-c:v", "libx264", "-pix_fmt", "yuv420p", path])
    return path.read_bytes()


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
    path = config.TMP / "live.mkv"
    deps.ffmpeg.run(["-f", "lavfi", "-i", "color=s=64x64:d=1", "-c:v",
                     "libx264", "-f", "matroska", "-live", 1, path])
    assert upload(client, path.read_bytes()).status_code == 400
