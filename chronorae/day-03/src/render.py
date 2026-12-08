"""Assemble final.mp4: 3D shots, captions, audio.

Usage:  python render.py                 full render and mux with assets/audio/mix.wav
        python render.py --preview DIR   contact sheets of every shot (no video)
"""
import argparse
import json
import subprocess
from functools import lru_cache
from multiprocessing import Pool, cpu_count

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import art
import scenes
from common import (AMBER, CREAM, DARK, FPS, H, ROOT, TERRACOTTA, W, clamp, ease_out, font, noise_layer,
                    paste_alpha, shadowed_text, smooth)

TAIL = 0.9     # seconds of picture after the narration ends
FADE = 0.24    # cross-dissolve length

TIMINGS = json.loads((ROOT / "timings.json").read_text(encoding="utf-8"))
WORDS = TIMINGS["words"]
DURATION = round((TIMINGS["duration"] + TAIL) * FPS) / FPS


def at(line, index=0, lead=0.12):
    for w in WORDS:
        if w["line"] == line and w["index"] == index:
            return max(0.0, w["start"] - lead)
    raise KeyError((line, index))


def gradient_shade():
    """Darken the top and bottom so overlays stay readable."""
    ys = np.arange(H, dtype=np.float32)
    shade = np.interp(ys, [0, 330, 1000, 1330, 1600, H], [0.80, 0.97, 1.0, 0.86, 0.72, 0.58]).astype(np.float32)
    window = np.hanning(361)
    shade = np.convolve(np.pad(shade, 180, mode="edge"), window / window.sum(), mode="valid").astype(np.float32)
    xs = np.linspace(-1, 1, W, dtype=np.float32)
    mask = shade[:, None] * (1 - 0.20 * np.abs(xs)[None, :] ** 2.6)
    return np.clip(mask, 0, 1)


def timeline():
    """(start, end, picture, overlays) for every shot; each shot starts on a script line."""
    plan = [
        (0.0, scenes.hook),
        (at(2, 0), scenes.hero),
        (at(3, 0), scenes.timeline),
        (at(5, 0), scenes.ghost),
        (at(6, 0), scenes.tooth),
        (at(7, 0), scenes.vertebrae),
        (at(8, 0), scenes.scale_a),
        (at(9, 0), scenes.scale_b),
        (at(10, 0), scenes.weight),
        (at(11, 0), scenes.estimates),
        (at(12, 0), scenes.shapes),
        (at(13, 0), scenes.ending),
        (at(14, 0), art.end_card),
    ]
    ends = [s[0] for s in plan[1:]] + [DURATION]
    out = []
    for (start, pic), end in zip(plan, ends):
        n = 1 if pic is art.end_card else max(1, round((end - start) / 2.5))
        for k in range(n):
            a, b = start + (end - start) * k / n, start + (end - start) * (k + 1) / n
            out.append((a, b, Cut(pic, start, end - start, a - start, k), ()))
    return out


class Cut:
    """One sub-shot of a scene: the scene keeps running, but the framing changes at every cut."""

    PUNCH = [(1.0, 1.05, 540, 700), (1.18, 1.24, 540, 640), (1.0, 1.05, 540, 700), (1.22, 1.15, 540, 640)]

    def __init__(self, scene, start, length, offset, k):
        self.scene, self.length, self.offset, self.k = scene, length, offset, k

    def __call__(self, p, t):
        tg = self.offset + t
        img = self.scene(clamp(tg / self.length), tg)
        z0, z1, cx, cy = self.PUNCH[self.k % len(self.PUNCH)]
        if self.scene is art.end_card or (z0 == 1.0 and z1 == 1.0):
            return img
        return art.zoomed(img, p, z0, z1, cx, cy)


# --------------------------------------------------------------------------- captions

HIGHLIGHT = {"longer", "megalodon", "biggest", "twenty-three", "three", "million", "eighteen", "centimetres",
             "fifteen", "metres", "sixty", "tonnes", "fourteen", "twenty", "teeth", "subscribe", "skeleton"}


def bare(token):
    return token.strip(".,?!").replace("’", "'").lower()


def partition(words, limit=20):
    """Split a phrase into the fewest, most even chunks of at most `limit` characters."""
    n = len(words)
    best = [(0, 0, 0, [])] + [None] * n
    for end in range(1, n + 1):
        for start in range(end):
            length = len(" ".join(w["text"] for w in words[start:end]))
            if best[start] is None or (length > limit and end - start > 1):
                continue
            dangling = end < n and words[end - 1]["text"].lower() in ("a", "an", "the", "of")
            cost = (best[start][0] + 1, best[start][1] + dangling, best[start][2] + length ** 2)
            if best[end] is None or cost < best[end][:3]:
                best[end] = (*cost, best[start][3] + [words[start:end]])
    return best[n][3]


def build_chunks():
    phrases, current = [], []
    for w in WORDS:
        current.append(w)
        if w["text"][-1] in ".,?!":
            phrases.append(current)
            current = []
    if current:
        phrases.append(current)
    chunks = [c for phrase in phrases for c in partition(phrase)]
    out = []
    for i, c in enumerate(chunks):
        start = max(0.0, c[0]["start"] - 0.06)
        hold = c[-1]["end"] + 0.35
        following = chunks[i + 1][0]["start"] - 0.06 if i + 1 < len(chunks) else DURATION
        out.append({"words": c, "start": start, "end": min(hold, following)})
    return out


CHUNKS = build_chunks()


@lru_cache(maxsize=64)
def caption_layer(chunk_index, active):
    words = CHUNKS[chunk_index]["words"]
    size = 92
    while True:
        fnt = font("caption", size)
        space = fnt.getlength(" ") * 1.15
        lines, row, width = [], [], 0
        for i, w in enumerate(words):
            wl = fnt.getlength(w["text"])
            if row and width + space + wl > 800:
                lines.append((row, width))
                row, width = [], 0
            width += wl + (space if row else 0)
            row.append((i, w["text"], wl))
        lines.append((row, width))
        if len(lines) <= 2 and all(width <= 820 for _, width in lines):
            break
        size -= 4
    line_h = int(size * 1.34)
    layer = Image.new("RGBA", (960, line_h * len(lines) + 60), (0, 0, 0, 0))
    shadow = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    sd, d = ImageDraw.Draw(shadow), ImageDraw.Draw(layer)
    placed = []
    for n, (row, width) in enumerate(lines):
        x, y = 480 - width / 2, 30 + line_h * n + line_h / 2
        for i, text, wl in row:
            placed.append((i, text, x, y, wl))
            x += wl + space
    for i, text, x, y, wl in placed:
        sd.text((x, y + 9), text, font=fnt, anchor="lm", fill=(0, 0, 0, 215), stroke_width=12,
                stroke_fill=(0, 0, 0, 215))
    layer = Image.alpha_composite(layer, shadow.filter(ImageFilter.GaussianBlur(9)))
    d = ImageDraw.Draw(layer)
    for i, text, x, y, wl in placed:
        if i == active:
            d.rounded_rectangle((x - 16, y - size * 0.62, x + wl + 16, y + size * 0.66), 18,
                                fill=(*TERRACOTTA, 245))
    for i, text, x, y, wl in placed:
        colour = AMBER if bare(text) in HIGHLIGHT else CREAM
        d.text((x, y), text, font=fnt, anchor="lm", fill=(*colour, 255), stroke_width=7,
               stroke_fill=(*DARK, 255))
    return layer


def draw_captions(img, t):
    for n, chunk in enumerate(CHUNKS):
        if chunk["start"] <= t < chunk["end"]:
            active = -1
            for i, w in enumerate(chunk["words"]):
                if t >= w["start"] - 0.03:
                    active = i
            layer = caption_layer(n, active)
            pop = 0.9 + 0.1 * ease_out((t - chunk["start"]) / 0.12)
            if pop < 0.999:
                layer = layer.resize((int(layer.width * pop), int(layer.height * pop)), Image.BILINEAR)
            paste_alpha(img, layer, (540 - layer.width / 2, 1350 - layer.height / 2))
            return


# --------------------------------------------------------------------------- frames

SHOTS = None
SHADE = None
GRAIN = None


def setup():
    global SHOTS, SHADE, GRAIN
    SHOTS = timeline()
    SHADE = (gradient_shade() * 256).astype(np.uint16)[..., None]
    GRAIN = [(noise_layer((W, H), 2, 100 + i) * 4.5).astype(np.int16)[..., None] for i in range(6)]


def shot_image(index, t):
    start, end, picture, overlays = SHOTS[index]
    local = t - start
    img = picture(local / (end - start), local)
    arr = np.asarray(img, np.uint16)
    img = Image.fromarray(((arr * SHADE) >> 8).astype(np.uint8))
    for overlay in overlays:
        overlay(img, local)
    return img


def render_frame(n):
    t = n / FPS
    index = max(i for i, s in enumerate(SHOTS) if s[0] <= t + 1e-6)
    img = shot_image(index, t)
    since = t - SHOTS[index][0]
    if index and since < FADE:
        img = Image.blend(shot_image(index - 1, t), img, smooth(since / FADE))
    draw_captions(img, t)
    arr = np.asarray(img, np.int16) + GRAIN[n % len(GRAIN)]
    if t > DURATION - 0.35:  # fade out
        arr = (arr * clamp((DURATION - t) / 0.35)).astype(np.int16)
    return np.clip(arr, 0, 255).astype(np.uint8).tobytes()


def write_srt():
    def stamp(t):
        ms = int(round(t * 1000))
        return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"
    blocks = [f"{i}\n{stamp(c['start'])} --> {stamp(c['end'])}\n{' '.join(w['text'] for w in c['words'])}\n"
              for i, c in enumerate(CHUNKS, 1)]
    (ROOT / "captions.srt").write_text("\n".join(blocks), encoding="utf-8")


def preview(out_dir):
    setup()
    out_dir.mkdir(parents=True, exist_ok=True)
    frames = []
    for i, (start, end, *_rest) in enumerate(SHOTS):
        t = start + (end - start) * 0.8
        im = Image.frombytes("RGB", (W, H), render_frame(int(t * FPS))).resize((360, 640), Image.LANCZOS)
        d = ImageDraw.Draw(im)
        d.rectangle((0, 0, 210, 26), fill=(0, 0, 0))
        d.text((6, 4), f"{i + 1}  {start:.2f}-{end:.2f}s", font=font("sans", 17), fill=(255, 255, 0))
        frames.append(im)
    for page in range(0, len(frames), 8):
        sheet = Image.new("RGB", (4 * 368, 2 * 648), (0, 200, 255))
        for n, im in enumerate(frames[page:page + 8]):
            sheet.paste(im, (n % 4 * 368, n // 4 * 648))
        sheet.save(out_dir / f"preview_{page // 8 + 1}.jpg", quality=90)
    for s in SHOTS:
        print(f"{s[0]:6.2f} {s[1]:6.2f} ({s[1] - s[0]:.2f}s)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", metavar="DIR")
    ap.add_argument("--workers", type=int, default=max(2, min(4, cpu_count() - 2)),
                    help="frame render processes; use 2 on a machine short of memory")
    args = ap.parse_args()
    if args.preview:
        from pathlib import Path
        preview(Path(args.preview))
        return
    write_srt()
    mix = ROOT / "assets" / "audio" / "mix.wav"
    total = int(round(DURATION * FPS))
    partial = ROOT / "final.partial.mp4"
    cmd = ["ffmpeg", "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", str(mix),
           "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
           "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-maxrate", "14M", "-bufsize", "28M",
           "-profile:v", "high", "-level", "4.2", "-g", str(FPS * 2),
           "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
           "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", f"{DURATION:.3f}",
           "-movflags", "+faststart", str(partial)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    # Frames are about 6 MB each, so render in small batches: the queue cannot outgrow the encoder.
    batch = args.workers * 3
    with Pool(args.workers, initializer=setup) as pool:
        for first in range(0, total, batch):
            for frame in pool.map(render_frame, range(first, min(first + batch, total)), chunksize=1):
                proc.stdin.write(frame)
            if first % (batch * 40) == 0:
                print(f"frame {first}/{total}", flush=True)
    proc.stdin.close()
    if proc.wait():
        raise SystemExit("ffmpeg failed")
    partial.replace(ROOT / "final.mp4")
    print(f"final.mp4 written: {total} frames, {DURATION:.2f} s")


if __name__ == "__main__":
    main()
