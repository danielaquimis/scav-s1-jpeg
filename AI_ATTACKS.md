# AI as attacker (P1 ex 10)

We asked an AI (Claude) for ways to break our API and tried them against the Docker containers. Most of them are automated in `tests/test_attacks.py` and `tests/test_cleanup.py`.

## Best attack: filling the disk
**Did it work?** Yes. Every uploaded video and every result stayed in `/data` forever, so uploading many videos would fill the disk.

**Fix:** when the storage passes 5 GB, the API deletes first the videos that are both big and old. It never deletes while a job is running. The test `test_attack_fill_the_disk` fails without the fix and passes with it.

**Commit:** https://github.com/danielaquimis/scav-s1-jpeg/commit/8d0e28f

## All the attacks

| Attack | Did it work? | Defence |
|---|---|---|
| Fill the disk with videos | **Yes, fixed** | Storage limit, see above |
| Truncated PNG (8 bytes) | **Partly, fixed**: rejected, but with a wrong error (413) | An image with 0 pixels is now a 400 |
| 100 requests at once | No: 100 answers with code 200 | At most 2 FFmpeg processes, the rest wait |
| `../../etc/passwd` as file name | No | The client's file name is never used |
| `a;rm -rf /.png` as file name | No | FFmpeg gets a list of arguments, no shell |
| Corrupt or empty image | No, 400 | ffprobe checks every upload |
| Image over the size limit | No, 413 | Size counted while saving (tested with a lower limit) |
| 60000x60000 PNG in a few bytes | No, rejected | Pixel limit before decoding |
| Big photo to the mini-JPEG (slow, pure Python) | No, 413 | Limit of 4 megapixels (tested with a lower limit) |
| Playlist renamed to .mp4 that reads a server file | No, 400 | Playlists are not accepted |
| `*` or `..` as video id | No, 404 | Only our own ids are accepted |
| Too many video jobs | No, 429 | Queue limit (tested with a lower limit) |
| Asking the FFmpeg worker to run `sh` | No, 400 | Only ffmpeg and ffprobe |

## Not fixed
- There is no limit on the length of a video, a very long one keeps one of the two workers busy.