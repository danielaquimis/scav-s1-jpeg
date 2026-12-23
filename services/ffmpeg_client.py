"""The only place of the project that talks to the FFmpeg container."""
import json

import httpx

# Demuxers we accept. Playlists (hls, concat...) are left out on purpose:
# they can point to other files of the server or to internal URLs.
VIDEO_FORMATS = "mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,avi,mpegts,flv,mpeg"
IMAGE_FORMATS = "png_pipe,jpeg_pipe,webp_pipe,bmp_pipe,tiff_pipe,j2k_pipe"


class FFmpegError(RuntimeError):
    """FFmpeg finished with an error."""


class FFmpegClient:
    """Sends ffmpeg / ffprobe commands to the worker."""

    def __init__(self, url):
        self.url = url

    def _call(self, tool, args, timeout):
        try:
            response = httpx.post(
                f"{self.url}/run", timeout=timeout + 3600,
                json={"tool": tool, "args": [str(a) for a in args],
                      "timeout": timeout})
            response.raise_for_status()
        except httpx.HTTPError as error:
            raise FFmpegError(f"FFmpeg worker unreachable: {error}") from error
        result = response.json()
        if result["returncode"] != 0:
            if result["returncode"] < 0:  # e.g. -11 = segmentation fault
                raise FFmpegError(
                    f"FFmpeg crashed (signal {-result['returncode']})")
            last_lines = result["stderr"].strip().splitlines()[-4:]
            raise FFmpegError(" | ".join(last_lines) or "unknown error")
        return result

    def run(self, args, job=None, timeout=3600):
        """Run ffmpeg. With a job, FFmpeg also reports its progress."""
        head = ["-hide_banner", "-nostdin", "-y"]
        if job:
            head += ["-progress", job.progress_file]
        result = self._call("ffmpeg", head + list(args), timeout)
        if job:
            job.next_step()
        return result

    def probe(self, path, *args, formats=VIDEO_FORMATS):
        """Run ffprobe and return its JSON output as a dict."""
        result = self._call("ffprobe", [
            "-v", "error", "-format_whitelist", formats,
            "-of", "json", *args, path], timeout=300)
        return json.loads(result["stdout"])
