"""Run Codec Wars against the API and save a table and a chart (P2 ex 3).

    pip install httpx matplotlib
    python scripts/codec_wars.py bbb_20s.mp4 --kbps 2000
"""
import argparse
import time
from pathlib import Path

import httpx
import matplotlib
matplotlib.use("Agg")  # no window needed
import matplotlib.pyplot as plt  # noqa: E402

PANELS = (("encode_seconds", "Encoding time (s), lower is better"),
          ("size_mb", "File size (MB), should be similar"),
          ("vmaf", "VMAF (0-100), higher is better"))


def measure(api, video, kbps):
    """Upload the video, run the job and return the four rows."""
    with open(video, "rb") as file:
        answer = httpx.post(f"{api}/videos", files={"file": file},
                            timeout=600)
    answer.raise_for_status()
    video_id = answer.json()["video_id"]
    job = httpx.post(f"{api}/videos/{video_id}/codec-wars",
                     params={"kbps": kbps}, timeout=60).json()
    while job["status"] in ("queued", "running"):
        print(f"\r{job['progress']}%", end="", flush=True)
        time.sleep(2)
        job = httpx.get(f"{api}/jobs/{job['job_id']}", timeout=60).json()
    if job["status"] == "failed":
        raise SystemExit(job["error"])
    rows = job["result"]["results"]
    for row in rows:
        row["size_mb"] = round(row["size_bytes"] / 1e6, 2)
    return rows


def save_table(rows, path):
    """Markdown table."""
    lines = ["| Codec | Time (s) | Size (MB) | Real kbps | VMAF |",
             "|---|---|---|---|---|"]
    lines += [f"| {r['codec'].upper()} | {r['encode_seconds']:.1f} | "
              f"{r['size_mb']} | {r['real_kbps']} | {r['vmaf']} |"
              for r in rows]
    path.write_text("\n".join(lines) + "\n")
    print("\n" + "\n".join(lines))


def save_chart(rows, path, title):
    """One panel per measure: they have different units."""
    figure, axes = plt.subplots(1, 3, figsize=(12, 3.2), sharey=True)
    names = [row["codec"].upper() for row in rows]
    for axis, (key, label) in zip(axes, PANELS):
        bars = axis.barh(names, [row[key] for row in rows],
                         color="#2a78d6", height=0.5)
        axis.bar_label(bars, padding=4, color="#333333", fmt="%.1f")
        axis.set_title(label, fontsize=10, loc="left")
        axis.margins(x=0.18)
        axis.spines[["top", "right", "bottom"]].set_visible(False)
        axis.xaxis.set_visible(False)
        axis.tick_params(left=False)
    axes[0].invert_yaxis()
    figure.suptitle(title, x=0.01, ha="left", fontsize=12)
    figure.tight_layout()
    figure.savefig(path, dpi=150)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video")
    parser.add_argument("--kbps", type=int, default=2000)
    parser.add_argument("--api", default="http://localhost:8000")
    options = parser.parse_args()
    results = measure(options.api, options.video, options.kbps)
    docs = Path("docs")
    docs.mkdir(exist_ok=True)
    save_table(results, docs / "codec_wars.md")
    save_chart(results, docs / "codec_wars.png",
               f"{Path(options.video).name} at {options.kbps} kbps")
