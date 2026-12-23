"""Video endpoints (S2 and P2).

Reading is immediate. Anything that encodes returns a job (202): ask
GET /jobs/{job_id} until its status is "done".
"""
from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, Response

from app import config
from app.cleanup import make_room
from app.deps import jobs, save_upload, video_path, videos
from services.ffmpeg_client import FFmpegError

router = APIRouter()
S2, P2 = ["S2 - MPEG-4 lab"], ["P2 - codec wars"]
Path = Depends(video_path)


def start(function, path, *args, steps=1, duration=None):
    """Queue a job on a video."""
    make_room(busy=jobs.busy(), keep=path)
    duration = duration or videos.info(path)["duration_s"]
    return jobs.submit(function, path, *args, duration=duration, steps=steps)


def check_length(seconds):
    """Refuse videos that are too long, or that don't say their length."""
    if seconds <= 0:
        raise HTTPException(400, "The video does not say its length")
    if seconds > config.MAX_VIDEO_SECONDS:
        limit = config.MAX_VIDEO_SECONDS / 60
        raise HTTPException(413, f"The video is too long: it lasts "
                                 f"{seconds / 60:.1f} minutes and the limit "
                                 f"is {limit:g}")


@router.post("/videos", status_code=201, tags=["videos"])
def upload(file: UploadFile = File()):
    """Upload a video. Use the returned video_id in the other endpoints."""
    make_room(busy=jobs.busy())
    path = videos.new_path("mp4")
    save_upload(file, path, config.MAX_VIDEO_BYTES)
    try:
        info = videos.info(path)
        check_length(info["duration_s"])
    except (FFmpegError, ValueError, LookupError) as error:
        path.unlink()
        raise HTTPException(400, "Not a valid video") from error
    except HTTPException:
        path.unlink()
        raise
    return {"video_id": path.stem, "info": info}


@router.get("/videos/{video_id}/file", tags=["videos"])
def download(path=Path):
    """Download or play a video."""
    kind = "video/webm" if path.suffix == ".webm" else "video/mp4"
    return FileResponse(path, media_type=kind)


@router.get("/jobs/{job_id}", tags=["videos"])
def job_status(job_id: str):
    """Status, progress (0-100) and result of a job."""
    if job_id not in jobs.jobs:
        raise HTTPException(404, "Job not found")
    return jobs.jobs[job_id].public()


@router.get("/videos/{video_id}/info", tags=S2)
def info(path=Path):
    """Ex 4: codec, profile, level, bitrate, fps, pix_fmt, duration..."""
    return videos.info(path)


@router.get("/videos/{video_id}/tracks", tags=S2)
def tracks(path=Path):
    """Ex 6: how many tracks, and the type and codec of each."""
    return videos.tracks(path)


@router.get("/videos/{video_id}/gop", tags=S2)
def gop(path=Path, seconds: float = Query(20, gt=0, le=60)):
    """Ex 9: frame types (I/P/B) and the size of each frame."""
    return videos.gop(path, seconds)


@router.post("/videos/{video_id}/resize", status_code=202, tags=S2)
def resize(path=Path, height: int = Query(ge=16, le=4320, multiple_of=2),
           width: int = Query(-2, ge=-2, le=7680, multiple_of=2)):
    """Ex 2: change the resolution. width = -2 keeps the aspect ratio."""
    if width == 0:
        raise HTTPException(422, "width must be -2 or at least 2")
    return start(videos.resize, path, width, height)


@router.post("/videos/{video_id}/chroma", status_code=202, tags=S2)
def chroma(path=Path,
           mode: Literal["4:4:4", "4:2:2", "4:2:0"] = Query("4:2:0")):
    """Ex 3: change the chroma subsampling."""
    return start(videos.chroma, path, mode)


@router.post("/videos/{video_id}/chroma/compare", status_code=202, tags=S2)
def compare_chroma(path=Path):
    """Ex 3: file size of 4:4:4 vs 4:2:2 vs 4:2:0."""
    return start(videos.compare_chroma, path, steps=3)


@router.post("/videos/{video_id}/container", status_code=202, tags=S2)
def container(path=Path, seconds: float = Query(20, gt=0, le=600),
              start_at: float = Query(0, ge=0)):
    """Ex 5: cut and package with AAC mono + MP3 stereo + AC3."""
    return start(videos.container, path, seconds, start_at, duration=seconds)


@router.post("/videos/{video_id}/motion-vectors", status_code=202, tags=S2)
def motion_vectors(path=Path):
    """Ex 7: draw the macroblocks and the motion vectors."""
    return start(videos.motion_vectors, path)


@router.post("/videos/{video_id}/histogram", status_code=202, tags=S2)
def histogram(path=Path):
    """Ex 8: show the YUV histogram next to the video."""
    return start(videos.histogram, path)


@router.post("/videos/{video_id}/gop/encode", status_code=202, tags=S2)
def encode_gop(path=Path, g: int = Query(12, ge=1, le=600),
               bf: int = Query(2, ge=0, le=16)):
    """Ex 9: encode with your own -g and -bf."""
    return start(videos.encode_gop, path, g, bf)


@router.post("/videos/{video_id}/convert", status_code=202, tags=P2)
def convert(path=Path,
            codec: Literal["vp8", "vp9", "h265", "av1", "h264"] = Query(),
            kbps: int = Query(2000, ge=50, le=50000)):
    """Ex 2: convert to VP8, VP9, H.265 or AV1."""
    return start(videos.convert, path, codec, kbps)


@router.post("/videos/{video_id}/codec-wars", status_code=202, tags=P2)
def codec_wars(path=Path, kbps: int = Query(2000, ge=50, le=50000)):
    """Ex 3: time, size and VMAF of the four codecs."""
    return start(videos.codec_wars, path, kbps, steps=8)


@router.post("/videos/{video_id}/ladder", status_code=202, tags=P2)
def ladder(path=Path):
    """Ex 4: encoding ladder, without upscaling."""
    return start(videos.build, path, steps=len(videos.rungs_for(path)))


@router.post("/videos/{video_id}/stream", status_code=202, tags=P2)
def stream(path=Path):
    """Ex 5: encoding ladder packaged as HLS."""
    return start(videos.package, path, steps=len(videos.rungs_for(path)) + 1)


@router.get("/videos/{video_id}/thumbnail", tags=["videos"],
            response_class=Response)
def thumbnail(path=Path, t: float = Query(0, ge=0, allow_inf_nan=False)):
    """One frame of the video, at second t, as a JPEG."""
    try:
        image = videos.thumbnail(path, t)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    # Bytes, not FileResponse: the file is already deleted
    return Response(image, media_type="image/jpeg")
