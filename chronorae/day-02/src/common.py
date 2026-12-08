"""Shared settings, colours, fonts and drawing helpers."""
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
IMAGES = ROOT / "assets" / "images"
GEO = ROOT / "assets" / "geo"

W, H, FPS = 1080, 1920, 30

INK = (43, 26, 14)
DARK = (24, 15, 9)
PARCHMENT = (234, 213, 170)
CREAM = (255, 244, 222)
AMBER = (255, 183, 48)
GOLD = (201, 158, 84)
TERRACOTTA = (166, 65, 34)
NILE = (52, 112, 128)
SAND = (214, 170, 110)

FONT_DIR = Path("C:/Windows/Fonts")


@lru_cache(maxsize=None)
def font(name, size):
    files = {"serif": "georgiab.ttf", "serif_regular": "georgia.ttf",
             "italic": "georgiai.ttf", "caption": "seguibl.ttf", "sans": "segoeuib.ttf"}
    return ImageFont.truetype(str(FONT_DIR / files[name]), size)


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


def ease_out(t):
    return 1 - (1 - clamp(t)) ** 3


def drift(p):
    """Camera progress: mostly linear, softened at both ends, never fully stops."""
    return 0.55 * clamp(p, 0, 1.08) + 0.45 * smooth(p)


def noise_layer(size, scale, seed):
    """Smooth random field in -1..1."""
    rng = np.random.default_rng(seed)
    small = rng.integers(0, 256, (max(2, size[1] // scale), max(2, size[0] // scale)), np.uint8)
    big = Image.fromarray(small).resize(size, Image.BICUBIC)
    return (np.asarray(big, np.float32) - 128) / 128


def parchment(size, base=PARCHMENT, seed=7, strength=1.0):
    field = (noise_layer(size, 220, seed) * 16 + noise_layer(size, 40, seed + 1) * 8
             + noise_layer(size, 3, seed + 2) * 6) * strength
    field = field.astype(np.float32)
    bands = [Image.fromarray(np.clip(base[i] + field * np.float32(k), 0, 255).astype(np.uint8))
             for i, k in enumerate((1.0, 0.95, 0.8))]
    return Image.merge("RGB", bands)


def vertical_gradient(size, stops):
    """stops: list of (position 0..1, rgb)."""
    ys = np.linspace(0, 1, size[1])
    cols = np.stack([np.interp(ys, [s[0] for s in stops], [s[1][i] for s in stops])
                     for i in range(3)], axis=1)
    return Image.fromarray(np.repeat(cols[:, None, :], size[0], axis=1).astype(np.uint8))


def shadowed_text(canvas, xy, text, fnt, fill, anchor="mm", stroke=0,
                  stroke_fill=DARK, shadow=6, blur=7, alpha=1.0):
    """Draw text with a soft shadow onto an RGB canvas."""
    if alpha <= 0:
        return
    draw = ImageDraw.Draw(canvas)
    box = draw.textbbox(xy, text, font=fnt, anchor=anchor, stroke_width=stroke)
    pad = blur * 3 + shadow
    x0, y0 = int(box[0]) - pad, int(box[1]) - pad
    size = (int(box[2] - box[0]) + 2 * pad, int(box[3] - box[1]) + 2 * pad)
    local = (xy[0] - x0, xy[1] - y0)
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).text((local[0], local[1] + shadow), text, font=fnt, anchor=anchor,
                               fill=(0, 0, 0, 190), stroke_width=stroke, stroke_fill=(0, 0, 0, 190))
    layer = layer.filter(ImageFilter.GaussianBlur(blur))
    ImageDraw.Draw(layer).text(local, text, font=fnt, anchor=anchor, fill=fill + (255,),
                               stroke_width=stroke, stroke_fill=stroke_fill + (255,))
    paste_alpha(canvas, layer, (x0, y0), alpha)


def paste_alpha(canvas, layer, xy, alpha=1.0):
    mask = layer.getchannel("A")
    if alpha < 1:
        mask = mask.point(lambda v: int(v * clamp(alpha)))
    canvas.paste(layer.convert("RGB"), (int(xy[0]), int(xy[1])), mask)


def chip(canvas, center, text, alpha=1.0, size=46, fill=DARK, text_fill=CREAM, border=GOLD):
    """Small rounded label."""
    if alpha <= 0:
        return
    fnt = font("serif", size)
    tw = fnt.getlength(text)
    w, h = int(tw + size * 1.5), int(size * 1.85)
    layer = Image.new("RGBA", (w + 24, h + 24), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.rounded_rectangle((12, 18, w + 12, h + 18), 16, fill=(0, 0, 0, 120))
    layer = layer.filter(ImageFilter.GaussianBlur(6))
    d = ImageDraw.Draw(layer)
    d.rounded_rectangle((12, 12, w + 12, h + 12), 16, fill=fill + (232,), outline=border + (255,), width=3)
    d.text((w / 2 + 12, h / 2 + 12), text, font=fnt, anchor="mm", fill=text_fill + (255,))
    paste_alpha(canvas, layer, (center[0] - w / 2 - 12, center[1] - h / 2 - 12), alpha)
