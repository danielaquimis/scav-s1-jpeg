"""Attacks against the API (P1 ex 10): each one must fail politely."""
import zlib

import pytest

from app import config, deps
from app.jobs import JobManager, TooManyJobs


@pytest.mark.parametrize("name", ["../../etc/passwd", "a;rm -rf /.png",
                                  "-i.png"])
def test_malicious_file_name(client, image, name):
    answer = client.post("/image/resize", files={"file": (name, image)},
                         data={"factor": 2})
    assert answer.status_code == 200


@pytest.mark.parametrize("body", [b"", b"not an image", b"\x89PNG\r\n\x1a\n"])
def test_corrupt_image(client, body):
    answer = client.post("/image/resize", files={"file": ("a.png", body)},
                         data={"factor": 2})
    assert answer.status_code == 400


def test_too_big(client, monkeypatch):
    monkeypatch.setattr(config, "MAX_IMAGE_BYTES", 1000)
    answer = client.post("/battle", files={"file": b"x" * 2000},
                         data={"target_kb": 5})
    assert answer.status_code == 413


def test_decompression_bomb(client):
    """A few bytes that claim to be a 60000 x 60000 image."""
    def chunk(kind, data):
        return (len(data).to_bytes(4, "big") + kind + data
                + zlib.crc32(kind + data).to_bytes(4, "big"))
    side = (60000).to_bytes(4, "big")
    bomb = (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", side + side + b"\x08\x02\x00\x00\x00")
            + chunk(b"IDAT", zlib.compress(b"\0" * 100000))
            + chunk(b"IEND", b""))
    answer = client.post("/image/resize", files={"file": bomb},
                         data={"factor": 2})
    assert answer.status_code in (400, 413)


def test_mini_jpeg_rejects_big_images(client, monkeypatch, image):
    """Pure Python code: a big photo would keep a thread busy."""
    from app.routers import image as router
    monkeypatch.setattr(router, "MAX_MINI_JPEG_PIXELS", 1000)
    answer = client.post("/jpeg/encode", files={"file": image})
    assert answer.status_code == 413


def test_playlist_cannot_read_server_files(client, video_file):
    """An HLS playlist disguised as .mp4 that points to a local file."""
    playlist = ("#EXTM3U\n#EXT-X-TARGETDURATION:3\n#EXTINF:3,\n"
                f"file://{video_file}\n#EXT-X-ENDLIST\n").encode()
    answer = client.post("/videos", files={"file": ("a.mp4", playlist)})
    assert answer.status_code == 400


@pytest.mark.parametrize("bad_id", ["*", "[0-9a-f]*", "a" * 32])
def test_bad_video_id(client, video_file, bad_id):
    """There must be a stored video: without one, "*" finds nothing."""
    client.post("/videos", files={"file": video_file.read_bytes()})
    assert client.get(f"/videos/{bad_id}/info").status_code == 404


def test_queue_is_limited(monkeypatch):
    monkeypatch.setattr(config, "MAX_ACTIVE_JOBS", 0)
    with pytest.raises(TooManyJobs):
        JobManager().submit(lambda job: None)


def test_uploads_are_cleaned(client):
    client.post("/image/resize", files={"file": b"junk"}, data={"factor": 2})
    assert not list(config.TMP.glob("*.img"))


def test_worker_rejects_other_tools():
    import httpx
    answer = httpx.post(f"{deps.ffmpeg.url}/run",
                        json={"tool": "sh", "args": ["-c", "id"]})
    assert answer.status_code == 400
