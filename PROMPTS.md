# Prompts and agent log

## Session 1: Claude (Opus 5.6)

**Prompt** (with the PDFs of P1, S2 and P2 attached):
> With the following pdf's explain to me P1 and then S2 and P2, I can send you my github link of S1 since we need it for P1.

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
- Nothing in this session.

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
- Nothing in this session.

## Session 3: Claude (Opus 5.6), same day, on our own computer

We ran everything in Docker on a MacBook Air M1, with the AI guiding us step by step. We wrote mostly in Spanish. We sent it screenshots and terminal output, and these are the prompts that decided something.

**Ex 5.** The AI asked us questions and corrected our mistakes (we thought that the shared folder was in the cloud and that the API converted the files). The paragraph is ours.

**Ex 9.** The AI explained each suggestion, we decided, and it worded the reasons for the table:
> no, si cualquiera usarla ponerle un login no tiene sentido

> No, es essential para indicar si esta running los test

> si, quitar peso es importante, si eso borraría primero los que pesan mas y son mas antiguos

> lo rechazaría por los problemas que pueda dar al ser mas pequeña

> lo aceptaría, por la seguridad del código

> no, es mejor hacerlo dinamico , se acepta las versiones exactas pero seria doble trabajo

- We first rejected pinning the versions with a wrong reason (we thought Docker would install the newest one anyway). We changed our mind when we understood it.

**Ex 10.** Deleting first the videos that are big and old was our idea. The AI wrote the code (`app/cleanup.py`) and its tests.

**Ex 7.** The AI broke the code on purpose to find tests that did not notice. Its first fix of `test_bad_video_id` was wrong too: it made 17 other tests fail, because the disk test deleted the video they shared. It corrected it before giving it to us.

**How we verified it:**
- Tests in Docker after every change: 137, then 142, and 141 at the end (one useless case removed).
- We repeated the ex 7 experiment ourselves: 2 tests fail without the id check and all pass with it.
- 100 requests at once: 100 answers with code 200.
- The endpoints by hand in `/docs` (screenshots in the README).

**What we fixed by hand:**
- No code. We decided on the review, ran everything and wrote the ex 5 paragraph.

## Session 4 (S2): Claude (Opus 5.6)

The S2 endpoints were written in session 1. Here we ran them with Big Buck Bunny.

**What the agent did:** wrote `scripts/s2_results.py`, which runs exercises 2 to 9 and saves the evidence, explained the results and wrote the S2 part of the README.

**What went wrong (ex 7):** the script stopped at the motion vectors. We sent the error to the AI:
> Ex 7 motion vectors failed: timecode : 00:00:00:00 | Stream mapping: | ...

The message did not say why. The AI gave us a command that tried four variants of the filter:

| Filter | Exit code |
|---|---|
| `codecview=mv=pf+bf+bb:block=1` | 139 |
| the same between `pad` and `crop` | 0 |
| only vectors | 0 |
| only blocks | 139 |

With that it fixed the filter, added `test_motion_vectors_partial_macroblock` and made the API say when FFmpeg crashes.

**Ex 9:** the AI asked us questions until we understood the I, P and B frames, and told us what was wrong in our draft. The paragraph is ours.

**How we verified it:** 142 tests pass in Docker, and we looked at the images of ex 7 and 8 one by one.

**Ex 10:** prompt for Gemini and Claude (the comparison is in the README):
> Add an endpoint to this FastAPI project: GET /videos/{video_id}/thumbnail?t=SECONDS
>
> - It returns one frame of the video as a JPEG image, with the same size as the video.
> - t is optional and its default is 0.
> - If t is negative, or it is after the end of the video, it returns 422.
> - If the video does not exist, it returns 404.
> - It must not leave any file in /data.
>
> Follow the rules in AI_CONTEXT.md. Give me only the new code: the method for VideoProcessor in services/video.py, the route for app/routers/video.py, and any new import.

The prompt, the tests and the table were written by the AI agent of session 4 (also Claude), which ran both codes. The verdict is ours.

**Ex 1:** the same prompt of ex 10 in a new Gemini chat, without `AI_CONTEXT.md` and without the sentence that mentions it.

## Session 5 (P2): Claude (Sonnet 5.6)

**Prompt** (with a link to our earlier chat):
> doP2

**What the agent did:** added refactoring rules to `AI_CONTEXT.md`, refactored `services/video.py` (ex 8), measured before and after, and drafted the README P2 section (with the ex 4 justification) and `AI_EVALUATION.md`. It left the texts that must be ours as TODO.

**How it was verified:** 151 tests pass and 1 is skipped, before and after, outside Docker. It did not run Codec Wars with Big Buck Bunny.

Later in session 5 the agent ran Codec Wars with Big Buck Bunny on its own 2-core cloud machine (`docs/codec_wars.md`, `docs/codec_wars.png`) and made the ex 5 recording (`docs/p2/ex5_player.gif`).

## Session 6 (P2 ex 7): Claude (Opus 5.6), 23 Dec 2026

**Input:** the text of [issue #1](https://github.com/danielaquimis/scav-s1-jpeg/issues/1), written by us. The idea of the feature was the agent's: it was in the "Not fixed" list of `AI_ATTACKS.md`.

**What the agent did:** wrote the code and the tests, checked the two findings of CodeRabbit with FFmpeg, and fixed both.

**Our decision** (the text in the README is a translation):
> Si pero con doble revision es necesaria, seguramente me hubiera fiado por eso es importante revisarlo o hacer mandar otra revision.
