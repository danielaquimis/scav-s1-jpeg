"""Entry point of the API."""
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app import config
from app.cleanup import StorageFull
from app.jobs import TooManyJobs
from app.routers import image, video
from services.ffmpeg_client import FFmpegError

app = FastAPI(title="Monster API")
app.include_router(image.router)
app.include_router(video.router)


@app.get("/health", tags=["health"])
def health():
    """Is the API alive?"""
    return {"status": "ok"}


@app.exception_handler(FFmpegError)
def ffmpeg_failed(_request, error):
    """FFmpeg errors become a JSON answer instead of a crash."""
    return JSONResponse({"detail": str(error)}, status_code=502)


@app.exception_handler(TooManyJobs)
def queue_full(_request, error):
    """Too many jobs at the same time."""
    return JSONResponse({"detail": str(error)}, status_code=429)


@app.exception_handler(StorageFull)
def storage_full(_request, error):
    """No space left for more videos."""
    return JSONResponse({"detail": str(error)}, status_code=507)


app.mount("/streams", StaticFiles(directory=config.STREAMS), name="streams")
# Last: "/" would hide any route declared after it
app.mount("/", StaticFiles(directory=Path(__file__).parent / "static",
                           html=True), name="gui")
