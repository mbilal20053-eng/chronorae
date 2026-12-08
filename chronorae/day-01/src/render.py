"""Assemble final.mp4: shots, camera moves, date cards, captions, audio.

Usage:  python render.py                 full render and mux with assets/audio/mix.wav
        python render.py --preview       contact sheets of every shot (no video)
"""
import argparse
import json
import subprocess
from functools import lru_cache
from multiprocessing import Pool, cpu_count

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter

import art
from common import (AMBER, CREAM, DARK, FPS, GOLD, H, IMAGES, INK, ROOT, TERRACOTTA, W, chip, clamp,
                    drift, ease_out, font, lerp, noise_layer, paste_alpha, shadowed_text, smooth)

TAIL = 0.9     # seconds of picture after the narration ends
FADE = 0.24    # cross-dissolve length

CREDIT = {
    "great_pyramid": "Photo: Nina · CC BY 2.5",
    "sphinx_roberts": "David Roberts, 19th century · public domain",
    "khufu_statuette": "Photo: Olaf Tausch · CC BY 3.0",
    "giza_roberts": "David Roberts lithograph · Cleveland Museum of Art · CC0",
    "giza_1914": "Auguste Léon, 1914 · public domain",
    "casing_stone": "Photo: CaptMondo · CC BY 2.5",
    "rennell_map": "James Rennell, 1799 · Lepsius · public domain",
    "egypt_map": "Map data: Natural Earth",
    "ti_boats": "Photo: Berthold Werner / JMCC1 · CC BY 3.0",
    "meketre_boat": "The Metropolitan Museum of Art · CC0",
    "colossus": "19th-century copy by J. G. Wilkinson · public domain",
    "sphinx_bonfils": "Maison Bonfils, 19th century · public domain",
}

TIMINGS = json.loads((ROOT / "timings.json").read_text(encoding="utf-8"))
WORDS = TIMINGS["words"]
DURATION = round((TIMINGS["duration"] + TAIL) * FPS) / FPS


def at(line, index=0, lead=0.12):
    for w in WORDS:
        if w["line"] == line and w["index"] == index:
            return max(0.0, w["start"] - lead)
    raise KeyError((line, index))


# --------------------------------------------------------------------------- image shots

@lru_cache(maxsize=None)
def source(key):
    im = Image.open(IMAGES / f"{key}.jpg").convert("RGB")
    if key == "giza_roberts":  # trim the paper margin of the print
        im = im.crop((int(im.width * .05), int(im.height * .07), int(im.width * .95), int(im.height * .84)))
    if key == "great_pyramid":  # extend the sky upward to leave room for the headline
        pad = 300
        tall = Image.new("RGB", (im.width, im.height + pad))
        sky = im.crop((0, 0, im.width, 6)).resize((im.width, 1), Image.BOX)
        tall.paste(sky.resize((im.width, pad + 120), Image.NEAREST), (0, 0))
        blend = Image.linear_gradient("L").resize((im.width, 110))
        body = Image.new("L", im.size, 255)
        body.paste(blend, (0, 0))
        tall.paste(im, (0, pad), body)
        im = tall
    # warm documentary grade
    im = ImageEnhance.Contrast(im).enhance(1.07)
    tint = (250, 226, 184) if key == "colossus" else (255, 237, 211)
    return ImageChops.multiply(im, Image.new("RGB", im.size, tint))


def full(key, start_cam, end_cam):
    """Full-bleed image. A camera is (focus x, focus y, zoom), x and y in 0..1."""
    def draw(p, t):
        im = source(key)
        e = drift(p)
        fx, fy, z = (lerp(a, b, e) for a, b in zip(start_cam, end_cam))
        scale = max(W / im.width, H / im.height) * max(1.0, z)
        vw, vh = min(W / scale, im.width), min(H / scale, im.height)
        x0 = clamp(fx * im.width - vw / 2, 0, im.width - vw)
        y0 = clamp(fy * im.height - vh / 2, 0, im.height - vh)
        return im.resize((W, H), Image.BICUBIC,
                         box=(x0, y0, min(x0 + vw, im.width), min(y0 + vh, im.height)))
    return draw


@lru_cache(maxsize=None)
def blurred_backdrop(key, frame):
    im = source(key)
    big = (int(W * 1.1), int(H * 1.1))
    scale = max(big[0] / im.width, big[1] / im.height)
    vw, vh = big[0] / scale, big[1] / scale
    x0, y0 = (im.width - vw) / 2, (im.height - vh) / 2
    bg = im.resize((big[0] // 4, big[1] // 4), Image.BILINEAR, box=(x0, y0, x0 + vw, y0 + vh))
    bg = bg.filter(ImageFilter.GaussianBlur(7))
    bg = ImageChops.multiply(bg, Image.new("RGB", bg.size, (112, 82, 56)))
    return bg.resize(big, Image.BICUBIC)


@lru_cache(maxsize=None)
def frame_layer(frame):
    x0, y0, x1, y1 = frame
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.rectangle((x0 - 12, y0 + 6, x1 + 30, y1 + 46), fill=(0, 0, 0, 170))
    layer = layer.filter(ImageFilter.GaussianBlur(22))
    d = ImageDraw.Draw(layer)
    d.rectangle((x0 - 18, y0 - 18, x1 + 18, y1 + 18), fill=(*CREAM, 255))
    d.rectangle((x0 - 7, y0 - 7, x1 + 6, y1 + 6), outline=(*GOLD, 255), width=4)
    return layer


def framed(key, frame, start_rect, end_rect, speed=1.0):
    """Museum-style framed image. A rect is (centre x, centre y, width) in 0..1 of the image."""
    def draw(p, t):
        im = source(key)
        bg = blurred_backdrop(key, frame)
        e = drift(min(1.0, p * speed) if speed > 1 else p)
        dx = (bg.width - W) / 2
        dy = (bg.height - H) * (0.2 + 0.6 * clamp(p))
        img = bg.crop((int(dx), int(dy), int(dx) + W, int(dy) + H))
        img.paste(frame_layer(frame), (0, 0), frame_layer(frame))
        fw, fh = frame[2] - frame[0], frame[3] - frame[1]
        cx, cy, rw = (lerp(a, b, e) for a, b in zip(start_rect, end_rect))
        vw = min(rw * im.width, im.width)
        vh = vw * fh / fw
        if vh > im.height:
            vh, vw = im.height, im.height * fw / fh
        x0 = clamp(cx * im.width - vw / 2, 0, im.width - vw)
        y0 = clamp(cy * im.height - vh / 2, 0, im.height - vh)
        crop = (x0, y0, min(x0 + vw, im.width), min(y0 + vh, im.height))
        img.paste(im.resize((fw, fh), Image.BICUBIC, box=crop), frame[:2])
        return img
    return draw


def frame_for(key, max_w=960, max_h=700, centre_y=790):
    with Image.open(IMAGES / f"{key}.jpg") as im:
        scale = min(max_w / im.width, max_h / im.height)
        w, h = int(im.width * scale), int(im.height * scale)
    return (540 - w // 2, centre_y - h // 2, 540 + w // 2, centre_y + h // 2)


# --------------------------------------------------------------------------- overlays

def date_card(year, subtitle):
    def draw(img, t):
        a = ease_out((t - 0.12) / 0.35)
        if a <= 0:
            return
        w = int(max(560, font("serif", 108).getlength(year) + 130,
                    font("sans", 36).getlength(subtitle) + 90))
        layer = Image.new("RGBA", (w + 60, 270), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        d.rounded_rectangle((30, 40, w + 30, 240), 14, fill=(0, 0, 0, 150))
        layer = layer.filter(ImageFilter.GaussianBlur(12))
        d = ImageDraw.Draw(layer)
        d.rounded_rectangle((30, 30, w + 30, 226), 14, fill=(*CREAM, 255))
        d.rounded_rectangle((30, 30, w + 30, 90), 14, fill=(*TERRACOTTA, 255))
        d.rectangle((30, 74, w + 30, 90), fill=(*TERRACOTTA, 255))
        d.text((w / 2 + 30, 60), subtitle, font=font("sans", 36), anchor="mm", fill=(*CREAM, 255))
        d.text((w / 2 + 30, 156), year, font=font("serif", 108), anchor="mm", fill=(*INK, 255))
        d.rectangle((44, 98, w + 16, 214), outline=(*GOLD, 255), width=3)
        paste_alpha(img, layer, (540 - (w + 60) / 2, 190 - 50 * (1 - a)), a)
    return draw


def plate(title, y=1150):
    def draw(img, t):
        a = ease_out((t - 0.1) / 0.35)
        shadowed_text(img, (540, y + 18 * (1 - a)), title, font("italic", 40), CREAM, alpha=a)
    return draw


def label(text, y=300, size=56, delay=0.1):
    def draw(img, t):
        a = ease_out((t - delay) / 0.35)
        chip(img, (540, y + 30 * (1 - a)), text, alpha=a, size=size, fill=TERRACOTTA)
    return draw


def name_card(name, role):
    def draw(img, t):
        a = ease_out((t - 0.35) / 0.4)
        chip(img, (540 - 40 * (1 - a), 290), name, alpha=a, size=74, fill=TERRACOTTA)
        chip(img, (540 + 40 * (1 - a), 392), role, alpha=a, size=38)
    return draw


def hook_title(img, t):
    count = int(1_200_000 + 800_000 * ease_out(t / 0.7))
    number = f"{count:,}+"
    shadowed_text(img, (540, 360), number, font("serif", 150), AMBER, stroke=5, shadow=10, blur=12)
    shadowed_text(img, (540, 500), "STONE BLOCKS", font("serif", 82), CREAM, stroke=4)
    shadowed_text(img, (540, 590), "estimated total: about 2.3 million", font("italic", 36), CREAM,
                  stroke=3, alpha=ease_out((t - 0.5) / 0.4))


def ring(cx, cy, radius, text, delay):
    def draw(img, t):
        a = ease_out((t - delay) / 0.35)
        if a <= 0:
            return
        layer = Image.new("RGBA", (radius * 2 + 80, radius * 2 + 80), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        r = radius * (1.5 - 0.5 * a)
        mid = radius + 40
        d.ellipse((mid - r, mid - r, mid + r, mid + r), outline=(*TERRACOTTA, 255), width=9)
        paste_alpha(img, layer, (cx - mid, cy - mid), a)
        chip(img, (cx, cy + radius + 55), text, alpha=a, size=40, fill=TERRACOTTA)
    return draw


def gradient_shade():
    """Darken the top and bottom so overlays stay readable."""
    ys = np.arange(H, dtype=np.float32)
    shade = np.ones(H, np.float32)
    shade *= np.interp(ys, [0, 330, 1000, 1330, 1600, H], [0.62, 0.95, 1.0, 0.78, 0.66, 0.5])
    window = np.hanning(361)
    shade = np.convolve(np.pad(shade, 180, mode="edge"), window / window.sum(), mode="valid").astype(np.float32)
    xs = np.linspace(-1, 1, W, dtype=np.float32)
    mask = shade[:, None] * (1 - 0.24 * np.abs(xs)[None, :] ** 2.6)
    return np.clip(mask, 0, 1)


# --------------------------------------------------------------------------- timeline

def timeline():
    khufu = frame_for("khufu_statuette", 900, 660, 780)
    local = frame_for("giza_1914", 960, 680, 770)
    casing = frame_for("casing_stone", 960, 700, 780)
    boats = frame_for("ti_boats", 960, 640, 785)
    painting = (60, 440, 1020, 1130)

    def spot(px, py, width):  # rect on the 1920 x 805 drawing
        return (px / 1920, py / 805, width / 1920)

    shots = [
        # (start, picture, credit key, overlays)
        (0.0, full("great_pyramid", (0.505, 0.50, 1.0), (0.505, 0.56, 1.16)), "great_pyramid", [hook_title]),
        (at(2), full("sphinx_roberts", (0.47, 0.5, 1.12), (0.60, 0.5, 1.0)), "sphinx_roberts", []),
        (at(3), framed("khufu_statuette", khufu, (0.5, 0.5, 1.0), (0.5, 0.38, 0.78)), "khufu_statuette",
         [date_card("c. 2600 BC", "KHUFU’S PYRAMID"), plate("King Khufu, a tiny ivory statuette", 1170)]),
        (at(3, 4), full("giza_roberts", (0.635, 0.5, 1.0), (0.668, 0.52, 1.13)), "giza_roberts",
         [label("GIZA", 330, 80)]),
        (at(4), framed("giza_1914", local, (0.5, 0.5, 1.0), (0.56, 0.46, 0.82)), "giza_1914",
         [label("QUARRIED NEARBY", 300), plate("Giza in 1914, early colour photograph", 1175)]),
        (at(5), framed("casing_stone", casing, (0.5, 0.5, 1.0), (0.46, 0.5, 0.82)), "casing_stone",
         [label("CASING STONE", 300), plate("From the Great Pyramid · British Museum", 1175)]),
        (at(6, 2), lambda p, t: art.route_map(p, t, "draw"), "rennell_map", []),
        (at(7), art.egypt_map, "egypt_map", [date_card("2013", "PAPYRI DISCOVERED")]),
        (at(8), art.papyrus_oldest, None, []),
        (at(9), framed("ti_boats", boats, (0.55, 0.5, 0.94), (0.42, 0.5, 0.72)), "ti_boats",
         [name_card("MERER", "Inspector · his crew’s logbooks"),
          plate("Boat crews on a later Old Kingdom tomb relief", 1170)]),
        (at(10), full("meketre_boat", (0.5, 0.55, 1.14), (0.5, 0.5, 1.0)), "meketre_boat",
         [label("ABOUT 40 MEN", 300, 62), plate("A later Egyptian model boat", 1160)]),
        (at(11), lambda p, t: art.route_map(p, t, "boat"), "rennell_map", []),
        (at(12), art.sledge_scene, None, []),
        (at(13), framed("colossus", painting, spot(640, 402, 1000), spot(655, 520, 400), speed=1.5), "colossus",
         [date_card("c. 1900 BC", "TOMB OF DJEHUTIHOTEP"), ring(522, 815, 195, "POURING WATER", 1.55),
          plate("A 19th-century copy of the wall painting", 1170)]),
        (at(14), framed("colossus", painting, spot(655, 520, 400), spot(700, 402, 1006), speed=1.6), "colossus",
         [label("A COLOSSAL STATUE", 320, 54, delay=1.0),
          plate("A 19th-century copy of the wall painting", 1170)]),
        (at(15), art.force_scene, None, []),
        (at(16), art.ramp_scene, None, []),
        (at(17), art.hatnub_scene, None, [date_card("Khufu’s reign", "HATNUB QUARRY RAMP")]),
        (at(18), art.posts_scene, None, []),
        (at(19), art.designs_scene, None, []),
        (at(20), full("sphinx_bonfils", (0.44, 0.5, 1.14), (0.46, 0.5, 1.02)), "sphinx_bonfils", []),
        (at(20, 4), art.papyrus_outro, None, []),
    ]
    ends = [s[0] for s in shots[1:]] + [DURATION]
    return [(s, e, pic, credit, overlays) for (s, pic, credit, overlays), e in zip(shots, ends)]


# --------------------------------------------------------------------------- captions

HIGHLIGHT = {"two", "million", "egypt's", "khufu's", "giza", "giza's", "tura", "nile", "2600", "bc",
             "2013", "red", "sea", "merer", "merer's", "hatnub", "forty", "khufu's"}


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
    start, end, picture, credit, overlays = SHOTS[index]
    local = t - start
    img = picture(local / (end - start), local)
    arr = np.asarray(img, np.uint16)
    img = Image.fromarray(((arr * SHADE) >> 8).astype(np.uint8))
    for overlay in overlays:
        overlay(img, local)
    if credit:
        shadowed_text(img, (540, 1600), CREDIT[credit], font("serif_regular", 24), CREAM, shadow=2,
                      blur=4, alpha=0.82)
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
