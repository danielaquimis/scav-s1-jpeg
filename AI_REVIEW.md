# AI review of the infrastructure (P1 ex 9)

Reviewer: Claude (Opus 5.6). The decision and the reason are ours.

| # | Suggestion | Accepted / rejected | Why |
|---|---|---|---|
| 1 | Use `python:3.12-alpine` for the API too: smaller image | | |
| 2 | Move pytest to a separate build stage: it is not needed in production, but `docker compose run api pytest` needs it | Rejected | We need pytest inside the image to run the tests in Docker, as exercise 7 asks. |
| 3 | Pin exact versions in `requirements.txt`: today two builds can differ | | |
| 4 | Pin base images by digest | | |
| 5 | Add `mem_limit` and `cpus` to the ffmpeg service: one 4K encode can take the whole machine | | |
| 6 | Delete old files of `/data` automatically: videos are never deleted now | | |
| 7 | Make the root file system `read_only: true` in both containers | | |
| 8 | Add a login or API key: anyone who reaches port 8000 can use it | Rejected | It is a class project that runs on our own computer, not on the internet, and it stores no personal data. We would add it before publishing it. |

Already in place: not root, requirements layer cached before the code, `.dockerignore`, no secrets, worker port not published.

## Image size (`docker images`)

| Image | Before | After |
|---|---|---|
| api | | |
| ffmpeg | | |
