# Prompts and agent log

## Session 1: Claude (Opus 5.6), 22 Dec 2026

**Prompt** (with the PDFs of P1, S2 and P2 attached):
> I have posted on y GitHub the S1, I can send you the link, let's start doing the P1 and next S2 and P2. Please indicate line by line wha I have to do and explain the commands.

**What the agent did:** wrote the API, the FFmpeg worker, Dockerfiles, compose, services, tests, GUI, scripts, CI and docs in this repo. It did not write our S1 code or the texts that must be ours.

**What the agent ran:**
- Test suite with FFmpeg 6.1 (no libvmaf) and with FFmpeg 9.0 (with libvmaf). 41 passed, 2 skipped (they waited for our S1 code), 94% coverage.
- The GUI in Chromium: AV1 conversion played, and the HLS player switched from 720p to 360p.
- It used synthetic video, not Big Buck Bunny.

**What it could not run:** the Docker build and `docker compose up` (no Docker there).

**What went wrong on the way:**
- A truncated PNG (only the 8-byte signature) returned 413 "Too many pixels" instead of 400. Cause: ffprobe reports 0x0 and one condition covered both cases. The test found it; fixed in `receive_image` (`app/routers/image.py`).

**S2 ex 7, motion vectors:**
- Used: `-flags2 +export_mvs -export_side_data +venc_params -i in.mp4 -vf codecview=mv=pf+bf+bb:block=1`. It worked first time, checked by looking at a frame: 16x16 grid and arrows.
- Also tried the old recipe `ffmpeg -debug vis_mb_type -i in.mp4 ...`: it fails with "Undefined constant or missing '(' in 'vis_mb_type'". That option no longer exists.

**What we fixed by hand:**
- TODO

## Session 2: Claude (Opus 5.6), same day

**Prompt** (after the agent asked for our S1 repo):
> https://github.com/danielaquimis/scav-s1-jpeg.git

**What the agent did (P1 ex 3 and 4):**
- Split `first_seminar.py` into `services/s1/` (color, dct, dwt, mini_jpeg, ffmpeg_tools, exercises). All our classes, `psnr` and `mini_jpeg` are the same code. Only `run_ffmpeg`, `compare` and one line of `exercise9` changed, because the API container has no FFmpeg.
- `test_first_seminar.py` is now `tests/test_s1.py`. Only the imports and the FFmpeg check changed.
- `/color/rgb-to-yuv`, `/image/resize` and `/jpeg/encode` call our S1 classes. `/battle` uses our `compare` and our S1 finding that `-q:v` reaches 69 with qmin/qmax.
- Moved the S1 README, AI review, screenshots and results to `docs/`.

**How it was verified:**
- 137 tests pass, 79% coverage, twice: with a local FFmpeg and with no FFmpeg in PATH (like the API container).
- The 8 exercises print exactly the same as the original `first_seminar.py`.

**What went wrong on the way:**
- `/battle` gave JPEG2000 about 5% more bytes than JPEG (44904 vs 42546 for a 50 KB target), because JPEG quality moves in big steps. Unfair, and no test caught it. Now JPEG2000 has to fit in the size that JPEG really used.

**What we fixed by hand:**
- TODO

## Session 3
- TODO: keep adding every prompt here
