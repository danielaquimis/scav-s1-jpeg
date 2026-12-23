"""Codecs, encoding ladder and HLS packaging (P2 ex 2-5)."""
import json
from dataclasses import dataclass
from uuid import uuid4

from services.video import VideoProcessor


@dataclass(frozen=True)
class Codec:
    """How to encode with one codec."""

    encoder: str
    extension: str
    audio: str
    options: tuple = ()


CODECS = {
    "h264": Codec("libx264", "mp4", "aac", ("-preset", "medium")),
    "vp8": Codec("libvpx", "webm", "libopus",
                 ("-deadline", "good", "-cpu-used", 4)),
    "vp9": Codec("libvpx-vp9", "webm", "libopus",
                 ("-deadline", "good", "-cpu-used", 4, "-row-mt", 1)),
    # hvc1 is the tag Apple players need
    "h265": Codec("libx265", "mp4", "aac",
                  ("-preset", "medium", "-tag:v", "hvc1")),
    "av1": Codec("libsvtav1", "mp4", "aac", ("-preset", 8)),
}


@dataclass(frozen=True)
class Rung:
    """One step of the encoding ladder."""

    height: int
    video_kbps: int
    audio_kbps: int


LADDER = (Rung(1080, 4500, 128), Rung(720, 2500, 128),
          Rung(480, 1200, 96), Rung(360, 700, 64))


class CodecConverter(VideoProcessor):
    """Encodes to any codec and measures the result."""

    # pylint: disable-next=too-many-arguments
    def encode(self, path, codec, kbps, *, height=None, audio_kbps=128,
               extra=(), job=None):
        """Encode at a bitrate. Everything in P2 goes through here."""
        spec = CODECS[codec]
        out = self.new_path(spec.extension)
        scale = ["-vf", f"scale=-2:{height}"] if height else []
        result = self.ffmpeg.run([
            "-i", path, "-map", "0:v:0", "-map", "0:a:0?", *scale,
            "-c:v", spec.encoder, *spec.options, "-b:v", f"{kbps}k",
            "-pix_fmt", "yuv420p", *extra,
            "-c:a", spec.audio, "-ac", 2, "-b:a", f"{audio_kbps}k", out], job)
        return self.describe(out, codec=codec, target_kbps=kbps,
                             encode_seconds=result["seconds"]), out

    def convert(self, path, codec, kbps, job=None):
        """Convert to one codec (ex 2)."""
        return self.encode(path, codec, kbps, job=job)[0]

    def vmaf(self, reference, distorted, job=None):
        """VMAF, 0-100, of a video against its original."""
        info = self.info(reference)
        log = self.folder.parent / "tmp" / f"{uuid4().hex}.json"
        # Same size, format and start time, or the frames don't match
        graph = (f"[0:v]scale={info['width']}:{info['height']}:flags=bicubic,"
                 f"format=yuv420p,setpts=PTS-STARTPTS[d];"
                 f"[1:v]format=yuv420p,setpts=PTS-STARTPTS[r];"
                 f"[d][r]libvmaf=log_fmt=json:n_threads=4:log_path={log}")
        self.ffmpeg.run(["-i", distorted, "-i", reference, "-lavfi", graph,
                         "-f", "null", "-"], job)
        score = json.loads(log.read_text())["pooled_metrics"]["vmaf"]["mean"]
        log.unlink()
        return round(score, 2)

    def codec_wars(self, path, kbps, job=None):
        """The four codecs at the same bitrate (ex 3)."""
        rows = []
        for codec in ("vp8", "vp9", "h265", "av1"):
            row, out = self.encode(path, codec, kbps, job=job)
            rows.append({**row, "real_kbps": round(
                self.info(out)["bitrate_bps"] / 1000),
                "vmaf": self.vmaf(path, out, job)})
        return {"target_kbps": kbps, "results": rows}


class EncodingLadder(CodecConverter):
    """Several renditions of the same video (ex 4)."""

    def rungs_for(self, path):
        """Never upscale: skip the rungs above the source."""
        height = self.info(path)["height"]
        rungs = [rung for rung in LADDER if rung.height <= height]
        return rungs or [Rung(height // 2 * 2, 500, 64)]

    def _build(self, path, job):
        renditions = []
        for rung in self.rungs_for(path):
            rate = rung.video_kbps
            extra = [
                "-maxrate", f"{int(rate * 1.1)}k", "-bufsize", f"{rate * 2}k",
                # A key frame every 2 s in every rung, at the same instant:
                # the player can only switch quality on a key frame
                "-force_key_frames", "expr:gte(t,n_forced*2)",
                "-sc_threshold", 0]
            info, out = self.encode(path, "h264", rate, height=rung.height,
                                    audio_kbps=rung.audio_kbps, extra=extra,
                                    job=job)
            renditions.append(({**info, "height": rung.height}, out, rung))
        return renditions

    def build(self, path, job=None):
        """Generate the ladder as separate MP4 files."""
        return {"ladder": [info for info, _, _ in self._build(path, job)]}


class HlsPackager(EncodingLadder):
    """Turns a ladder into an HLS stream (ex 5)."""

    def __init__(self, ffmpeg, folder, streams):
        super().__init__(ffmpeg, folder)
        self.streams = streams

    def package(self, path, job=None):
        """Build the ladder, then cut it in segments without re-encoding."""
        has_audio = self.info(path)["has_audio"]
        renditions = self._build(path, job)
        stream_id = uuid4().hex
        folder = self.streams / stream_id
        folder.mkdir()
        inputs, maps, variants = [], [], []
        for i, (_, out, rung) in enumerate(renditions):
            inputs += ["-i", out]
            maps += ["-map", f"{i}:v:0"]
            # -c copy: FFmpeg doesn't know the bitrate, we have to say it
            maps += [f"-b:v:{i}", f"{rung.video_kbps}k"]
            variant = f"v:{i}"
            if has_audio:
                maps += ["-map", f"{i}:a:0"]
                variant += f",a:{i}"
            variants.append(f"{variant},name:{rung.height}p")
        self.ffmpeg.run([
            *inputs, *maps, "-c", "copy", "-f", "hls", "-hls_time", 2,
            "-hls_playlist_type", "vod",
            "-hls_flags", "independent_segments",
            "-hls_segment_filename", folder / "%v_%03d.ts",
            "-master_pl_name", "master.m3u8",
            "-var_stream_map", " ".join(variants), folder / "%v.m3u8"], job)
        return {"master": f"/streams/{stream_id}/master.m3u8",
                "ladder": [info for info, _, _ in renditions]}
