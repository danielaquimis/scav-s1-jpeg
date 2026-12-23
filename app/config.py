"""Settings, all overridable with environment variables."""
import os
from pathlib import Path

DATA_DIR = Path(os.getenv("DATA_DIR", "./data")).resolve()
FFMPEG_URL = os.getenv("FFMPEG_URL", "http://localhost:9000")

MAX_IMAGE_BYTES = int(os.getenv("MAX_IMAGE_MB", "20")) * 1024 * 1024
MAX_VIDEO_BYTES = int(os.getenv("MAX_VIDEO_MB", "1000")) * 1024 * 1024
# A long video would keep FFmpeg busy while the others wait (issue #1)
MAX_VIDEO_SECONDS = float(os.getenv("MAX_VIDEO_MINUTES", "10")) * 60
# All the videos and streams together; the oldest and biggest are deleted
MAX_STORAGE_BYTES = int(os.getenv("MAX_STORAGE_GB", "5")) * 1024 ** 3
MAX_IMAGE_PIXELS = 50_000_000  # a tiny file can hide a gigantic image
MAX_ACTIVE_JOBS = 10

VIDEOS = DATA_DIR / "videos"
STREAMS = DATA_DIR / "streams"
TMP = DATA_DIR / "tmp"
for folder in (VIDEOS, STREAMS, TMP):
    folder.mkdir(parents=True, exist_ok=True)
