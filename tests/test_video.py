"""S2 and P2 endpoints."""
import pytest

from app import config, deps


def codec_of(client, result):
    """Codec of the video created by a job."""
    return client.get(f"/videos/{result['video_id']}/info").json()["codec"]


def test_info(client, video_id):
    info = client.get(f"/videos/{video_id}/info").json()
    assert (info["codec"], info["width"], info["fps"]) == ("h264", 640, 25)
    assert info["duration_s"] == pytest.approx(3, abs=0.1)


def test_resize(client, video_id, run_job):
    job = run_job(f"/videos/{video_id}/resize", height=240)
    info = client.get(f"/videos/{job['result']['video_id']}/info").json()
    assert (info["width"], info["height"]) == (320, 240)
    assert job["progress"] == 100


def test_chroma_compare(client, video_id, run_job):
    results = run_job(f"/videos/{video_id}/chroma/compare")["result"]
    formats = [client.get(f"/videos/{r['video_id']}/info").json()["pix_fmt"]
               for r in results["results"]]
    assert formats == ["yuv444p", "yuv422p", "yuv420p"]


def test_container_has_four_tracks(client, video_id, run_job):
    result = run_job(f"/videos/{video_id}/container", seconds=2)["result"]
    found = client.get(f"/videos/{result['video_id']}/tracks").json()
    assert found["count"] == 4
    assert [(t["codec"], t["channels"]) for t in found["tracks"]] == [
        ("h264", None), ("aac", 1), ("mp3", 2), ("ac3", 2)]


def test_motion_vectors_are_drawn(client, video_id, run_job):
    """The output must differ from the input, not just exist."""
    result = run_job(f"/videos/{video_id}/motion-vectors")["result"]
    original = deps.video_path(video_id)
    drawn = deps.video_path(result["video_id"])
    log = deps.ffmpeg.run(["-i", drawn, "-i", original, "-lavfi", "ssim",
                           "-f", "null", "-"])["stderr"]
    assert float(log.split("All:")[1].split()[0]) < 0.95


def test_motion_vectors_partial_macroblock(client, run_job):
    """180 is not a multiple of 16, like 1080: it used to crash FFmpeg."""
    path = config.TMP / "test_180.mp4"
    deps.ffmpeg.run(["-f", "lavfi", "-i", "testsrc2=s=320x180:d=1",
                     "-pix_fmt", "yuv420p", "-c:v", "libx264", path])
    answer = client.post("/videos", files={"file": path.read_bytes()}).json()
    job = run_job(f"/videos/{answer['video_id']}/motion-vectors")
    assert job["status"] == "done", job["error"]
    info = client.get(f"/videos/{job['result']['video_id']}/info").json()
    assert (info["width"], info["height"]) == (320, 180)


def test_histogram_is_wider(client, video_id, run_job):
    result = run_job(f"/videos/{video_id}/histogram")["result"]
    info = client.get(f"/videos/{result['video_id']}/info").json()
    assert info["height"] == 480 and info["width"] > 640


@pytest.mark.parametrize("g,bf,start", [
    (12, 2, "IBBPBBP"), (10, 0, "IPPPPPPPPPI"), (1, 0, "IIII")])
def test_gop_pattern(video_id, run_job, g, bf, start):
    result = run_job(f"/videos/{video_id}/gop/encode", g=g, bf=bf)["result"]
    assert result["sequence"].startswith(start)


def test_gop_sizes(client, video_id):
    gop = client.get(f"/videos/{video_id}/gop").json()
    assert len(gop["frames"]) == len(gop["sequence"]) == 75
    assert gop["summary"]["I"]["avg_size"] > gop["summary"]["B"]["avg_size"]


@pytest.mark.parametrize("codec,name", [
    ("vp8", "vp8"), ("vp9", "vp9"), ("h265", "hevc"), ("av1", "av1")])
def test_convert(client, video_id, run_job, codec, name):
    job = run_job(f"/videos/{video_id}/convert", codec=codec, kbps=500)
    assert codec_of(client, job["result"]) == name


def test_codec_wars(video_id, run_job):
    log = deps.ffmpeg.run(["-filters"])["stdout"]
    if "libvmaf" not in log:
        pytest.skip("this FFmpeg has no libvmaf (the container's does)")
    rows = run_job(f"/videos/{video_id}/codec-wars", kbps=500)
    rows = rows["result"]["results"]
    assert [r["codec"] for r in rows] == ["vp8", "vp9", "h265", "av1"]
    assert all(50 < r["vmaf"] <= 100 for r in rows)


def test_ladder_never_upscales(video_id, run_job):
    ladder = run_job(f"/videos/{video_id}/ladder")["result"]["ladder"]
    assert [rung["height"] for rung in ladder] == [480, 360]


def test_stream(client, video_id, run_job):
    job = run_job(f"/videos/{video_id}/stream")
    assert job["status"] == "done", job["error"]
    url = job["result"]["master"]
    master = client.get(url).text
    assert master.count("#EXT-X-STREAM-INF") == 2
    assert "RESOLUTION=640x480" in master and "480p.m3u8" in master
    folder = url.rsplit("/", 1)[0]
    # Quality switching needs the same cuts in all the renditions
    cuts = [[line for line in client.get(f"{folder}/{name}.m3u8").text
             .splitlines() if line.startswith("#EXTINF")]
            for name in ("480p", "360p")]
    assert cuts[0] == cuts[1] and cuts[0]
    assert client.get(f"{folder}/480p_000.ts").status_code == 200
