"""Run the S2 exercises on a video and save the evidence in docs/s2.

    python3 scripts/s2_results.py ~/Downloads/bbb_20s.mp4

Needs the API running, and curl, ffmpeg and ffprobe on this computer.
The videos are saved next to the original, never in the repository.
"""
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

API = "http://localhost:8000"
DOCS = Path("docs/s2")
# (g, bf): the default-like one, long without B, and only I frames
GOPS = ((12, 2), (250, 0), (1, 0))


def call(path, method="GET"):
    """Call the API and return its JSON."""
    request = urllib.request.Request(API + path, method=method)
    with urllib.request.urlopen(request) as answer:
        return json.load(answer)


def run_job(label, path):
    """Start a job, show its progress and return its result."""
    job = call(path, "POST")
    while job["status"] in ("queued", "running"):
        print(f"\r{label}: {job['progress']}%  ", end="", flush=True)
        time.sleep(0.5)
        job = call(f"/jobs/{job['job_id']}")
    if job["status"] == "failed":
        raise SystemExit(f"\n{label} failed: {job['error']}")
    print(f"\r{label}: done   ")
    return job["result"]


def save(name, data):
    """Save some JSON as evidence."""
    (DOCS / name).write_text(json.dumps(data, indent=2) + "\n")


def download(result, path):
    """Copy a result out of the container."""
    urllib.request.urlretrieve(API + result["url"], path)
    return path


def frame(video, name, second=10):
    """Save one frame of a video as a screenshot."""
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(second),
                    "-i", str(video), "-frames:v", "1", str(DOCS / name)],
                   check=True)


def main(source):
    """All the exercises, in order."""
    DOCS.mkdir(parents=True, exist_ok=True)
    folder = source.parent
    answer = json.loads(subprocess.run(
        ["curl", "-s", "-F", f"file=@{source}", f"{API}/videos"],
        capture_output=True, text=True, check=True).stdout)
    if "video_id" not in answer:
        raise SystemExit(f"Upload failed: {answer}")
    url = f"/videos/{answer['video_id']}"

    result = run_job("Ex 2 resolution", f"{url}/resize?height=480")
    save("ex2_resize.json", call(f"/videos/{result['video_id']}/info"))

    rows = run_job("Ex 3 chroma", f"{url}/chroma/compare")["results"]
    table = ["| Chroma | Size (MB) | % of 4:4:4 |", "|---|---|---|"]
    for row in rows:
        size = row["size_bytes"]
        table.append(f"| {row['chroma']} | {size / 1e6:.2f} | "
                     f"{100 * size / rows[0]['size_bytes']:.0f}% |")
    (DOCS / "ex3_chroma.md").write_text("\n".join(table) + "\n")

    save("ex4_info.json", call(f"{url}/info"))

    result = run_job("Ex 5 container", f"{url}/container")
    save("ex6_tracks.json", call(f"/videos/{result['video_id']}/tracks"))
    mp4 = download(result, folder / "bbb_container.mp4")
    probe = subprocess.run(["ffprobe", "-hide_banner", mp4.name], cwd=folder,
                           capture_output=True, text=True, check=True)
    (DOCS / "ex5_ffprobe.txt").write_text(probe.stderr)

    result = run_job("Ex 7 motion vectors", f"{url}/motion-vectors")
    frame(download(result, folder / "bbb_motion_vectors.mp4"),
          "ex7_motion_vectors.png")

    result = run_job("Ex 8 histogram", f"{url}/histogram")
    frame(download(result, folder / "bbb_histogram.mp4"), "ex8_histogram.png")

    gops = [run_job(f"Ex 9 GOP g={g} bf={bf}",
                    f"{url}/gop/encode?g={g}&bf={bf}") for g, bf in GOPS]
    save("ex9_gop.json", gops)
    lines = ["| g | bf | Size (MB) | I | P | B | First frames |",
             "|---|---|---|---|---|---|---|"]
    for row in gops:
        cells = [f"{row['summary'][k]['count']} x "
                 f"{row['summary'][k]['avg_size'] / 1000:.1f} KB"
                 if k in row["summary"] else "-" for k in "IPB"]
        lines.append(f"| {row['g']} | {row['bf']} | "
                     f"{row['size_bytes'] / 1e6:.2f} | {' | '.join(cells)} | "
                     f"`{row['sequence'][:16]}` |")
    (DOCS / "ex9_gop.md").write_text("\n".join(lines) + "\n")

    print("\n" + "\n".join(table) + "\n\n" + "\n".join(lines))
    print(f"\nEvidence in {DOCS}. Videos in {folder}.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(Path(sys.argv[1]).expanduser().resolve())
