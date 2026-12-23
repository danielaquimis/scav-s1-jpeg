"""Shared fixtures.

In Docker the tests use the real FFmpeg container (FFMPEG_URL is set).
Outside Docker they start the same worker in a thread.
"""
import os
import tempfile
import threading
import time
from pathlib import Path

import pytest

if "FFMPEG_URL" not in os.environ:
    from ffmpeg_worker.server import make_server
    _server = make_server("127.0.0.1", 0)
    threading.Thread(target=_server.serve_forever, daemon=True).start()
    os.environ["FFMPEG_URL"] = f"http://127.0.0.1:{_server.server_port}"
    os.environ["DATA_DIR"] = tempfile.mkdtemp()

# These imports read the environment, so they must come after it
from fastapi.testclient import TestClient  # noqa: E402

from app import config, deps  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    """HTTP client without a real server."""
    return TestClient(app)


@pytest.fixture(scope="session")
def image():
    """Bytes of a 320x240 PNG."""
    path = config.TMP / "test_image.png"
    deps.ffmpeg.run(["-f", "lavfi", "-i", "testsrc2=s=320x240",
                     "-frames:v", 1, path])
    return path.read_bytes()


@pytest.fixture(scope="session")
def video_file():
    """Path of a 3 s, 640x480 test video with stereo audio."""
    path = config.TMP / "test_video.mp4"
    deps.ffmpeg.run(["-f", "lavfi", "-i", "testsrc2=s=640x480:r=25:d=3",
                     "-f", "lavfi", "-i", "sine=d=3", "-ac", 2,
                     "-pix_fmt", "yuv420p", "-c:v", "libx264", path])
    return path


@pytest.fixture(scope="session")
def video_id(client, video_file):
    """The test video, already uploaded."""
    answer = client.post("/videos", files={"file": video_file.read_bytes()})
    assert answer.status_code == 201, answer.text
    return answer.json()["video_id"]


@pytest.fixture(scope="session")
def run_job(client):
    """Start a job, wait until it ends and return its final state."""
    def run(url, **params):
        answer = client.post(url, params=params)
        assert answer.status_code == 202, answer.text
        job_id = answer.json()["job_id"]
        for _ in range(1200):
            job = client.get(f"/jobs/{job_id}").json()
            if job["status"] in ("done", "failed"):
                return job
            time.sleep(0.1)
        raise AssertionError("The job never finished")
    return run


@pytest.fixture
def tmp_path():
    """Like the pytest one, but in the volume shared with FFmpeg."""
    with tempfile.TemporaryDirectory(dir=config.TMP) as folder:
        yield Path(folder)
