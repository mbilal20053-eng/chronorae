# Rebuilding Day 02

Needs Windows (for the Georgia and Segoe UI fonts), Python 3.12, ffmpeg on PATH,
and `AZURE_SPEECH_KEY` / `AZURE_SPEECH_REGION` for the voice step.
Run from the `day-02` folder.

```powershell
python -m pip install -r src/requirements.txt
python src/fetch_assets.py     # images, map data, licence manifest
python src/tts.py              # narration.mp3, narration.ssml, timings.json
python src/audio.py            # music and final audio mix
python src/render.py           # captions.srt and final.mp4
python src/thumbnail.py        # both thumbnails
python src/qa.py               # automated checks
```

- Change the voice: `python src/tts.py --voice en-US-GuyNeural`, then re-run `audio.py`, `render.py` and `qa.py`.
- Edit narration: change `script.txt` (keep the line numbers). Shot timing in `render.py` follows script line numbers, and `BREAK_AFTER` in `tts.py` sets pauses.
- Preview shots without encoding: `python src/render.py --preview some_folder`
