"""Image composition, title cards, charts and maps (all Pillow, 1920x1080 or 2880x1620 canvases)."""
import json
import math
import random
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

from common import AMBER, BRAND, CLAY, GOLD, H, LINEN, NIGHT, NILE, PARCH, ROOT, TERRA, W, font

BIG = (2880, 1620)


def vignette(size, strength=0.55):
    w, h = size
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.sqrt(((x - w / 2) / (w / 2)) ** 2 + ((y - h / 2) / (h / 2)) ** 2) / 1.41
    return (1 - strength * np.clip(r, 0, 1) ** 2.2)[..., None]


_VIG = {}


def finish(img, strength=0.5, warm=True):
    """Vignette plus a gentle warm, slightly lifted-contrast grade."""
    if img.size not in _VIG:
        _VIG[img.size] = vignette(img.size, strength)
    a = np.asarray(img, np.float32)
    if warm:
        a = a * np.array([1.03, 1.0, 0.94], np.float32)
    a = (a - 128) * 1.06 + 128
    return Image.fromarray(np.clip(a * _VIG[img.size], 0, 255).astype(np.uint8))


def lower_third(img, main, sub=None):
    """Brand lower-third: dark gradient, amber rule, Cinzel title, Source Sans subtitle."""
    w, h = img.size
    k = w / 1920
    grad = Image.new("L", (w, int(h * 0.42)), 0)
    g = np.linspace(0, 215, grad.height, dtype=np.float32)[:, None] * np.ones((1, w), np.float32)
    grad = Image.fromarray(g.astype(np.uint8))
    img.paste(Image.new("RGB", grad.size, NIGHT), (0, h - grad.height), grad)
    d = ImageDraw.Draw(img)
    x, y = int(110 * k), int(h - 190 * k)
    d.rectangle((x, y, x + int(7 * k), y + int((150 if sub else 90) * k)), fill=AMBER)
    d.text((x + 30 * k, y - 6 * k), main, font=font("display", int(66 * k)), fill=LINEN)
    if sub:
        d.text((x + 32 * k, y + 92 * k), sub, font=font("body", int(38 * k)), fill=GOLD)
    return img


def compose(path, variant=0, seed=0, overlay=None):
    """16:9 2880x1620 canvas from a library photo: full-bleed crop when the source is big and wide enough,
    otherwise a framed photo on a blurred, darkened copy of itself."""
    src = Image.open(path).convert("RGB")
    sw, sh = src.size
    ar = sw / sh
    rng = random.Random(f"{path}{seed}{variant}")
    frac = [1.0, 0.68, 0.68, 0.55][variant % 4]
    ax = [0.5, 0.18, 0.82, 0.5][variant % 4]
    ay = [0.5, 0.5, 0.5, 0.4][variant % 4]
    # detail crop window (keeps the source aspect)
    cw, ch = sw * (frac if frac < 1 else 1), sh * (frac if frac < 1 else 1)
    x0 = (sw - cw) * ax
    y0 = (sh - ch) * ay
    crop = src.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch)))
    big_enough = crop.width >= 1500 and 1.5 <= crop.width / crop.height <= 2.1
    if big_enough:
        t = crop.height * 16 / 9
        if t <= crop.width:
            m = (crop.width - t) / 2
            crop = crop.crop((int(m), 0, int(m + t), crop.height))
        else:
            tt = crop.width * 9 / 16
            m = (crop.height - tt) / 2
            crop = crop.crop((0, int(m), crop.width, int(m + tt)))
        canvas = crop.resize(BIG, Image.LANCZOS)
    else:
        bg = ImageOps.fit(src, (720, 405), Image.BILINEAR).filter(ImageFilter.GaussianBlur(14)).resize(BIG, Image.BILINEAR)
        bg = Image.eval(bg, lambda v: int(v * 0.32))
        box = (BIG[0] * 0.84, BIG[1] * 0.80)
        s = min(box[0] / crop.width, box[1] / crop.height)
        fg = crop.resize((int(crop.width * s), int(crop.height * s)), Image.LANCZOS)
        fg = ImageOps.expand(fg, border=4, fill=GOLD)
        shadow = Image.new("RGBA", (fg.width + 120, fg.height + 120), (0, 0, 0, 0))
        ImageDraw.Draw(shadow).rectangle((60, 70, 60 + fg.width, 70 + fg.height), fill=(0, 0, 0, 200))
        shadow = shadow.filter(ImageFilter.GaussianBlur(28))
        px, py = (BIG[0] - fg.width) // 2, (BIG[1] - fg.height) // 2
        bg.paste(shadow, (px - 60, py - 60), shadow)
        bg.paste(fg, (px, py))
        canvas = bg
    canvas = finish(canvas, 0.45 if big_enough else 0.35)
    if overlay:
        lower_third(canvas, *overlay)
    return canvas


# ------------------------------------------------------------------ cards
def backdrop():
    y = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    top, bot = np.array(CLAY, np.float32), np.array(NIGHT, np.float32)
    a = np.broadcast_to(top * (1 - y) + bot * y, (H, W, 3)).copy()
    return finish(Image.fromarray(a.astype(np.uint8)), 0.6, warm=False)


def centred(d, y, text, f, fill):
    d.text((W / 2, y), text, font=f, fill=fill, anchor="mm")


def title_card(kicker, title, sub=None):
    img = backdrop()
    d = ImageDraw.Draw(img)
    mark = Image.open(BRAND / "icon" / "mark_cream_transparent.png").convert("RGBA")
    mark.thumbnail((120, 120))
    img.paste(mark, ((W - mark.width) // 2, 210), mark)
    centred(d, 400, kicker, font("body", 38), GOLD)
    fs = 112
    while font("display", fs).getlength(title) > W - 260:
        fs -= 6
    centred(d, 520, title, font("display", fs), LINEN)
    d.line((W / 2 - 150, 610, W / 2 + 150, 610), fill=AMBER, width=4)
    if sub:
        centred(d, 680, sub, font("body", 46), PARCH)
    return img.resize(BIG, Image.LANCZOS)


def stat_card(big, label, note=None):
    img = backdrop()
    d = ImageDraw.Draw(img)
    fs = 260
    while font("display", fs).getlength(big) > W - 300:
        fs -= 10
    centred(d, 430, big, font("display", fs), AMBER)
    d.line((W / 2 - 160, 600, W / 2 + 160, 600), fill=GOLD, width=3)
    centred(d, 690, label, font("body", 58), LINEN)
    if note:
        centred(d, 790, note, font("body", 34), GOLD)
    return img.resize(BIG, Image.LANCZOS)


def bars(title, items, unit, note=None, hi=None):
    img = backdrop()
    d = ImageDraw.Draw(img)
    d.text((120, 90), title, font=font("display", 56), fill=LINEN)
    d.line((120, 170, 420, 170), fill=AMBER, width=4)
    vmax = max(v for _, v in items) * 1.12
    top, row = 230, min(86, 640 // len(items))
    for i, (lab, v) in enumerate(items):
        y = top + i * row
        d.text((120, y + row * 0.4), lab, font=font("body", 36), fill=LINEN, anchor="lm")
        x0, x1 = 640, 640 + (W - 640 - 220) * v / vmax
        col = AMBER if (hi and lab.startswith(hi)) else NILE
        d.rounded_rectangle((x0, y + 8, x1, y + row - 14), 8, fill=col)
        txt = f"{v:,.4g}" if v < 1000 else f"{v:,.0f}"
        d.text((x1 + 18, y + row * 0.4), f"{txt} {unit}", font=font("body", 34), fill=PARCH, anchor="lm")
    if note:
        d.text((120, H - 80), note, font=font("body", 28), fill=GOLD)
    return img.resize(BIG, Image.LANCZOS)


def curve(title, xs, ys, xlabel, ylabel, marks=(), note=None):
    img = backdrop()
    d = ImageDraw.Draw(img)
    d.text((120, 90), title, font=font("display", 56), fill=LINEN)
    d.line((120, 170, 420, 170), fill=AMBER, width=4)
    L, T, R, B = 220, 250, W - 160, H - 190
    d.line((L, T, L, B, R, B), fill=GOLD, width=3)
    xmax, ymax = max(xs), max(ys) * 1.08
    pt = lambda x, y: (L + (R - L) * x / xmax, B - (B - T) * y / ymax)
    for gx in range(0, int(xmax) + 1, 5):
        p = pt(gx, 0)
        d.line((p[0], B, p[0], B + 12), fill=GOLD, width=3)
        d.text((p[0], B + 36), str(gx), font=font("body", 30), fill=PARCH, anchor="mm")
    d.line([pt(x, y) for x, y in zip(xs, ys)], fill=AMBER, width=7, joint="curve")
    for x, y, lab in marks:
        p = pt(x, y)
        d.ellipse((p[0] - 11, p[1] - 11, p[0] + 11, p[1] + 11), fill=TERRA, outline=LINEN, width=3)
        d.text((p[0] + 22, p[1] - 28), lab, font=font("body", 32), fill=LINEN)
    d.text((W / 2, H - 120), xlabel, font=font("body", 34), fill=GOLD, anchor="mm")
    d.text((70, T - 40), ylabel, font=font("body", 34), fill=GOLD)
    if note:
        d.text((120, H - 62), note, font=font("body", 27), fill=GOLD)
    return img.resize(BIG, Image.LANCZOS)


def timeline(title, spans, marks, total=(252, 0), note=None):
    """Horizontal geological time bar. spans: (name, start_Ma, end_Ma, colour); marks: (Ma, label)."""
    img = backdrop()
    d = ImageDraw.Draw(img)
    d.text((120, 90), title, font=font("display", 56), fill=LINEN)
    d.line((120, 170, 420, 170), fill=AMBER, width=4)
    L, R, y0, y1 = 140, W - 140, 440, 540
    px = lambda ma: L + (R - L) * (total[0] - ma) / (total[0] - total[1])
    for name, a, b, col in spans:
        d.rectangle((px(a), y0, px(b), y1), fill=col, outline=NIGHT, width=3)
        d.text(((px(a) + px(b)) / 2, (y0 + y1) / 2), name, font=font("display", 34), fill=NIGHT, anchor="mm")
    for i, (ma, lab) in enumerate(marks):
        x = px(ma)
        up = i % 2 == 0
        yy = y0 - 60 - (i // 2 % 2) * 70 if up else y1 + 60 + (i // 2 % 2) * 70
        d.line((x, y0 if up else y1, x, yy), fill=AMBER, width=4)
        d.text((x, yy + (-26 if up else 26)), lab, font=font("body", 30), fill=LINEN, anchor="mm")
    if note:
        d.text((120, H - 80), note, font=font("body", 28), fill=GOLD)
    return img.resize(BIG, Image.LANCZOS)


@lru_cache(maxsize=1)
def land():
    """Simplified land polygons clipped to North America + Caribbean."""
    cache = ROOT / "build" / "land_na.json"
    if cache.exists():
        return json.loads(cache.read_text())
    gj = json.loads((ROOT.parent / "day-01" / "assets" / "geo" / "ne_10m_land.geojson").read_text(encoding="utf-8"))
    polys = []
    for f in gj["features"]:
        g = f["geometry"]
        for poly in (g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]):
            ring = poly[0]
            xs = [p[0] for p in ring]
            ys = [p[1] for p in ring]
            if max(xs) < -135 or min(xs) > -50 or max(ys) < 5 or min(ys) > 62:
                continue
            step = max(1, len(ring) // 1500)
            polys.append(ring[::step])
    cache.parent.mkdir(exist_ok=True)
    cache.write_text(json.dumps(polys))
    return polys


def map_card(title, points, bbox=(-128, 12, -86, 56), note=None):
    """points: (lat, lon, label, colour, dx, dy)."""
    img = backdrop()
    d = ImageDraw.Draw(img)
    lon0, lat0, lon1, lat1 = bbox
    mid = math.cos(math.radians((lat0 + lat1) / 2))
    mw, mh = 1500, 840
    s = min(mw / ((lon1 - lon0) * mid), mh / (lat1 - lat0))
    ox, oy = (W - (lon1 - lon0) * mid * s) / 2, 190
    proj = lambda lat, lon: (ox + (lon - lon0) * mid * s, oy + (lat1 - lat) * s)
    for ring in land():
        pts = [proj(p[1], p[0]) for p in ring]
        d.polygon(pts, fill=(70, 52, 34), outline=GOLD)
    d.rectangle((0, 0, W, 190), fill=(24, 15, 9))
    d.text((120, 70), title, font=font("display", 52), fill=LINEN)
    d.line((120, 140, 400, 140), fill=AMBER, width=4)
    for lat, lon, lab, col, dx, dy in points:
        x, y = proj(lat, lon)
        d.ellipse((x - 14, y - 14, x + 14, y + 14), fill=col, outline=LINEN, width=3)
        d.text((x + dx, y + dy), lab, font=font("body", 34), fill=LINEN, anchor="lm")
    if note:
        d.text((120, H - 60), note, font=font("body", 27), fill=GOLD)
    return img.resize(BIG, Image.LANCZOS)


# ------------------------------------------------------------------ named charts
EONS = [("TRIASSIC", 252, 201, (150, 90, 70)), ("JURASSIC", 201, 145, (80, 140, 150)), ("CRETACEOUS", 145, 66, (120, 160, 90)),
        ("PALEOGENE", 66, 23, (200, 160, 100)), ("NEOGENE+", 23, 0, (210, 190, 150))]


def named(key):
    k = key.split("|")
    name = k[0].replace("chart", "").strip()
    if name == "stat":
        return stat_card(k[1].strip(), k[2].strip(), k[3].strip() if len(k) > 3 else None)
    if name == "geotime":
        return timeline("Deep time", EONS, [(252, "Dinosaurs appear ~230 Ma"), (167, "Proceratosaurus 167 Ma"),
                                              (125, "Yutyrannus 125 Ma"), (68, "T. rex 68-66 Ma"), (66, "Extinction 66 Ma")][:5],
                        note="Millions of years ago (Ma)")
    if name == "sizes":
        return bars("How long? (metres)", [("Human adult", 1.7), ("Dilong", 1.6), ("Guanlong", 3.0), ("Albertosaurus", 9.0),
                                              ("Yutyrannus", 9.0), ("Tarbosaurus", 10.0), ("T. rex (Sue)", 12.3)], "m",
                    "Approximate adult lengths; sources differ by a metre or more", hi="T. rex")
    if name == "bite":
        return bars("Bite force (newtons)", [("Human", 700), ("Lion", 4200), ("Saltwater crocodile", 16400),
                                              ("Great white shark (est.)", 18200), ("T. rex (low est.)", 35000),
                                              ("T. rex (high est.)", 57000)], "N",
                    "Published estimates; methods differ. T. rex figures from Bates & Falkingham 2012; Gignac & Erickson 2017", hi="T. rex")
    if name == "growth":
        xs = list(range(0, 29))
        ys = [5654 / (1 + math.exp(-0.55 * (x - 16.5))) for x in xs]
        return curve("A rex grows up", xs, ys, "Age (years)", "Body mass (kg)",
                     [(16.5, ys[16], "growth spurt"), (28, ys[28], "adult")],
                     "Schematic curve after Erickson et al. 2004; real specimens vary")
    if name == "map_na":
        return map_card("Where the story happens", [(47.4, -106.8, "Hell Creek Formation", AMBER, 22, -4),
                                                    (21.3, -89.6, "Chicxulub impact", TERRA, 22, 0)],
                        note="Approximate locations")
    if name == "map_specimens":
        return map_card("Famous specimens, where they were found",
                        [(45.0, -102.4, "Sue (Faith, SD)", AMBER, 22, 18), (45.6, -103.5, "Stan (Buffalo, SD)", AMBER, -30, -28),
                         (49.5, -108.8, "Scotty (Eastend, SK)", AMBER, -20, -34), (47.6, -106.9, "Hell Creek, MT", NILE, -300, 0)],
                        bbox=(-114, 40, -96, 53), note="Approximate locations")
    raise KeyError(key)
