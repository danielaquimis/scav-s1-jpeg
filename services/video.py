"""Video operations of S2. P2 classes inherit from VideoProcessor."""
from fractions import Fraction
from uuid import uuid4

from services.ffmpeg_client import FFmpegError

CHROMA_VIDEO = {"4:4:4": "yuv444p", "4:2:2": "yuv422p", "4:2:0": "yuv420p"}
X264 = ["-c:v", "libx264", "-preset", "veryfast", "-crf", 23]
# 4:2:0 is what every player can decode
H264 = [*X264, "-pix_fmt", "yuv420p"]


def frame_rate(rate):
    """"30000/1001" -> 29.97. None if the container stores "0/0"."""
    num, den = map(int, rate.split("/"))
    fps = float(Fraction(num, den)) if den else 0
    return round(fps, 3) if fps else None


def summarise(frames):
    """Count and average size of the I, P and B frames."""
    summary = {}
    for kind in "IPB":
        sizes = [f["size"] for f in frames if f["type"] == kind]
        if sizes:
            summary[kind] = {"count": len(sizes),
                             "avg_size": round(sum(sizes) / len(sizes))}
    return summary


class VideoProcessor:
    """Base class: knows where videos live and how to call FFmpeg."""

    def __init__(self, ffmpeg, folder):
        self.ffmpeg = ffmpeg
        self.folder = folder

    def new_path(self, extension="mp4"):
        """A fresh output path. Its name (without suffix) is the video id."""
        return self.folder / f"{uuid4().hex}.{extension}"

    @staticmethod
    def describe(path, **extra):
        """What a job returns for each video it creates."""
        return {"video_id": path.stem, "url": f"/videos/{path.stem}/file",
                "size_bytes": path.stat().st_size, **extra}

    # ---------- reading (ex 4, 6, 9) ----------
    def info(self, path):
        """Relevant data of the video (ex 4)."""
        data = self.ffmpeg.probe(path, "-show_format", "-show_streams")
        video = next((s for s in data["streams"]
                      if s["codec_type"] == "video"), None)
        if video is None:
            raise ValueError("The file has no video stream")
        return {
            "container": data["format"]["format_name"],
            "duration_s": float(data["format"].get("duration", 0)),
            "bitrate_bps": int(data["format"].get("bit_rate", 0)),
            "size_bytes": int(data["format"]["size"]),
            "codec": video["codec_name"],
            "profile": video.get("profile"),
            "level": video.get("level"),
            "width": video["width"], "height": video["height"],
            "fps": frame_rate(video["avg_frame_rate"]),
            "pix_fmt": video.get("pix_fmt"),
            "has_audio": any(s["codec_type"] == "audio"
                             for s in data["streams"]),
        }

    def lasts_more_than(self, path, seconds):
        """Look for real packets after that second.

        The length written in the file can be false: a long video that says
        "1 second" is still processed until the end.
        """
        packets = self.ffmpeg.probe(
            path, "-select_streams", "v:0", "-read_intervals", f"{seconds}%",
            "-show_entries", "packet=pts_time")["packets"]
        return any(float(p.get("pts_time", 0)) > seconds for p in packets)

    def tracks(self, path):
        """Number of tracks, with the type and codec of each (ex 6)."""
        streams = self.ffmpeg.probe(path, "-show_streams")["streams"]
        return {"count": len(streams), "tracks": [
            {"index": s["index"], "type": s["codec_type"],
             "codec": s.get("codec_name"), "channels": s.get("channels"),
             "bitrate_bps": int(s.get("bit_rate", 0)) or None}
            for s in streams]}

    def gop(self, path, seconds=20):
        """Frame types in display order and the size of each (ex 9)."""
        frames = self.ffmpeg.probe(
            path, "-select_streams", "v:0", "-read_intervals", f"%+{seconds}",
            "-show_entries", "frame=pict_type,pkt_size")["frames"]
        frames = [{"type": f["pict_type"], "size": int(f["pkt_size"])}
                  for f in frames if "pict_type" in f]
        return {"sequence": "".join(f["type"] for f in frames),
                "summary": summarise(frames), "frames": frames}

    def thumbnail(self, path, t=0):
        """The frame at second t, as the bytes of a JPEG."""
        duration = self.info(path)["duration_s"]
        if not 0 <= t <= duration:
            raise ValueError(f"t must be between 0 and {duration}")
        out = self.new_path("jpg")
        # Fixed notation: FFmpeg doesn't read exponents such as 1e-05
        seek = ["-ss", f"{t:.6f}", "-i", path, "-map", "0:v:0"]
        jpeg = ["-pix_fmt", "yuvj420p", "-q:v", 2, "-update", 1, out]
        try:
            try:
                self.ffmpeg.run([*seek, "-frames:v", 1, *jpeg])
            except FFmpegError:
                # Some FFmpeg versions fail when no frame starts after t,
                # others just write nothing. Both cases continue below.
                pass
            if not out.exists():
                # t is inside the last frame: decode from the previous
                # keyframe to the end, so the last frame is the one kept.
                # Passthrough: FFmpeg would drop frames from before t
                self.ffmpeg.run(["-noaccurate_seek", *seek,
                                 "-fps_mode", "passthrough", *jpeg])
            return out.read_bytes()
        finally:
            out.unlink(missing_ok=True)

    # ---------- writing (ex 2, 3, 5, 7, 8, 9) ----------
    def resize(self, path, width, height, job=None):
        """Change the resolution (ex 2). -2 = automatic and even."""
        out = self.new_path()
        self.ffmpeg.run(["-i", path, "-vf", f"scale={width}:{height}",
                         *H264, "-c:a", "aac", out], job)
        return self.describe(out)

    def chroma(self, path, mode, job=None):
        """Change the chroma subsampling (ex 3)."""
        out = self.new_path()
        self.ffmpeg.run(["-i", path, *X264, "-pix_fmt", CHROMA_VIDEO[mode],
                         "-an", out], job)
        return self.describe(out, chroma=mode)

    def compare_chroma(self, path, job=None):
        """Same CRF, three subsamplings: compare the sizes (ex 3)."""
        return {"note": "video only, x264, same CRF", "results": [
            self.chroma(path, mode, job) for mode in CHROMA_VIDEO]}

    def container(self, path, seconds=20, start=0, job=None):
        """20 s of video + AAC mono + MP3 stereo + AC3 in one MP4 (ex 5)."""
        if not self.info(path)["has_audio"]:
            raise ValueError("The video needs an audio track")
        out = self.new_path()
        self.ffmpeg.run([
            "-ss", start, "-t", seconds, "-i", path,
            # One video and the same audio three times
            "-map", "0:v:0", "-map", "0:a:0", "-map", "0:a:0",
            "-map", "0:a:0", *H264,
            "-c:a:0", "aac", "-ac:a:0", 1, "-b:a:0", "128k",
            "-c:a:1", "libmp3lame", "-ac:a:1", 2, "-b:a:1", "96k",
            "-c:a:2", "ac3", "-b:a:2", "192k",
            # Drop chapters/timecode: MP4 would store them as a 5th track
            "-map_chapters", -1, "-write_tmcd", 0, out], job)
        return self.describe(out, tracks=self.tracks(out))

    def motion_vectors(self, path, job=None):
        """Draw macroblocks and motion vectors (ex 7).

        The H.264 decoder exports both, so other codecs go to H.264 first.
        """
        source, info = path, self.info(path)
        if info["codec"] != "h264":
            source = self.new_path()
            self.ffmpeg.run(["-i", path, *H264,
                             "-an", source])
        out = self.new_path()
        # H.264 works with whole 16x16 macroblocks: 1080 lines are coded as
        # 1088. codecview draws the last row outside the image and crashes,
        # so we add the missing lines, draw, and cut them again.
        width, height = info["width"] // 2 * 2, info["height"] // 2 * 2
        graph = ("pad=ceil(iw/16)*16:ceil(ih/16)*16,"
                 "codecview=mv=pf+bf+bb:block=1,"
                 f"crop={width}:{height}:0:0")
        self.ffmpeg.run([
            # Decoder options: they must go BEFORE -i
            "-flags2", "+export_mvs", "-export_side_data", "+venc_params",
            "-i", source, "-vf", graph,
            *H264, "-c:a", "aac", out], job)
        if source != path:
            source.unlink()
        return self.describe(out)

    def histogram(self, path, job=None):
        """Video with its Y, U, V histograms on the right (ex 8)."""
        height = self.info(path)["height"] // 2 * 2
        out = self.new_path()
        graph = (f"[0:v]scale=-2:{height},format=yuv444p,split[a][b];"
                 f"[b]histogram=display_mode=stack,scale=-2:{height},"
                 f"format=yuv444p[h];[a][h]hstack")
        self.ffmpeg.run(["-i", path, "-filter_complex", graph, *H264,
                         "-an", out], job)
        return self.describe(out)

    def encode_gop(self, path, gop, b_frames, job=None):
        """Encode with a given -g and -bf and analyse the result (ex 9)."""
        out = self.new_path()
        self.ffmpeg.run([
            "-i", path, *H264, "-g", gop,
            "-bf", b_frames,
            # Fixed pattern: no extra I frames at scene cuts, no adaptive B
            "-sc_threshold", 0, "-b_strategy", 0, "-an", out], job)
        analysis = self.gop(out)
        analysis.pop("frames")
        return self.describe(out, g=gop, bf=b_frames, **analysis)
