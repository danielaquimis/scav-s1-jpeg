# S1 helpers to run FFmpeg.
# P1 change: the API container has no FFmpeg, so without a local one the
# command goes to the FFmpeg container. The rest is the S1 code.
import os
import shutil
import subprocess

import httpx


def call_ffmpeg(args):
    # same result object in both cases: returncode, stdout, stderr
    if shutil.which("ffmpeg"):
        return subprocess.run(["ffmpeg"] + args, capture_output=True, text=True)
    url = os.getenv("FFMPEG_URL", "http://localhost:9000")
    answer = httpx.post(f"{url}/run", timeout=600,
                        json={"tool": "ffmpeg", "args": args}).json()
    return subprocess.CompletedProcess(args, answer["returncode"],
                                       answer["stdout"], answer["stderr"])


def run_ffmpeg(args):
    # small helper so I don't have to write the same thing every time
    call_ffmpeg(["-y", "-loglevel", "error"] + args).check_returncode()


def compare(img1, img2, gray=False):
    # returns (psnr, ssim) between two images using the ffmpeg filters
    fmt = "gray" if gray else "rgb24"
    result = []
    for f in ["psnr", "ssim"]:
        p = call_ffmpeg(["-i", img1, "-i", img2, "-lavfi",
                         f"[0]format={fmt}[a];[1]format={fmt}[b];[a][b]{f}",
                         "-f", "null", "-"])
        lines = [l for l in p.stderr.splitlines() if f.upper() in l]
        if p.returncode != 0 or not lines:
            raise RuntimeError(f"ffmpeg {f} failed on {img1} / {img2}:\n{p.stderr}")
        line = lines[-1]
        if f == "psnr":
            result.append(float(line.split("average:")[1].split()[0]))
        else:
            result.append(float(line.split("All:")[1].split()[0]))
    return result[0], result[1]
