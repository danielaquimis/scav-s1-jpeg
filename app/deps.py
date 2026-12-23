"""Shared objects and upload helpers used by the routers."""
from uuid import uuid4

from fastapi import HTTPException, UploadFile

from app import config
from app.jobs import JobManager
from services.ffmpeg_client import FFmpegClient
from services.image import ImageProcessor
from services.transcoding import HlsPackager

ffmpeg = FFmpegClient(config.FFMPEG_URL)
images = ImageProcessor(ffmpeg)
# HlsPackager inherits every video operation, so one object is enough
videos = HlsPackager(ffmpeg, config.VIDEOS, config.STREAMS)
jobs = JobManager()


def save_upload(upload: UploadFile, path, limit):
    """Copy an upload to disk in pieces, and stop if it's too big.

    The name sent by the client is never used: ../../etc/passwd is harmless.
    """
    size = 0
    try:
        with open(path, "wb") as output:
            while chunk := upload.file.read(1024 * 1024):
                size += len(chunk)
                if size > limit:
                    raise HTTPException(413, "File too large")
                output.write(chunk)
        if size == 0:
            raise HTTPException(400, "Empty file")
    except HTTPException:
        path.unlink(missing_ok=True)
        raise


def new_tmp(extension):
    """A unique temporary path in the shared volume."""
    return config.TMP / f"{uuid4().hex}.{extension}"


def video_path(video_id: str):
    """Turn a video id into its path, or 404."""
    # Only our own hex ids: no "/", "." or "*" can reach the file system
    if len(video_id) == 32 and all(c in "0123456789abcdef" for c in video_id):
        for path in config.VIDEOS.glob(f"{video_id}.*"):
            return path
    raise HTTPException(404, "Video not found")
