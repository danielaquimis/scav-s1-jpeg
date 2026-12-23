"""Image endpoints (P1)."""
import shutil
from subprocess import CalledProcessError
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from starlette.background import BackgroundTask

from app import config
from app.deps import images, new_tmp, save_upload
from services.ffmpeg_client import FFmpegError

router = APIRouter(tags=["P1 - images"])
Chroma = Literal["4:4:4", "4:2:2", "4:2:0"]
Algorithm = Literal["bicubic", "neighbor", "bilinear", "area", "lanczos"]
# The mini-JPEG is pure Python: a big photo would block a thread for minutes
MAX_MINI_JPEG_PIXELS = 4_000_000


class RGB(BaseModel):
    """One pixel, 0-255."""

    r: int = Field(ge=0, le=255)
    g: int = Field(ge=0, le=255)
    b: int = Field(ge=0, le=255)


def receive_image(upload, max_pixels=config.MAX_IMAGE_PIXELS):
    """Save the upload and check that it's a real, reasonable image."""
    path = new_tmp("img")
    save_upload(upload, path, config.MAX_IMAGE_BYTES)
    try:
        width, height = images.size(path)
        if width * height == 0:  # truncated header
            raise HTTPException(400, "Not a valid image")
        if width * height > max_pixels:
            raise HTTPException(413, "Too many pixels")
    except (FFmpegError, LookupError) as error:
        path.unlink()
        raise HTTPException(400, "Not a valid image") from error
    except HTTPException:
        path.unlink()
        raise
    return path


def send_and_delete(path, media_type):
    """Return the file and delete it from the volume afterwards."""
    return FileResponse(path, media_type=media_type,
                        background=BackgroundTask(path.unlink))


@router.post("/color/rgb-to-yuv")
def rgb_to_yuv(pixel: RGB):
    """Convert one pixel with the S1 code."""
    y, u, v = images.rgb_to_yuv(pixel.r, pixel.g, pixel.b)
    return {"y": y, "u": u, "v": v}


@router.post("/image/resize", response_class=FileResponse)
def resize(file: UploadFile = File(), factor: float = Form(2, ge=1, le=64),
           algorithm: Algorithm = Form("bicubic")):
    """Divide the size by a factor (2 = half) with the S1 code."""
    source, output = receive_image(file), new_tmp("png")
    try:
        if min(images.size(source)) / factor < 2:
            raise HTTPException(422, "The result would be too small")
        images.resize(source, output, factor, algorithm)
    except CalledProcessError as error:
        raise HTTPException(502, "FFmpeg could not resize it") from error
    finally:
        source.unlink()
    return send_and_delete(output, "image/png")


@router.post("/image/chroma", response_class=FileResponse)
def chroma(file: UploadFile = File(), mode: Chroma = Form("4:2:0")):
    """Change the chroma subsampling of an image."""
    source, output = receive_image(file), new_tmp("jpg")
    try:
        images.chroma(source, output, mode)
    finally:
        source.unlink()
    return send_and_delete(output, "image/jpeg")


@router.post("/jpeg/encode")
def jpeg_encode(file: UploadFile = File(),
                quality: int = Form(50, ge=1, le=100)):
    """Encode (in gray) with the S1 mini-JPEG: size and PSNR."""
    source = receive_image(file, MAX_MINI_JPEG_PIXELS)
    try:
        return images.mini_jpeg(source, quality)
    except OSError as error:  # Pillow is stricter than FFmpeg
        raise HTTPException(400, "Not a valid image") from error
    finally:
        source.unlink()


@router.post("/battle")
def battle(file: UploadFile = File(), target_kb: float = Form(gt=0, le=20000)):
    """JPEG vs JPEG2000 at the same file size."""
    source = receive_image(file)
    folder = config.TMP / uuid4().hex
    folder.mkdir()
    try:
        return images.battle(source, folder, int(target_kb * 1024))
    finally:
        source.unlink()
        shutil.rmtree(folder)
