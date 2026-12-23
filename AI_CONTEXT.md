# Context for AI agents

FastAPI service for image and video processing. Python only (the GUI is plain HTML/JS).

## Architecture
- `app/`: HTTP only. Routers validate input, call `services/`, return JSON.
- `services/`: the logic. No FastAPI imports here.
- `services/ffmpeg_client.py`: the ONLY way to run FFmpeg. It sends the command to the `ffmpeg` container (`ffmpeg_worker/server.py`).
- Files are exchanged through the shared `/data` volume, never over HTTP.
- Class chain: `VideoProcessor` -> `CodecConverter` -> `EncodingLadder` -> `HlsPackager`.
- Anything that encodes is a job: return 202 and use `start(...)` in `app/routers/video.py`.
- `services/s1/` is our S1 code, handwritten without AI. Never rewrite it: call it.

## Rules
- H.264 output uses the `H264` constant of `services/video.py` (`X264` only when the pixel format is different).
- Never call `subprocess` in `app/` or `services/` (only `services/s1/ffmpeg_tools.py` does, to work without Docker). The `api` container has no FFmpeg.
- FFmpeg arguments are lists, never one string.
- Never use a file name sent by the client. Use `new_path()` / `new_tmp()`.
- Decoder options (`-flags2 +export_mvs`) go before `-i`.
- When passing ffprobe a user's file, keep `-format_whitelist`.
- PEP8, comments that say *why*.
- Never commit videos.

## Testing
`docker compose run --rm api pytest --cov=app --cov=services`
A new endpoint needs a test that checks the output with ffprobe, not only the status code.
Don't change a test to make it pass without saying so.

## Refactoring
- Behaviour must not change: same endpoints, same FFmpeg arguments, same JSON.
- Don't touch `services/s1/`.
- Run the tests and `radon cc -s` before and after, and report both, also if a number gets worse.
