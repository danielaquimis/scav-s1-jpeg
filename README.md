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
| GET | `/videos/$ID/thumbnail?t=5` | one frame as JPEG |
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

## S2 deliverables

Source: 20 seconds of Big Buck Bunny (1080p, H.264). All the results come from `python3 scripts/s2_results.py bbb_20s.mp4`. Prompts and agent log: [PROMPTS.md](PROMPTS.md), session 4.

### S2 Ex 1: context for the agent
[AI_CONTEXT.md](AI_CONTEXT.md)

The agent that worked on our repo all the time with this file is Claude (see [PROMPTS.md](PROMPTS.md)). For the before/after comparison we used Gemini, in two new chats: the same task (the thumbnail endpoint of ex 10) with and without `AI_CONTEXT.md`.

| | Without context | With context |
|---|---|---|
| Where it saves the temporary image | `tempfile`: the private `/tmp` of the API | `new_path()`: the shared `/data` volume |
| FFmpeg in another container, separate `/tmp` | 2 of 7 tests fail (502) | 7 of 7 |
| Our current configuration | 7 of 7, by luck | 7 of 7 |
| End of the video | Error 500 | Error 500 |

**What changes:** without the file, Gemini did not know that FFmpeg runs in another container, so it saved the image in a folder that FFmpeg cannot see. It only works now because in P1 ex 9 we set `TMPDIR=/data`. With the file it used `new_path()`, as our rules say. The context did not fix everything: both versions fail at the last moment of the video.

The separate `/tmp` was tested by the AI agent, with FFmpeg isolated from the API.

### S2 Ex 2: resolution
`POST /videos/{id}/resize?height=480`. From 1920x1080 to 854x480: [info of the result](docs/s2/ex2_resize.json)

### S2 Ex 3: chroma subsampling
`POST /videos/{id}/chroma` and `/chroma/compare`

| Chroma | Raw, 20 s (MB) | H.264, CRF 23 (MB) |
|---|---|---|
| 4:4:4 | 2986 | 6.38 |
| 4:2:2 | 1991 | 7.28 |
| 4:2:0 | 1493 | 6.73 |

Raw sizes are calculated (width x height x 3, 2 or 1.5 bytes x 480 frames). Without compression 4:2:0 is half of 4:4:4, but in H.264 the 4:4:4 file is the smallest. There are two reasons:
- The original video is already 4:2:0. Converting it to 4:4:4 adds pixels but no new color detail, so they are cheap to compress.
- x264 compresses the chroma of 4:4:4 more: it sets `chroma_qp_offset=6` by itself (0 in the other two). Same CRF does not mean same chroma quality.

### S2 Ex 4: video info
`GET /videos/{id}/info`: [example answer](docs/s2/ex4_info.json)

### S2 Ex 5 and 6: the container and the track counter
`POST /videos/{id}/container` and `GET /videos/{id}/tracks`. One MP4 with 4 tracks: H.264, AAC mono, MP3 stereo at 96 kbps and AC3.
- [ffprobe output](docs/s2/ex5_ffprobe.txt)
- [Answer of the track counter](docs/s2/ex6_tracks.json)

### S2 Ex 7: macroblocks and motion vectors
`POST /videos/{id}/motion-vectors`

![motion vectors](docs/s2/ex7_motion_vectors.png)

- **First filter the AI gave us:** `codecview=mv=pf+bf+bb:block=1`
- **What was wrong:** it worked with the AI's test videos and crashed with Big Buck Bunny in Docker (exit code 139, segmentation fault). We tried four variants: it only crashed when drawing the grid. 1080 is not a multiple of 16, so the last row of macroblocks ends 8 pixels below the image, and the filter most likely draws outside its memory.
- **Fix:** add the missing lines with `pad`, draw, and cut them with `crop`.

### S2 Ex 8: YUV histogram
`POST /videos/{id}/histogram`. From top to bottom: Y, U, V.

![histogram](docs/s2/ex8_histogram.png)

### S2 Ex 9: GOP explorer
`GET /videos/{id}/gop` and `POST /videos/{id}/gop/encode?g=12&bf=2`. [Full JSON](docs/s2/ex9_gop.json)

| g | bf | Size (MB) | I | P | B | First frames |
|---|---|---|---|---|---|---|
| 12 | 2 | 11.25 | 40 x 152.4 KB | 160 x 21.8 KB | 280 x 5.9 KB | `IBBPBBPBBPBPIBBP` |
| 250 | 0 | 7.72 | 2 x 121.8 KB | 478 x 15.6 KB | - | `IPPPPPPPPPPPPPPP` |
| 1 | 0 | 33.29 | 480 x 69.4 KB | - | - | `IIIIIIIIIIIIIIII` |

In order to have more space, we just save what have changed, in this case the ear of the bunny move while the grass, trees or cloud remain unmoved or minimum changed happened, P and B represent what have changed while I is the total image. So we only save what has changed, but it has a catch, if we jump to another frame we need information of previous  I , needs to recollect the info of frame so it does the appropriate changes. Where g=1 weights 33 MB while g=250 weights 7.7 MB.

### S2 Ex 10: prompt battle
Gemini against Claude, both in a new chat, with the same prompt and the same files (`AI_CONTEXT.md`, `app/routers/video.py`, `services/video.py`). The task: `GET /videos/{id}/thumbnail?t=SECONDS`, which returns one frame as a JPEG. We used the first answer of each one without changes.

| | Gemini | Claude |
|---|---|---|
| Does it work? | Yes | Yes |
| The same 7 tests, written before | 7 of 7 | 7 of 7 |
| Hard cases, added after seeing the codes | 4 of 7 fail | 0 of 7 fail |
| Lines of code | 18 | 37 |
| PEP8 | 1 line too long | OK |
| Fixed by hand | Nothing | Nothing |

- **Hard cases:** t = 2.95, 2.97, 2.99, 3.0 (in a 3 second video), 0.00001, nan and inf. Gemini gives an error 500 or 502 with 2.97, 2.99, 3.0 and 0.00001: no frame starts so close to the end, FFmpeg writes nothing and the code did not expect it.
- **Not completely fair:** Claude ran and tested its code before answering. As far as we could see, Gemini did not.

**Our verdict:** we keep Claude's. Its results are more reliable. It has many more lines, but they are there to cover the hard cases. Gemini's code is simpler but less reliable.

The endpoint is in the project, with its tests in `tests/test_thumbnail.py`.

## P2 deliverables

### Ex 1: context for the agent
We added rules about refactoring to [AI_CONTEXT.md](AI_CONTEXT.md) and gave the agent the task of ex 8. Log: [PROMPTS.md](PROMPTS.md), session 5.

### Ex 2: conversion to VP8, VP9, H.265 and AV1
`POST /videos/{id}/convert?codec=av1&kbps=2000`. We did not have to fix any code by hand.

### Ex 3: Codec Wars
`python3 scripts/codec_wars.py bbb_20s.mp4`

Measured on a 2-core cloud machine, not on our computer. Table: [docs/codec_wars.md](docs/codec_wars.md)

![codec wars](docs/codec_wars.png)

#### Bitrates and making a fair comparison
Keep in mind that these totals are actual measurements, while the video-only estimates assume the audio sits around 128 kbps. When comparing codecs, a clear winner is one that scores higher quality using fewer bits. By that rule, AV1 beats both VP8 (93.07 VMAF at 2,065 kbps vs. 77.39 at 2,318 kbps) and VP9 (81.21 at 2,759 kbps), and H.265 also beats VP9 (94.89 at 2,607 kbps).
H.265 also undoubtedly beats VP8. It did use 12% more bits, so it’s not a fair fight, but a difference in quality of 17.5 is difficult to attribute to bitrate alone.
The other two comparisons are a toss-up. H.265 scored 1.8 points more than AV1 but required 26% more bits. VP9, however, scored 3.8 points more but required 19% more bits compared to VP8. Remember, this is all from a single 20-second clip, at one target bitrate, and with an average VMAF.

#### Encoding speed
All four tests were single-pass, average-bitrate encodes run on a 2-core machine:
- AV1 (SVT, -preset 8): 16.6 s
- VP8 (-deadline good -cpu-used 4): 22.7 s
- H.265 (-preset medium): 51.4 s
- VP9 (-deadline good -cpu-used 4 -row-mt 1): 57.9 s

The presets don't have the same meaning for each encoder, so this is a comparison of different preset settings. If you drop AV1 to preset 4, it will be much slower and may even come in last. The x265 preset would have a significant effect on H.265. Running this on a multi-core machine might change the rankings.

#### What AV1 costs you besides time
- Reach: On Apple devices, Safari needs to be version 17 or later with a hardware decoder, so older Apple devices such as older phones and Macs are left out.
- Battery and playback: Many budget and mid-range phones lack AV1 hardware support. Forcing them to decode in software drains the battery faster and can cause lower-end phones to drop frames.
- Duplication. You still need to keep H.264 as a back-up. You are paying for both versions of the video.
- Engineering work: The HlsPackager will likely need an update so it can produce fMP4 segments instead of.ts.

#### When it actually pays off
AV1 starts making sense when the bandwidth you save across all your views outweighs the extra encoding, storage, and engineering costs. That usually happens with a popular video library watched primarily on newer devices with AV1 hardware. On the flip side, it's probably not worth the hassle if your videos don't get many views, your audience is on older gear, or you need files processed quickly on modest hardware.
If you save 30% on a 4,500 kbps stream and you have delivery costs of $0.02 per GB, you would save about $0.012 per viewer-hour. In this case, it would cost you $122 for every 10,000 hours or $12150 for a million hours.
In any case, I think that it is a good idea to encode with H.264 and AV1 at different bitrates to see how many bits each encoder needs to hit the same VMAF score.

### Ex 4: encoding ladder
`POST /videos/{id}/ladder`

| Rung | Video kbps | Audio kbps | Bits per pixel (24 fps) |
|---|---|---|---|
| 1920x1080 | 4500 | 128 | 0.090 |
| 1280x720 | 2500 | 128 | 0.113 |
| 854x480 | 1200 | 96 | 0.122 |
| 640x360 | 700 | 64 | 0.127 |

- Smaller pictures get more bits per pixel: they have more detail in each pixel and fewer similar neighbours, so they are harder to compress.
- Each step is about 1.7 to 2.1 times the next one, so changing rung is a real change of bandwidth without big gaps.
- `maxrate` is 1.1 times the target and `bufsize` 2 times, so there are no large peaks that stall the player.
- A key frame every 2 s at the same instant in all rungs, so the player can switch between them.
- We never upscale: rungs above the source are skipped.
- These are fixed values for H.264. We did not tune them for each video.

### Ex 5 and 6: HLS stream and demo
`POST /videos/{id}/stream`, then play it in http://localhost:8000

The player switching between 360p, 480p, 720p and 1080p with Big Buck Bunny. This is an automated recording made by the AI agent in a headless browser outside Docker, not a capture of our screen.

![player changing quality](docs/p2/ex5_player.gif)

### Ex 7: issue, agent pull request, review by a second AI
- **Issue**, written by us: [#1 Limit the length of uploaded videos](https://github.com/danielaquimis/scav-s1-jpeg/issues/1)
- **Pull request**, code by an AI agent (Claude): [#2](https://github.com/danielaquimis/scav-s1-jpeg/pull/2). The agent had no write access to GitHub, so we pushed its branch and opened the pull request.
- **Review**, by a second AI (CodeRabbit), in the same pull request. We had to ask for it with `@coderabbitai review`: it is not automatic in repositories with fewer than 10 stars.

| What CodeRabbit found | Was it true? | Fix |
|---|---|---|
| The new tests left two small videos in the shared volume | Yes, minor | They are deleted |
| A video could say a false length and skip the limit. CodeRabbit could not check it | Yes. The agent made a video of 605 seconds that says "1 second": it was accepted and FFmpeg processed all of it | The API also looks for real packets after minute 10. Test: `test_false_length` |

**Our decision: merge, but only after the review and its fixes.** We would probably have trusted the first version, because it did what the issue asked and its tests passed. That is why it is important to review the code or to ask for another review.

### Ex 8: refactor
Task: make the two most complex methods of `services/video.py` simpler and remove the repeated H.264 options, without changing what they do.

| | Before | After |
|---|---|---|
| `VideoProcessor.gop` complexity | B (8) | A (4) |
| `VideoProcessor.info` complexity | B (7) | A (5) |
| Average complexity | 2.31 | 2.29 |
| Maintainability index of `video.py` | 52.5 | 51.7 |
| Lines of Python (cloc) | 1938 | 1943 |
| Tests | 151 passed, 1 skipped | 151 passed, 1 skipped |
| Coverage | 79% | 79% |

The two methods are simpler, but the file is a bit longer and its maintainability index is slightly lower. Full output: [before](docs/p2/ex8_before.txt), [after](docs/p2/ex8_after.txt), [diff stat](docs/p2/ex8_diffstat.txt). Measured by the agent outside Docker.

### Ex 9: evaluation of the AI
[AI_EVALUATION.md](AI_EVALUATION.md)

### Ex 10: video and reflection
[Watch our video](https://youtu.be/bnwow-y4PY8)





across the 4 practices, what would you use AI for in a real job, and what not?
All the 4 practices. Eventhough it failed in these (list made by the AI agent):
* Motion vectors: it worked with its own test videos and crashed with the real one. 
* A useless test: it passed even with the protection removed.
* Fixing that test: its first fix broke 17 others.
* Gemini without context: it saved a file where FFmpeg might not see it.
* The refactor: two methods got simpler, but the file ended up slightly longer.

They are relatively small fixes that the human eye can catch and easily fixed or apply revisions by other AI. Compared with the amount of time it saved doing code or explaining it, it deserves more room in the area. Still demonstrates humans are needed in order to fix and understand this errors. This is not a unique behavior, it happens also in other tech industries where engineers are becoming testers or do the papers of agents. Providing context was the lesson we took for this practices, where Gemini failed compared to Claude where it had the clear explanations and also the material from class.


