# What is left, exercise by exercise

"Ready" = code done and tested without Docker.

## P1
- [ ] 1. Ready. Screenshot of `/docs` running from the container
- [ ] 2. Ready. `docker build -t my-ffmpeg ffmpeg_worker && docker run --rm my-ffmpeg ffmpeg -version`, save the output
- [ ] 3. Ready. Screenshot of the tests; read `services/s1/` and check you agree with the split
- [ ] 4. Ready. Screenshot of the 4 endpoints in `/docs`
- [ ] 5. Ready. **Write the paragraph yourselves, no AI**: why shared volume + small HTTP server
- [ ] 6. Ready. Complete PROMPTS.md
- [ ] 7. Coverage screenshot + one AI test that was wrong (a real one: read them critically and find it)
- [ ] 8. Read the README and check the diagram
- [ ] 9. Decide each row of AI_REVIEW.md, measure image size before/after
- [ ] 10. Repeat the attacks on Docker, fix a weak point, link the commit

## S2
- [ ] 1. Same task with and without AI_CONTEXT.md, compare
- [ ] 2. Ready
- [ ] 3. Ready. Run `chroma/compare` with BBB, save the sizes
- [ ] 4. Ready. Save an example JSON
- [ ] 5. Ready. Run it with BBB, save the ffprobe / tracks output
- [ ] 6. Ready
- [ ] 7. Ready. Make the video with BBB. **Ask an AI for the command yourselves** and note its first answer and what was wrong
- [ ] 8. Ready. Screenshot
- [ ] 9. Ready. Try g=12 bf=2, g=250 bf=0, g=1 bf=0. **Write the paragraph yourselves, no AI**
- [ ] 10. One endpoint with 2 AIs, comparison table

## P2
- [ ] 1. Improve AI_CONTEXT.md, give the agent a task, save the log
- [ ] 2. Ready. Note what you had to fix
- [ ] 3. Ready. `python scripts/codec_wars.py bbb_20s.mp4`. **Write the analysis yourselves, no AI**
- [ ] 4. Ready. Justify the bitrates (`LADDER` in `services/transcoding.py`)
- [ ] 5. Ready. Record the player while you change the quality
- [ ] 6. Ready. Demo
- [ ] 7. Issue -> agent PR -> second AI reviews -> you decide
- [ ] 8. cloc, coverage and radon before; refactor; the same after; `git diff --stat`
- [ ] 9. AI_EVALUATION.md with real cases (start from PROMPTS.md)
- [ ] 10. 3-minute video + **one page written by you, no AI**
