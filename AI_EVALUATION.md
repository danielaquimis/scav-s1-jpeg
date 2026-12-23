# Evaluation of the AI (P2 ex 9)

Real cases from this project. Details in [PROMPTS.md](PROMPTS.md).

| Case | What the AI did | How it was found | Result |
|---|---|---|---|
| Truncated PNG | Returned 413 "Too many pixels" instead of 400 | A test | Fixed |
| `/battle` | Gave JPEG2000 about 5% more bytes than JPEG, an unfair comparison. No test noticed | The agent comparing the sizes | Fixed |
| Motion vectors | The filter worked with test videos and crashed with Big Buck Bunny (1080 is not a multiple of 16) | Running it with the real video in Docker | Fixed with `pad` and `crop`, test added |
| `test_bad_video_id` | The test passed even without the id check | Breaking the code on purpose | Test rewritten |
| Fix of that test | The first fix made 17 other tests fail | Running the whole suite | Corrected |
| Thumbnail without context (Gemini) | Saved the image in a folder FFmpeg cannot see in a stricter setup | Comparing with and without `AI_CONTEXT.md` | Not used |
| Thumbnail at the end of the video (Gemini) | Error 500 or 502 | Hard cases written after reading the code | We kept Claude's version |
| Limit of the video length (PR #2) | Trusted the length written in the file, so a long video that says "1 second" was accepted | Review by a second AI, then checked with a real file | Fixed, test added |

What these cases have in common: the first tests passed or did not look at the problem. The errors appeared with real data, a different setup or unusual values.
