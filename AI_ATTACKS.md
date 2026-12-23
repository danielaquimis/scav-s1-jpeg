# AI as attacker (P1 ex 10)

Run by Claude without Docker. Repeat them against the containers and add the commit links.

| Attack | Did it work? | Defence | Commit |
|---|---|---|---|
| `../../etc/passwd` as file name | No | The client's name is never used | |
| `a;rm -rf /.png` as file name | No | FFmpeg gets a list of arguments, no shell | |
| Corrupt image (random text, empty) | No, 400 | ffprobe checks every upload | |
| Truncated PNG (8 bytes) | Partly: rejected, but with a wrong 413 | 0 pixels is now 400 | |
| Image over the size limit | No, 413 | Size counted while saving | |
| 60000x60000 PNG in few bytes | No, rejected | Pixel limit before decoding | |
| HLS playlist renamed to .mp4 that points to a server file | No, 400 | `-format_whitelist` without playlists | |
| Big photo to the mini-JPEG (pure Python, slow) | No, 413 | Limit of 4 megapixels in that endpoint | |
| `*` or `..` as video id | No, 404 | Only 32 hex characters | |
| 100 resize requests at once | No: 100 answers with 200 in 7.8 s | At most 2 FFmpeg processes | |
| More than 10 active video jobs | No, 429 | Queue limit | |
| Calling the worker with `sh` | No, 400 | Only ffmpeg and ffprobe | |

## Weak points not fixed yet (good candidates to find AND fix)
- Uploading many big videos fills the disk: nothing deletes them.
- The upload is written to a temporary file by the framework before our size check, so a huge body still uses disk for a moment.
- A 1-hour video keeps one of the two workers busy for a long time: there is no duration limit.
