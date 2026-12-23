# Monster API

Image and video processing behind an API: our handwritten JPEG from S1 ([docs/S1.md](docs/S1.md)) as a service (P1), MPEG-4 lab (S2), transcoding and adaptive streaming (P2).

## Run it
You need Docker.
```bash
docker compose up --build
```
- Web interface: http://localhost:8000
- API docs: http://localhost:8000/docs

Tests:
```bash
docker compose run --rm api pytest --cov=app --cov=services --cov-report=term
```

## Architecture
```mermaid
flowchart LR
  client["Client: GUI, curl, /docs"] -->|HTTP :8000| api
  subgraph compose["docker-compose network"]
    api["api container<br/>FastAPI + jobs in threads"] -->|"POST /run (command only)"| worker["ffmpeg container<br/>small HTTP server + FFmpeg"]
    api <-->|files| data[("shared volume /data")]
    worker <-->|files| data
  end
```

## Code structure
- `app/`: the API (routes, validation, jobs)
- `services/`: the logic. `services/s1/` is our S1 code split into modules
- `ffmpeg_worker/`: the FFmpeg container
- `tests/`: `test_s1.py` has the S1 tests

## Images (P1)
```bash
curl localhost:8000/health
curl -X POST localhost:8000/color/rgb-to-yuv -H "Content-Type: application/json" -d '{"r":255,"g":0,"b":0}'
curl -F file=@photo.png -F factor=2 -F algorithm=lanczos localhost:8000/image/resize -o small.png
curl -F file=@photo.png -F mode=4:2:0 localhost:8000/image/chroma -o chroma.jpg
curl -F file=@photo.png -F quality=50 localhost:8000/jpeg/encode
curl -F file=@photo.png -F target_kb=50 localhost:8000/battle
```

## Videos (S2 and P2)
Download Big Buck Bunny from https://peach.blender.org/download/ and cut 20 seconds with audio (it doesn't need FFmpeg on your computer):
```bash
docker compose run --rm -T -v "$PWD:/work" --entrypoint ffmpeg ffmpeg -ss 60 -i /work/bbb.mov -t 20 -map 0:v:0 -map 0:a:0 -ac 2 -c:v libx264 -crf 16 -pix_fmt yuv420p -c:a aac -movflags frag_keyframe+empty_moov -f mp4 - > bbb_20s.mp4
```
If that gives you trouble, use FFmpeg on your computer with the same options.

Upload it and keep the `video_id`:
```bash
curl -F file=@bbb_20s.mp4 localhost:8000/videos
ID=paste_the_video_id
```

| Method | URL | What it does |
|---|---|---|
| GET | `/videos/$ID/info` | codec, profile, bitrate, fps... |
| GET | `/videos/$ID/tracks` | tracks with type and codec |
| GET | `/videos/$ID/gop` | I/P/B sequence and frame sizes |
| GET | `/videos/$ID/file` | download |
| POST | `/videos/$ID/resize?height=480` | resolution |
| POST | `/videos/$ID/chroma?mode=4:2:2` | chroma subsampling |
| POST | `/videos/$ID/chroma/compare` | size of 4:4:4, 4:2:2, 4:2:0 |
| POST | `/videos/$ID/container` | 20 s + AAC mono + MP3 stereo + AC3 |
| POST | `/videos/$ID/motion-vectors` | macroblocks and motion vectors |
| POST | `/videos/$ID/histogram` | YUV histogram |
| POST | `/videos/$ID/gop/encode?g=12&bf=2` | encode with your GOP |
| POST | `/videos/$ID/convert?codec=av1&kbps=2000` | vp8, vp9, h265, av1 |
| POST | `/videos/$ID/codec-wars?kbps=2000` | time, size, VMAF |
| POST | `/videos/$ID/ladder` | 1080p to 360p |
| POST | `/videos/$ID/stream` | ladder as HLS |

The POST ones return a `job_id`. Ask for the result with `curl localhost:8000/jobs/JOB_ID`.

Codec Wars table and chart: `python scripts/codec_wars.py bbb_20s.mp4`

## Credits
`app/static/hls.light.min.js` is [hls.js](https://github.com/video-dev/hls.js) (Apache 2.0).
## P1 deliverables

### Ex 1: API running in the container
![docs](docs/ex1_docs.png)

### Ex 2: FFmpeg container
[Output of ffmpeg -version](docs/ex2_ffmpeg_version.txt)

### Ex 4: the four endpoints
![color](docs/ex4_color.png)
![resize](docs/ex4_resize.png)
![chroma](docs/ex4_chroma.png)
![jpeg](docs/ex4_jpeg.png)

### Ex 5: why the containers talk this way
Without shared folder we would have to send heavy files of MB and FFmpeg return it with other result. It is easier and compact to share a folder where two devices can reach, API is only in charge to receive the request from the user and send FFmpeg what to do. FFmpeg does it and HTTP communicates if it went well or failed. If two containers where in different computers and different locations then both containers cannot see the same folder, else they would have to run on a same computer, unless there's a network storage.
### Ex 6: battle
![battle](docs/ex6_battle.png)

### Ex 7: tests and coverage
![coverage](docs/ex7_coverage.png)

**An AI test that was wrong:** `test_bad_video_id` in `tests/test_attacks.py`. It asks for a video with the id `*` and expects a 404, to prove that nobody can reach videos with a wildcard.

- **Problem:** we removed the id check from `app/deps.py` on purpose and the test still passed. No video had been uploaded at that point, so `*` found nothing and the answer was 404 anyway. The `..` case never reached our code either: the client turns `/videos/../info` into `/info`.
- **Fix:** the test now uploads a video first, and we replaced the `..` cases with `[0-9a-f]*`. Without the id check it fails, and with it, it passes.
- We found it with AI help (Claude), by breaking the code on purpose to see which tests did not notice.

### Ex 3, 8, 9 and 10
- Ex 3: our S1 code is in `services/s1/` and its tests in `tests/test_s1.py`. They are part of the run above.
- Ex 8: this README, with the architecture diagram
- Ex 9: [AI_REVIEW.md](AI_REVIEW.md)
- Ex 10: [AI_ATTACKS.md](AI_ATTACKS.md)
- Prompts: [PROMPTS.md](PROMPTS.md)
