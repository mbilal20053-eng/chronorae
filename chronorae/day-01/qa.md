# QA report: Day 01

Checked 30 November 2026. Automated results come from `python src/qa.py` (saved in `qa_report.json`).

## Automated checks (final render)

| Check | Result |
|---|---|
| Duration 50-58 s | PASS: 55.43 s |
| Resolution | PASS: 1080x1920 |
| Frame rate | PASS: 30 fps, 1663 frames |
| Codecs | PASS: H.264 High (yuv420p), AAC 48 kHz stereo |
| Audio and video length | PASS: equal |
| Clipping | PASS: true peak -1.7 dBTP, 0 clipped samples |
| Loudness | PASS: -15.0 LUFS integrated |
| Voice position in the video | PASS: 5 ms offset from the timing source |
| Caption timing against speech | PASS: 27 speech onsets after pauses, mean difference 39 ms, worst 86 ms |
| Captions against script | PASS: 130 of 130 words, same order, no overlapping cards |
| Speaking rate | PASS: 143 words per minute |
| Visual changes | PASS: 22 shots, 1.69-3.30 s, mean 2.52 s |
| Black frames | PASS: none |
| Thumbnails | PASS: 1080x1920 and 1280x720 |
| Title and hashtags | PASS: 34 characters, 3 hashtags |
| Full decode of final.mp4 | PASS: no errors |

## Narration against facts.md

| Line | Narration | Facts |
|---|---|---|
| 01-02 | Over two million stone blocks. How were they moved? | F2 |
| 03 | Around 2600 BC, Khufu's pyramid rose at Giza. | F1 |
| 04 | Most of its stone was cut nearby. | F3 |
| 05-06 | But its fine white casing came from Tura, across the Nile. | F3, F4 |
| 07-08 | In 2013, near the Red Sea, archaeologists found Egypt's oldest inscribed papyri, | F5, F6 |
| 09 | including logbooks from an inspector, Merer. | F7 |
| 10-11 | His crew of about forty loaded Tura limestone onto boats bound for Giza. | F8, F9 |
| 12 | On land, stones likely rode on sledges. | F12 |
| 13-14 | A tomb painting, centuries later, shows water poured before a sledge hauling a colossal statue. | F13, F14 |
| 15 | Tests show damp sand can halve the pull. | F15, F16 |
| 16 | Going up? Most experts say ramps. | F17 |
| 17-18 | At Hatnub quarry, a steep one from Khufu's time has post holes, likely for hauling ropes. | F18, F19 |
| 19 | Giza's exact design? Still debated. | F17 |
| 20 | The stones are silent. Merer's logbooks aren't. | Closing line, F7 |

On-screen text, date cards, the publish description and the pinned comment were checked against F1-F28.

## Accuracy safeguards

- The video does not say Merer's stones became the pyramid's casing (F11).
- The water painting is dated c. 1900 BC on screen and described as showing a statue (F14).
- The sand result is labelled as laboratory tests needing the right amount of water (F16).
- Drawn reconstructions are labelled as illustrations. The papyrus graphic uses abstract marks, not imitation script.
- Later objects (boat model, boat relief) are labelled "later".
- The map route is labelled schematic, on a map dated 1799 (F21).

## Originality and licences

- Script, graphics, music and thumbnails were made for this video.
- The reference channel's videos, scripts and thumbnails were not opened or used. This also means no side-by-side comparison was done.
- Every third-party image is public domain, CC0 or CC BY, recorded in `credits.txt`. No share-alike or non-commercial material.

## Problems found and fixed

1. Azure returned no usable timing for some words (newlines and `<sub>` in the SSML); the SSML was changed and all 130 words are timed.
2. Some Azure word durations ran to the end of the sentence; ends are now capped at the next word.
3. Captions under framed pictures overlapped the frames; positions moved.
4. A date card covered an illustration label; label moved.
5. A map label and the statue in the tomb drawing were cut off; reframed.
6. A dark band in the opening sky and a hard edge in the wide thumbnail; fixed.
7. One pan showed mostly empty sky; reframed on a pyramid.
8. Captions ending on "a" or "the" were regrouped.
9. Two labels claimed more than the source ("reign" date; ropes as certain); reworded.
10. A render ran out of memory; the renderer now limits its frame queue.

## Limits (please check by hand)

- The audio was measured, not listened to. Check how the voice says Khufu, Tura, Merer, Hatnub and Giza, and whether the music suits you.
- Several facts rest partly on Wikipedia (see facts.md). Tallet's 2017 publication was not read directly, and Britannica and Smithsonian pages refused automated access.
- Small image credits sit low in the frame, where the Shorts interface may cover them. The same attributions are in the description.
- Preview on a phone before publishing.
