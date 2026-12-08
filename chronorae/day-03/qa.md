# QA report: Day 03

Checked 3 December 2026. Automated results come from `python src/qa.py` (saved in `qa_report.json`).

## Automated checks (final render)

| Check | Result |
|---|---|
| Duration about 50 s (48-52) | PASS: 50.77 s |
| Resolution / frame rate | PASS: 1080x1920, 30 fps, 1523 frames |
| Codecs | PASS: H.264 High yuv420p, AAC 48 kHz stereo |
| Audio and video length | PASS: equal |
| Clipping | PASS: true peak -1.6 dBTP, 0 clipped samples |
| Loudness | PASS: -15.0 LUFS |
| Voice position | PASS: 5 ms offset |
| Word timings vs speech onsets after pauses | FAIL by a small margin: mean 95 ms, worst 154 ms (limit 150 ms). Likely the silence detector reacting late to the slowed voice's soft word starts; captions use Azure word boundaries. Check by eye on a phone. |
| Captions against script | PASS: 94 of 94 words, no overlaps |
| Speaking rate | PASS: 113 wpm (calm documentary pace, slower than Day 02's 142) |
| Visual changes | PASS: 20 shots, 2.06-3.25 s, mean 2.54 s |
| Black frames | PASS: none |
| Thumbnails | PASS: 1080x1920 and 1280x720 |
| Title and hashtags | PASS: 22 characters, 3 hashtags |
| Full decode of final.mp4 | PASS: no errors |

## Techniques applied (research-first rule)

Studied general short-form documentary practice (not any one channel's content): answer-first hook in the first 3 s (bus comparison), word-by-word large captions, a visual change every 2 to 3 s (reframed punch-in cuts inside longer scenes), measuring bars that grow on screen, one number per shot, a counter-intuitive honesty beat (no skeleton), and a loop-style ending (teeth remain, then subscribe). Nothing was copied.

## Accuracy safeguards

- Sizes are shown as ranges (15-18 m; estimates 14 to 20+ m) and labelled as estimates.
- The 60-tonne figure is labelled as one 3D model's estimate.
- Body shape is shown as a question ("Slender? Bulkier?"), not a finding.
- The 2025 longer-body claim is kept out of the narration and mentioned only in the description with a caveat.
- Hologram shot is labelled "illustration, teeth and bones enlarged".
- The great white comparison (about 5.5 m) and the school bus length (about 11 m) are general figures: check them against a source you trust.

## Originality and licences

All visuals are original 3D models and graphics generated in code; the music is synthesised. No third-party images, footage or music. See `credits.txt`.

## Limits (please check by hand)

- I viewed sampled frames and the thumbnails, not the video played back with sound. Listen for how the voice says "Megalodon" and "vertebrae", and whether the music suits you.
- The shark is a simplified model: snout and mouth are plain, teeth are not shown on it, and it looks more like a generic shark than a detailed reconstruction.
- Zoomed punch-in cuts are upscaled and slightly soft.
- Sampled frames during cross-dissolves show two shots overlapping for about 0.24 s; this is intentional.
- Sources were read as articles and releases, not the full papers (see facts.md).
- Preview on a phone before publishing.
