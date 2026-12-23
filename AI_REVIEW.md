# AI review of the infrastructure (P1 ex 9)

Reviewer: Claude (Opus 5.6). The decision and the reason are ours.

| # | Suggestion | Accepted / rejected | Why |
|---|---|---|---|
| 1 | Use `python:3.12-alpine` for the API too: smaller image | Rejected | Alpine uses musl instead of glibc, which can give problems with numpy and scipy. We estimated it would save about 100 MB of 598 MB, and we prefer a stable image. We did not test it. |
| 2 | Move pytest to a separate build stage: it is not needed in production, but `docker compose run api pytest` needs it | Rejected | We need pytest inside the image to run the tests in Docker, as exercise 7 asks. |
| 3 | Pin exact versions in `requirements.txt`: today two builds can differ | Accepted | If a library changes in two months, the project could fail without us touching anything. The tests already warn that using `httpx` this way is deprecated. |
| 4 | Pin base images by digest | Rejected | We already pin the libraries. With `python:3.12-slim` we keep Python 3.12 and still receive security fixes. A digest would have to be updated by hand every time. |
| 5 | Add `mem_limit` and `cpus` to the ffmpeg service: one 4K encode can take the whole machine | Partly accepted | We limit the RAM to 3 GB so FFmpeg cannot block the computer. We do not limit the CPU: it would slow down the encoding times, and it fails on computers with fewer cores. |
| 6 | Delete old files of `/data` automatically: videos are never deleted now | Accepted | Videos are heavy and would fill the disk. When storage passes 5 GB we delete first the ones that are both big and old. |
| 7 | Make the root file system `read_only: true` in both containers | Accepted | If someone gets into a container, they cannot change our code or install anything. Only `/data` is writable, so temporary files go there. |
| 8 | Add a login or API key: anyone who reaches port 8000 can use it | Rejected | It is a class project that runs on our own computer, not on the internet, and it stores no personal data. We would add it before publishing it. |

Already in place: not root, requirements layer cached before the code, `.dockerignore`, no secrets, worker port not published.


## Image size (`docker images`)

| Image | Before | After |
|---|---|---|
| api | 598 MB | 598 MB |
| ffmpeg | 388 MB | 388 MB |

We rejected Alpine, the one that would have made the API image smaller. 