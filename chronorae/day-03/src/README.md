# Rebuilding Day 03

Needs Windows (for the Georgia and Segoe UI fonts), Python 3.12, ffmpeg on PATH, a GPU or driver with
OpenGL 3.3 (the 3D scenes use moderngl in a headless context), and `AZURE_SPEECH_KEY` /
`AZURE_SPEECH_REGION` for the voice step. Run from the `day-03` folder. Nothing is downloaded:
every model (shark, bus, diver, tooth, vertebrae, sea floor) is built in code by `scene3d.py`.

```powershell
python -m pip install -r src/requirements.txt
python src/tts.py              # narration.mp3, narration.ssml, timings.json
python src/audio.py            # music and final audio mix
python src/render.py --workers 2   # captions.srt and final.mp4
python src/thumbnail.py        # both thumbnails
python src/qa.py               # automated checks
```

- `scene3d.py` is the 3D engine (meshes, shaders, camera); `scenes.py` holds each shot; `render.py` sets shot timing, punch-in cuts and captions.
- Edit narration: change `script.txt` (keep the line numbers). Shot timing in `render.py` follows script line numbers, and `BREAK_AFTER` in `tts.py` sets pauses.
- Preview shots without encoding: `python src/render.py --preview some_folder`
- On a machine short of memory set `OPENBLAS_NUM_THREADS=1` and use `--workers 2`.
