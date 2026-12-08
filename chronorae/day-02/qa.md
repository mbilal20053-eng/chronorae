# QA report: Day 02

Checked 1 December 2026. Automated results come from `python src/qa.py` (saved in `qa_report.json`).

## Automated checks (final render)

| Check | Result |
|---|---|
| Duration about 50 s (48-52) | PASS: 51.33 s |
| Resolution | PASS: 1080x1920 |
| Frame rate | PASS: 30 fps, 1540 frames |
| Codecs | PASS: H.264 High (yuv420p), AAC 48 kHz stereo |
| Audio and video length | PASS: equal |
| Clipping | PASS: true peak -1.7 dBTP, 0 clipped samples |
| Loudness | PASS: -15.0 LUFS integrated |
| Voice position in the video | PASS: 5 ms offset from the timing source |
| Caption timing against speech | PASS: 22 speech onsets after pauses, mean difference 46 ms, worst 80 ms |
| Captions against script | PASS: 119 of 119 words, same order, no overlapping cards |
| Speaking rate | PASS: 142 words per minute |
| Visual changes | PASS: 24 shots, 1.28-3.06 s, mean 2.14 s |
| Black frames | PASS: none |
| Thumbnails | PASS: 1080x1920 and 1280x720 |
| Title and hashtags | PASS: 26 characters, 3 hashtags |
| Full decode of final.mp4 | PASS: no errors |

## Narration against facts.md

| Line | Narration | Facts |
|---|---|---|
| 01 | 66 million years ago, Tyrannosaurus disappeared. | F1, F2 |
| 02 | What killed the dinosaurs? | Question |
| 03-05 | In Italy, a thin clay layer held about thirty times the usual iridium, a metal far more common in asteroids. | F3, F4, F5 |
| 06-07 | In 1980, Luis and Walter Alvarez's team blamed a giant impact. But where? | F6 |
| 08-09 | In 1991, researchers pointed to Chicxulub, a huge crater buried in Mexico. | F7, F8 |
| 10 | The asteroid was about ten kilometres wide. | F10 |
| 11-12 | Soot, sulphur and dust dimmed the Sun and chilled the planet. | F12 |
| 13-14 | One model suggests photosynthesis stalled for almost two years. Food chains collapsed. | F13, F14 |
| 15 | About three quarters of species vanished. | F15 |
| 16-17 | India's volcanoes were erupting too; their role is still debated. | F16, F17, F19 |
| 18 | Most scientists blame the impact above all. | F18 |
| 19-20 | But some dinosaurs survived. You call them birds. | F20 |
| 21 | Subscribe for more. | Call to action |

On-screen text, the publish description and the pinned comment were checked against F1-F27.

## Accuracy safeguards

- The two-year figure is labelled as one computer model's estimate.
- The role of volcanism is described as debated. "Most scientists" summarises a 2010 review and a reference work, not a survey.
- No crater diameter is shown, because sources disagree.
- Bennu is labelled as an example or a shape, since it is far smaller than the impactor.
- Maps and globes are labelled as showing today's coastlines where the view is global.
- The crater rim is described as a hand trace of the trough in the radar picture.
- The impact painting is labelled as an artist's impression.

## Originality and licences

- Script, graphics, music and thumbnail design were made for this video.
- Every third-party image is public domain, CC0 or CC BY, recorded in `credits.txt`. No share-alike or non-commercial material.
- No other channel's videos, scripts or thumbnails were opened or used.

## Problems found and fixed

1. Several labels sat under the captions; moved above the caption zone.
2. The iridium figure overlapped its subtitle; chart resized.
3. The solid crater trace hid the real trough; changed to a dashed line.
4. Two map views reached past their base maps and stopped the render; bounds corrected.
5. A render ran out of memory; the map and paper texture now use less, and the final render used two workers.
6. The opening counter briefly read "1 million"; it now starts at 40.
7. The vertical thumbnail title covered the asteroid; the painting was moved down and its sky extended.

## Limits (please check by hand)

- The audio was measured, not listened to. Check how the voice says Chicxulub and Alvarez, and whether the music suits you.
- Several sources were read as releases, abstracts or magazine reports, not the papers themselves, and some supporting facts rest on Wikipedia (see facts.md).
- Vertical thumbnail: the sky above the painting is an added extension.
- Small image credits sit low in the frame, where the Shorts interface may cover them. Required attributions are also in the description.
- Preview on a phone before publishing.
