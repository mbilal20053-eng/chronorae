"""Original artwork: maps with animated routes, illustrations and diagrams."""
import json
import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter

from common import (AMBER, CREAM, DARK, GEO, GOLD, H, IMAGES, INK, NILE, SAND, TERRACOTTA, W, chip,
                    clamp, drift, ease_out, font, lerp, noise_layer, parchment, paste_alpha,
                    shadowed_text, smooth, vertical_gradient)

SS = 2  # supersampling factor for line art


def canvas2x(background):
    return background.resize((W * SS, H * SS), Image.BILINEAR)


def S(points):
    return [(x * SS, y * SS) for x, y in points]


class Pen:
    """ImageDraw wrapper that takes 1080x1920 coordinates on a 2x canvas."""

    def __init__(self, img):
        self.d = ImageDraw.Draw(img, "RGBA")

    def poly(self, pts, fill=None, outline=None, width=0):
        self.d.polygon(S(pts), fill=fill)
        if outline:
            self.line(pts + [pts[0]], outline, width)

    def line(self, pts, fill, width):
        self.d.line(S(pts), fill=fill, width=max(1, int(width * SS)), joint="curve")

    def ellipse(self, cx, cy, rx, ry=None, fill=None, outline=None, width=0):
        ry = rx if ry is None else ry
        self.d.ellipse([(cx - rx) * SS, (cy - ry) * SS, (cx + rx) * SS, (cy + ry) * SS],
                       fill=fill, outline=outline, width=int(width * SS))

    def rect(self, box, fill=None, outline=None, width=0, radius=0):
        self.d.rounded_rectangle([v * SS for v in box], radius * SS, fill=fill,
                                 outline=outline, width=int(width * SS))


def path_upto(points, p):
    """Return the part of a polyline covered at progress p, and the tip."""
    lengths = [math.dist(a, b) for a, b in zip(points, points[1:])]
    left = clamp(p) * sum(lengths)
    out = [points[0]]
    for (a, b), seg in zip(zip(points, points[1:]), lengths):
        if left >= seg:
            out.append(b)
            left -= seg
        else:
            f = left / seg if seg else 0
            out.append((lerp(a[0], b[0], f), lerp(a[1], b[1], f)))
            break
    return out, out[-1]


def spline(points, steps=14):
    """Catmull-Rom smoothing."""
    pts = [points[0]] + list(points) + [points[-1]]
    out = []
    for p0, p1, p2, p3 in zip(pts, pts[1:], pts[2:], pts[3:]):
        for i in range(steps):
            t = i / steps
            out.append(tuple(0.5 * (2 * p1[k] + (-p0[k] + p2[k]) * t
                                    + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t * t
                                    + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t ** 3)
                             for k in (0, 1)))
    out.append(points[-1])
    return out


def label_tag(img, tag="ILLUSTRATION", y=215):
    chip(img, (540, y), tag, size=30)


# --------------------------------------------------------------------------- old map

# Pixel positions on James Rennell's 1799 map (1442 x 1849 scan).
TURA = (811, 1283)
PYRAMIDS = (455, 1180)
ROUTE = spline([TURA, (788, 1274), (782, 1240), (776, 1196), (776, 1170), (756, 1140),
                (750, 1112), (718, 1122), (660, 1142), (590, 1150), (520, 1150), (482, 1168)])


@lru_cache(maxsize=None)
def old_map():
    im = Image.open(IMAGES / "rennell_map.jpg").convert("RGB")
    im = ImageEnhance.Contrast(im).enhance(1.22)
    tint = Image.new("RGB", im.size, (255, 226, 176))
    im = ImageChops.multiply(im, tint)
    return im.resize((im.width * 2, im.height * 2), Image.LANCZOS).filter(
        ImageFilter.UnsharpMask(2.0, 80, 2))


@lru_cache(maxsize=None)
def tura_inset():
    im = Image.open(IMAGES / "tura_lepsius.jpg").convert("RGB")
    im = ImageChops.multiply(im, Image.new("RGB", im.size, (255, 230, 188)))
    im.thumbnail((390, 260), Image.LANCZOS)
    card = Image.new("RGBA", (im.width + 24, im.height + 76), (*CREAM, 255))
    card.paste(im, (12, 12))
    d = ImageDraw.Draw(card)
    d.text((card.width / 2, im.height + 44), "Tura quarry, drawn by Lepsius",
           font=font("italic", 25), anchor="mm", fill=INK)
    d.rectangle((0, 0, card.width - 1, card.height - 1), outline=GOLD, width=4)
    return card


def route_map(p, t, mode):
    """mode 'draw': line grows from Tura to Giza. mode 'boat': boat sails along it."""
    src = old_map()
    if mode == "draw":
        e = smooth(p * 1.6)
        x0, y0, vw = lerp(470, 348, e), lerp(885, 740, e), lerp(430, 575, e)
        travel = ease_out((t - 0.15) / 1.45)
    else:
        e = drift(p)
        x0, y0, vw = lerp(352, 372, e), lerp(752, 790, e), lerp(566, 530, e)
        travel = clamp(0.06 + 0.9 * smooth(p * 0.98))
    vh = vw * H / W
    img = src.resize((W, H), Image.BICUBIC, box=(x0 * 2, y0 * 2, (x0 + vw) * 2, (y0 + vh) * 2))
    k = W / vw

    def to_screen(pt):
        return ((pt[0] - x0) * k, (pt[1] - y0) * k)

    big = canvas2x(img)
    pen = Pen(big)
    route = [to_screen(q) for q in ROUTE]
    pen.line(route, (90, 50, 20, 60), 6)
    done, tip = path_upto(route, travel)
    if len(done) > 1:
        pen.line(done, (*CREAM, 255), 22)
        pen.line(done, (*TERRACOTTA, 255), 13)
    for pt, name, show in ((TURA, "TURA", 1.0), (PYRAMIDS, "GIZA", 1.0 if mode == "boat" else travel)):
        sx, sy = to_screen(pt)
        pulse = (t * 1.4) % 1
        if show > 0.85:
            pen.ellipse(sx, sy, 22 + 55 * pulse, outline=(*TERRACOTTA, int(230 * (1 - pulse))), width=6)
        pen.ellipse(sx, sy, 20, fill=(*CREAM, 255))
        pen.ellipse(sx, sy, 13, fill=(*TERRACOTTA, 255))
    if mode == "boat":
        bx, by = tip
        bob = math.sin(t * 7) * 3
        hull = [(bx - 62, by - 8 + bob), (bx - 38, by + 20 + bob), (bx + 40, by + 20 + bob),
                (bx + 68, by - 14 + bob), (bx + 34, by + 1 + bob), (bx - 36, by + 1 + bob)]
        pen.line([(bx, by + bob), (bx, by - 98 + bob)], (*DARK, 255), 6)
        pen.poly([(bx - 40, by - 90 + bob), (bx + 44, by - 90 + bob), (bx + 36, by - 28 + bob),
                  (bx - 32, by - 28 + bob)], fill=(*CREAM, 255), outline=(*DARK, 255), width=4)
        for ox in (-34, -6, 24):
            pen.rect((bx + ox, by - 17 + bob, bx + ox + 23, by + 2 + bob), fill=(244, 231, 204, 255),
                     outline=(*DARK, 255), width=3)
        pen.poly(hull, fill=(110, 62, 28, 255), outline=(*DARK, 255), width=4)
    img = big.reduce(SS)

    tx, ty = to_screen(TURA)
    gx, gy = to_screen(PYRAMIDS)
    chip(img, (clamp(tx - 40, 130, 900), ty + 85), "TURA", size=50, fill=TERRACOTTA)
    chip(img, (clamp(gx + 20, 170, 900), gy - 95), "GIZA",
         alpha=1 if mode == "boat" else clamp((travel - 0.7) * 5), size=50, fill=TERRACOTTA)
    chip(img, (540, 215), "SCHEMATIC ROUTE · MAP OF 1799", size=30)
    if mode == "draw":
        card = tura_inset()
        paste_alpha(img, card, (540 - card.width / 2, 275 - 12 * (1 - ease_out(t * 3))),
                    clamp((t - 0.1) * 4))
    return img


# --------------------------------------------------------------------------- Egypt locator

LON0, LON1, LAT0, LAT1 = 24.0, 40.0, 19.0, 35.5
PPD = 190  # pixels per degree of latitude in the base map
COS = math.cos(math.radians(28))
PLACES = {"Giza": (31.134, 29.979), "Wadi al-Jarf": (32.658, 28.892)}


def geo_xy(lon, lat):
    return ((lon - LON0) * PPD * COS, (LAT1 - lat) * PPD)


def rings(geometry):
    kind, coords = geometry["type"], geometry["coordinates"]
    if kind == "Polygon":
        return [coords[0]]
    if kind == "MultiPolygon":
        return [poly[0] for poly in coords]
    if kind == "LineString":
        return [coords]
    return coords


def in_view(ring):
    xs = [c[0] for c in ring]
    ys = [c[1] for c in ring]
    return max(xs) > LON0 and min(xs) < LON1 and max(ys) > LAT0 and min(ys) < LAT1


@lru_cache(maxsize=None)
def egypt_base():
    size = tuple(int(v) for v in geo_xy(LON1, LAT0))
    sea = parchment(size, base=(92, 128, 128), seed=31, strength=0.8)
    land = parchment(size, base=(231, 205, 156), seed=11)
    mask = Image.new("L", size, 0)
    md = ImageDraw.Draw(mask)
    coast = []
    data = json.loads((GEO / "ne_10m_land.geojson").read_text(encoding="utf-8"))
    for feature in data["features"]:
        for ring in rings(feature["geometry"]):
            if in_view(ring):
                pts = [geo_xy(*c[:2]) for c in ring]
                md.polygon(pts, fill=255)
                coast.append(pts)
    halo = mask.filter(ImageFilter.GaussianBlur(16))
    sea = Image.composite(Image.new("RGB", size, (168, 188, 170)), sea, halo)
    img = Image.composite(land, sea, mask)
    d = ImageDraw.Draw(img)
    for pts in coast:
        d.line(pts + [pts[0]], fill=(96, 70, 42), width=3)

    rivers = json.loads((GEO / "ne_10m_rivers_lake_centerlines.geojson").read_text(encoding="utf-8"))
    lines = []
    for feature in rivers["features"]:
        props = feature["properties"]
        names = f"{props.get('name')} {props.get('name_en')}".lower()
        if feature["geometry"] and any(n in names for n in ("nile", "rosetta", "damietta", "dumyat", "rashid")):
            for line in rings(feature["geometry"]):
                if in_view(line):
                    lines.append([geo_xy(*c[:2]) for c in line])
    green = Image.new("L", size, 0)
    gd = ImageDraw.Draw(green)
    for pts in lines:
        gd.line(pts, fill=200, width=42, joint="curve")
    green = ImageChops.multiply(green.filter(ImageFilter.GaussianBlur(10)), mask)
    img = Image.composite(Image.new("RGB", size, (128, 140, 80)), img, green)
    d = ImageDraw.Draw(img)
    for pts in lines:
        d.line(pts, fill=(38, 92, 112), width=11, joint="curve")
    return img


def egypt_map(p, t):
    base = egypt_base()
    e = smooth(p * 1.25)
    # View width in base pixels, and the geographic point held at screen (540, 800).
    vw = lerp(9.0 * PPD * COS, 6.0 * PPD * COS, e)
    cx, cy = geo_xy(lerp(30.9, 32.0, e), lerp(27.3, 29.2, e))
    k = W / vw
    x0, y0 = cx - 540 / k, cy - 820 / k
    img = base.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + vw, y0 + H / k))

    def to_screen(lon, lat):
        x, y = geo_xy(lon, lat)
        return ((x - x0) * k, (y - y0) * k)

    for text, lon, lat, size, colour, shown in (
            ("EGYPT", 30.15, 27.75, 60, INK, 1.0),
            ("Red Sea", 34.15, 27.15, 42, CREAM, 1.0),
            ("Mediterranean Sea", 30.6, 32.35, 40, CREAM, 1 - e),
            ("Sinai", 33.85, 29.35, 38, INK, 1.0),
            ("Nile", 30.35, 28.7, 44, (28, 70, 90), 1.0)):
        sx, sy = to_screen(lon, lat)
        if shown > 0.05 and -100 < sx < W + 100:
            shadowed_text(img, (sx, sy), text, font("italic" if text != "EGYPT" else "serif", size),
                          colour, shadow=0, blur=2, stroke=0, alpha=shown)

    big = canvas2x(img)
    pen = Pen(big)
    gx, gy = to_screen(*PLACES["Giza"])
    wx, wy = to_screen(*PLACES["Wadi al-Jarf"])
    pen.poly([(gx - 26, gy + 14), (gx, gy - 28), (gx + 26, gy + 14)], fill=(*TERRACOTTA, 255),
             outline=(*CREAM, 255), width=4)
    drop = ease_out((t - 0.85) / 0.45)
    if t > 0.85:
        pulse = ((t - 0.85) * 1.2) % 1
        pen.ellipse(wx, wy, 20 + 95 * pulse, outline=(*AMBER, int(255 * (1 - pulse))), width=8)
        py = wy - (1 - drop) * 260
        pen.poly([(wx, py), (wx - 34, py - 54), (wx + 34, py - 54)], fill=(*AMBER, 255))
        pen.ellipse(wx, py - 70, 40, fill=(*AMBER, 255), outline=(*DARK, 255), width=5)
        pen.ellipse(wx, py - 70, 13, fill=(*DARK, 255))
    img = big.reduce(SS)
    chip(img, (clamp(gx - 95, 140, 900), gy - 10), "Giza", size=38)
    chip(img, (clamp(wx, 220, 800), wy + 78), "Wadi al-Jarf", alpha=clamp((t - 1.1) * 5), size=52,
         fill=TERRACOTTA)
    return img


# --------------------------------------------------------------------------- papyrus

@lru_cache(maxsize=None)
def papyrus_still():
    """A blank-ink papyrus. The marks are deliberately abstract, not imitation script."""
    img = parchment((W, H), base=(52, 33, 21), seed=51, strength=0.7)
    rng = np.random.default_rng(4)
    sheet = parchment((900, 960), base=(213, 178, 120), seed=61)
    fibres = noise_layer((900, 960), 3, 71) * 7
    stripes = np.repeat(rng.normal(0, 7, (320, 1)), 3, axis=0)[:960] + np.repeat(
        rng.normal(0, 5, (1, 300)), 3, axis=1)
    arr = np.asarray(sheet, np.float32) + (stripes + fibres)[..., None]
    sheet = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(sheet)
    for x in range(110, 850, 124):
        d.line([(x, 70), (x + rng.integers(-5, 6), 890)], fill=(132, 62, 36), width=4)
        y = 90
        while y < 870:
            width = int(rng.integers(34, 92))
            left = x - 108 + int(rng.integers(0, max(1, 100 - width)))
            if left > 24:
                d.line([(left, y), (left + width, y + int(rng.integers(-3, 4)))],
                       fill=(58, 34, 20), width=int(rng.integers(5, 11)))
            y += int(rng.integers(24, 46))
    mask = Image.new("L", sheet.size, 0)
    top = [(x, 22 + rng.integers(-18, 19)) for x in range(10, 891, 40)]
    right = [(878 + rng.integers(-16, 17), y) for y in range(40, 921, 40)]
    bottom = [(x, 936 + rng.integers(-20, 21)) for x in range(890, 9, -40)]
    left = [(22 + rng.integers(-16, 17), y) for y in range(920, 39, -40)]
    ImageDraw.Draw(mask).polygon([(int(x), int(y)) for x, y in top + right + bottom + left], fill=255)
    angle = -2.5
    sheet = sheet.rotate(angle, Image.BICUBIC, expand=True)
    mask = mask.rotate(angle, Image.BICUBIC, expand=True)
    shadow = Image.new("L", img.size, 0)
    ox, oy = 540 - sheet.width // 2, 800 - sheet.height // 2
    shadow.paste(mask, (ox + 14, oy + 28))
    shadow = shadow.filter(ImageFilter.GaussianBlur(28)).point(lambda v: v * 3 // 4)
    img = Image.composite(Image.new("RGB", img.size, (6, 3, 1)), img, shadow)
    img.paste(sheet, (ox, oy), mask)
    return img


def zoomed(still, p, z0=1.0, z1=1.09, cx=540, cy=800):
    z = lerp(z0, z1, drift(p))
    w, h = W / z, H / z
    x0, y0 = cx - cx / z, cy - cy / z
    return still.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + w, y0 + h))


def papyrus_oldest(p, t):
    img = zoomed(papyrus_still(), p, 1.0, 1.1)
    label_tag(img)
    a = ease_out((t - 0.2) / 0.4)
    chip(img, (540, 725 + 30 * (1 - a)), "THE OLDEST INSCRIBED", alpha=a, size=54, fill=TERRACOTTA)
    chip(img, (540, 835 + 30 * (1 - a)), "PAPYRI FOUND IN EGYPT", alpha=a, size=54, fill=TERRACOTTA)
    return img


def papyrus_outro(p, t):
    img = zoomed(papyrus_still(), p, 1.12, 1.02)
    label_tag(img)
    a = ease_out((t - 0.15) / 0.4)
    chip(img, (540, 760), "MERER’S LOGBOOKS", alpha=a, size=66, fill=TERRACOTTA)
    b = ease_out((t - 1.2) / 0.5)
    chip(img, (540, 905), "C H R O N O R A E", alpha=b, size=50)
    return img


# --------------------------------------------------------------------------- illustrations

@lru_cache(maxsize=None)
def desert_background(horizon=860):
    img = vertical_gradient((W, H), [(0, (120, 70, 48)), (0.22, (214, 134, 72)),
                                     (horizon / H - 0.03, (248, 205, 128)),
                                     (horizon / H, (240, 196, 124)), (1, (120, 76, 42))])
    d = ImageDraw.Draw(img, "RGBA")
    glow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(glow).ellipse((590, 330, 970, 710), fill=150)
    img = Image.composite(Image.new("RGB", (W, H), (255, 226, 160)), img,
                          glow.filter(ImageFilter.GaussianBlur(70)))
    d = ImageDraw.Draw(img, "RGBA")
    d.ellipse((705, 445, 855, 595), fill=(255, 238, 196, 255))
    for x, half, tall in ((190, 190, 190), (400, 120, 122), (990, 150, 140)):
        d.polygon([(x - half, horizon), (x, horizon - tall), (x + half, horizon)], fill=(178, 108, 66, 255))
        d.polygon([(x, horizon - tall), (x + half, horizon), (x + half * 0.2, horizon)], fill=(146, 84, 52, 255))
    ground = vertical_gradient((W, H - horizon), [(0, (221, 170, 100)), (0.35, (196, 138, 76)),
                                                   (1, (92, 56, 32))])
    img.paste(ground, (0, horizon))
    grain = noise_layer((W, H - horizon), 4, 5) * 9
    arr = np.asarray(img.crop((0, horizon, W, H)), np.float32) + grain[..., None]
    img.paste(Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)), (0, horizon))
    return img


def hauler(pen, x, y, scale, phase, colour=(62, 34, 20, 255), face=-1):
    """Silhouette of a person leaning into a rope, walking towards `face`."""
    s, f = scale, face
    stride = math.sin(phase)
    hip = (x - f * 4 * s, y - 78 * s)
    shoulder = (x + f * 34 * s, y - 132 * s)
    for sign in (1, -1):
        foot = (x - f * 34 * s + sign * stride * 24 * s, y - max(0, sign * math.cos(phase)) * 8 * s)
        knee = ((hip[0] + foot[0]) / 2 + f * 14 * s, (hip[1] + foot[1]) / 2)
        pen.line([hip, knee, foot], colour, 11 * s)
    pen.poly([(hip[0] - 16 * s, hip[1] + 4 * s), (hip[0] + 15 * s, hip[1] - 2 * s),
              (shoulder[0] + 15 * s, shoulder[1]), (shoulder[0] - 15 * s, shoulder[1] + 3 * s)], fill=colour)
    pen.poly([(hip[0] - 21 * s, hip[1] + 20 * s), (hip[0] - 12 * s, hip[1] - 8 * s),
              (hip[0] + 14 * s, hip[1] - 10 * s), (hip[0] + 23 * s, hip[1] + 18 * s)],
             fill=(238, 224, 192, 255))
    pen.ellipse(shoulder[0] + f * 8 * s, shoulder[1] - 22 * s, 17 * s, fill=colour)
    grip = (shoulder[0] - f * 18 * s, shoulder[1] + 26 * s)
    pen.line([shoulder, (shoulder[0] - f * 2 * s, shoulder[1] + 32 * s), grip], colour, 8 * s)
    return grip


def block_on_sledge(pen, x, y, s):
    """Limestone block lashed to a wooden sledge; (x, y) is the left end at ground level."""
    wood, dark = (112, 66, 32, 255), (58, 32, 16, 255)
    pen.poly([(x - 36 * s, y - 56 * s), (x - 4 * s, y - 8 * s), (x + 24 * s, y), (x + 318 * s, y),
              (x + 330 * s, y - 28 * s), (x + 30 * s, y - 28 * s), (x - 12 * s, y - 66 * s)],
             fill=wood, outline=dark, width=4)
    bx, by, bw, bh, d = x + 36 * s, y - 28 * s, 250 * s, 158 * s, 44 * s
    pen.poly([(bx, by - bh), (bx + d, by - bh - d * 0.7), (bx + bw + d, by - bh - d * 0.7),
              (bx + bw, by - bh)], fill=(246, 227, 188, 255), outline=dark, width=3)
    pen.poly([(bx + bw, by - bh), (bx + bw + d, by - bh - d * 0.7), (bx + bw + d, by - d * 0.7),
              (bx + bw, by)], fill=(176, 142, 100, 255), outline=dark, width=3)
    pen.poly([(bx, by), (bx, by - bh), (bx + bw, by - bh), (bx + bw, by)],
             fill=(222, 193, 146, 255), outline=dark, width=4)
    for fx in (0.27, 0.72):
        pen.line([(bx + bw * fx, by), (bx + bw * fx, by - bh), (bx + bw * fx + d, by - bh - d * 0.7)],
                 (104, 70, 40, 255), 7 * s)


def sledge_scene(p, t):
    img = canvas2x(desert_background())
    pen = Pen(img)
    shift = lerp(70, -40, p)
    ground = 1080
    sx = 590 + shift
    pen.line([(sx + 20, ground + 5), (1100, ground + 5)], (120, 78, 44, 150), 9)
    pen.ellipse(sx + 170, ground + 6, 215, 20, fill=(80, 46, 24, 90))
    rope = (sx - 20, ground - 55)
    grips = [hauler(pen, 165 + i * 98 + shift, ground + (i % 2) * 22, 1.12, t * 7 + i * 1.3)
             for i in range(4)]
    pen.line(grips + [rope], (96, 62, 34, 255), 6)
    block_on_sledge(pen, sx, ground, 1.0)
    img = zoomed(img.reduce(SS), p, 1.02, 1.1, cx=540, cy=980)
    label_tag(img)
    return img


def ramp_scene(p, t):
    img = canvas2x(desert_background(1150))
    pen = Pen(img)
    base_y, course = 1150, 54
    for row in range(8):
        y = base_y - row * course
        x0, x1 = 470 + row * 30, 1070 - row * 30
        x = x0
        i = 0
        while x < x1:
            w = min(92 if (i + row) % 3 else 70, x1 - x)
            shade = 8 * ((i * 3 + row) % 4)
            pen.rect((x, y - course, x + w, y), fill=(226 - shade, 194 - shade, 142 - shade, 255),
                     outline=(128, 88, 52, 255), width=2.5)
            x += w
            i += 1
    top_y = base_y - 8 * course
    a, b = (-40, base_y), (470 + 8 * 30 + 10, top_y)
    pen.poly([a, b, (b[0], base_y)], fill=(180, 120, 70, 255), outline=(106, 66, 36, 255), width=4)
    for i in range(1, 6):
        f = i / 6
        pen.line([(lerp(a[0], b[0], f), lerp(a[1], b[1], f) + 6), (lerp(a[0], b[0], f), base_y)],
                 (140, 90, 52, 140), 3)
    pen.line([a, b], (240, 204, 146, 255), 12)
    angle = math.atan2(b[1] - a[1], b[0] - a[0])
    f = lerp(0.40, 0.62, p)
    sx, sy = lerp(a[0], b[0], f), lerp(a[1], b[1], f)
    layer = Image.new("RGBA", (460 * SS, 300 * SS), (0, 0, 0, 0))
    block_on_sledge(Pen(layer), 70, 240, 0.62)
    layer = layer.rotate(-math.degrees(angle), Image.BICUBIC, center=(180 * SS, 240 * SS))
    pulling = []
    for i in range(3):
        g = f + 0.17 + i * 0.075
        pulling.append(hauler(pen, lerp(a[0], b[0], g), lerp(a[1], b[1], g), 0.62, t * 7 + i * 1.4, face=1))
    pen.line([(sx + 40, sy - 62)] + pulling, (80, 50, 26, 255), 5)
    img.alpha_composite(layer, (int((sx - 180) * SS), int((sy - 240) * SS))) if img.mode == "RGBA" else \
        img.paste(layer, (int((sx - 180) * SS), int((sy - 240) * SS)), layer)
    img = img.reduce(SS)
    label_tag(img, "ILLUSTRATION · ONE POSSIBLE RAMP")
    return img


@lru_cache(maxsize=None)
def quarry_background():
    img = vertical_gradient((W, H), [(0, (150, 112, 78)), (0.2, (232, 190, 132)), (0.24, (190, 150, 104)),
                                     (0.62, (150, 110, 72)), (1, (52, 34, 22))])
    d = ImageDraw.Draw(img, "RGBA")
    rng = np.random.default_rng(9)
    for side in (0, 1):  # cut rock walls
        for row in range(15):
            y = 430 + row * 62
            x = 0
            while x < 330 - row * 15:
                w = int(rng.integers(70, 150))
                h = int(rng.integers(55, 80))
                x0 = x if side == 0 else W - x - w
                v = int(rng.integers(-18, 19))
                d.rectangle((x0, y, x0 + w, y + h), fill=(197 + v, 163 + v, 119 + v, 255),
                            outline=(112, 82, 54, 255), width=3)
                x += w - 6
    grain = noise_layer((W, H), 4, 15) * 8
    arr = np.asarray(img, np.float32) + grain[..., None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def ramp_x(y, near, far):
    """Horizontal position on the receding ramp, for a given screen height."""
    return lerp(near, far, clamp((1180 - y) / (1180 - 470), -0.5, 1))


def hatnub_art(p, t, highlight=False):
    img = canvas2x(quarry_background())
    pen = Pen(img)
    top, bottom = 470, 1330
    # staircases
    for outer, inner in (((90, 360), (240, 425)), ((990, 720), (840, 655))):
        pen.poly([(ramp_x(bottom, *outer), bottom), (ramp_x(top, *outer), top),
                  (ramp_x(top, *inner), top), (ramp_x(bottom, *inner), bottom)],
                 fill=(188, 150, 106, 255))
        y = bottom
        while y > top:
            depth = clamp((y - top) / (bottom - top), 0, 1)
            pen.line([(ramp_x(y, *outer), y), (ramp_x(y, *inner), y)], (238, 210, 164, 255), 5 + 6 * depth)
            pen.line([(ramp_x(y, *outer), y + 10), (ramp_x(y, *inner), y + 10)], (104, 74, 48, 255),
                     3 + 6 * depth)
            y -= 22 + 46 * depth
    # central ramp
    pen.poly([(ramp_x(bottom, 240, 425), bottom), (ramp_x(top, 240, 425), top),
              (ramp_x(top, 840, 655), top), (ramp_x(bottom, 840, 655), bottom)],
             fill=(224, 191, 140, 255), outline=(106, 74, 46, 255), width=4)
    posts = []
    for i, y in enumerate((1110, 940, 800, 685, 590, 520)):
        depth = clamp((y - top) / (1180 - top), 0, 1)
        s = 0.35 + 0.75 * depth
        for near, far in ((252, 430), (828, 650)):
            x = ramp_x(y, near, far)
            pen.ellipse(x, y, 30 * s, 15 * s, fill=(60, 38, 22, 255), outline=(248, 224, 180, 255), width=3)
            if i % 2 == 1:
                pen.rect((x - 14 * s, y - 112 * s, x + 14 * s, y + 3), fill=(104, 62, 32, 255),
                         outline=(48, 28, 14, 255), width=3, radius=5)
                pen.ellipse(x, y - 112 * s, 14 * s, 6 * s, fill=(166, 110, 62, 255))
                posts.append((x, y - 70 * s))
            else:
                pen.ellipse(x, y, 19 * s, 9 * s, fill=(24, 14, 8, 255))
    sledge_y = lerp(1105, 1045, p)
    anchor = (520, sledge_y - 70)
    for post in posts:
        if post[1] < sledge_y - 150:
            pen.line([anchor, post], (86, 52, 26, 255), 5)
            if highlight:
                pen.line([anchor, post], (255, 205, 90, int(150 + 90 * math.sin(t * 6))), 3)
    pen.ellipse(545, sledge_y + 6, 170, 22, fill=(80, 50, 28, 90))
    block_on_sledge(pen, 410, sledge_y, 0.78)
    if highlight:
        pulse = (t * 1.1) % 1
        for near, far, y in ((252, 430, 940), (828, 650, 685), (252, 430, 685), (828, 650, 940)):
            x = ramp_x(y, near, far)
            depth = clamp((y - top) / (1180 - top), 0, 1)
            s = 0.35 + 0.75 * depth
            pen.ellipse(x, y, (42 + 40 * pulse) * s, (24 + 24 * pulse) * s,
                        outline=(*AMBER, int(255 * (1 - pulse))), width=7)
            pen.ellipse(x, y, 42 * s, 24 * s, outline=(*AMBER, 255), width=5)
    return img.reduce(SS)


def hatnub_scene(p, t):
    img = zoomed(hatnub_art(p, t), p, 1.0, 1.08)
    label_tag(img, "ILLUSTRATION BASED ON THE FIND’S DESCRIPTION", y=455)
    return img


def posts_scene(p, t):
    art = hatnub_art(0.6 + 0.4 * p, t, highlight=True)
    img = zoomed(art, p, 1.28, 1.48, cx=540, cy=800)
    label_tag(img, "ILLUSTRATION BASED ON THE FIND’S DESCRIPTION")
    a = ease_out((t - 0.3) / 0.4)
    chip(img, (540, 345), "POSTS · LIKELY FOR ROPES", alpha=a, size=50, fill=TERRACOTTA)
    return img


def pyramid_glyph(pen, cx, base, half, tall, kind, p):
    left, apex, right = (cx - half, base), (cx, base - tall), (cx + half, base)
    pen.poly([left, apex, right], fill=(222, 190, 138, 255), outline=(*INK, 255), width=4)
    pen.poly([apex, right, (cx + half * 0.22, base)], fill=(180, 146, 102, 255))
    if kind == "straight":
        pen.poly([(cx - half - 170, base), (cx - half * 0.36, base - tall * 0.64),
                  (cx - half * 0.36, base)], fill=(*TERRACOTTA, 255), outline=(*INK, 255), width=3)
        return
    if kind == "zigzag":
        path = []
        for i in range(6):
            y = base - tall * i * 0.15
            w = half * (1 - i * 0.15)
            path.append((cx - w if i % 2 == 0 else cx + w, y))
        pen.line(path_upto(path, p)[0] if p < 1 else path, (*TERRACOTTA, 255), 11)
        return
    corners = []
    for i in range(9):
        f = i * 0.092
        w = half * (1 - f) * 0.72
        corners.append((cx - w if i % 2 == 0 else cx + w, base - 14 - tall * f))
    for a, b in zip(corners, corners[1:]):
        for j in range(0, 10, 2):
            pen.line([(lerp(a[0], b[0], j / 10), lerp(a[1], b[1], j / 10)),
                      (lerp(a[0], b[0], (j + 1.2) / 10), lerp(a[1], b[1], (j + 1.2) / 10))],
                     (*TERRACOTTA, 255), 9)


@lru_cache(maxsize=None)
def board_background():
    return parchment((W, H), base=(226, 200, 152), seed=81, strength=1.2)


def designs_scene(p, t):
    rows = (("STRAIGHT?", "straight", 560), ("ZIGZAG?", "zigzag", 870), ("INTERNAL?", "internal", 1180))
    img = canvas2x(board_background())
    pen = Pen(img)
    for i, (_, kind, base) in enumerate(rows):
        a = clamp((t - i * 0.45) / 0.3)
        if a > 0:
            pen.line([(90, base + 3), (960, base + 3)], (*INK, 120), 3)
            pyramid_glyph(pen, 405, base, 190, 250, kind, clamp((t - i * 0.45) / 0.7))
    img = img.reduce(SS)
    for i, (name, _, base) in enumerate(rows):
        shadowed_text(img, (790, base - 115), name, font("serif", 54), INK, shadow=0, blur=1,
                      alpha=clamp((t - i * 0.45 - 0.1) / 0.3))
    chip(img, (540, 215), "SOME PROPOSED RAMP DESIGNS", size=34)
    return img


def force_scene(p, t):
    img = canvas2x(parchment((W, H), base=(62, 40, 26), seed=91, strength=0.8))
    pen = Pen(img)
    pen.rect((70, 300, 1010, 1150), fill=(238, 218, 178, 255), outline=(*GOLD, 255), width=6, radius=28)
    grow = ease_out(t / 0.55)
    cut = smooth((t - 0.95) / 0.8)
    dry = 800 * grow
    damp = 800 * grow * lerp(1.0, 0.5, cut)
    pen.rect((140, 560, 940, 660), fill=(190, 166, 128, 90), radius=14)
    pen.rect((140, 880, 940, 980), fill=(190, 166, 128, 90), radius=14)
    if dry > 30:
        pen.rect((140, 560, 140 + dry, 660), fill=(*TERRACOTTA, 255), radius=14)
        pen.rect((140, 880, 140 + damp, 980), fill=(*NILE, 255), radius=14)
    for x in range(160, int(140 + dry) - 20, 46):
        for k in range(3):
            pen.ellipse(x + (k % 2) * 18, 690 + k * 12, 3.5, fill=(150, 104, 62, 255))
    for x in range(180, 900, 120):
        y = 1015 + 6 * math.sin(t * 5 + x)
        pen.poly([(x, y), (x - 11, y + 22), (x + 11, y + 22)], fill=(*NILE, 255))
        pen.ellipse(x, y + 24, 11.5, fill=(*NILE, 255))
    img = img.reduce(SS)
    d = ImageDraw.Draw(img)
    d.text((540, 395), "PULL NEEDED", font=font("serif", 72), anchor="mm", fill=INK)
    d.text((140, 520), "DRY SAND", font=font("serif", 46), anchor="lm", fill=INK)
    d.text((140, 840), "DAMP SAND", font=font("serif", 46), anchor="lm", fill=INK)
    half = clamp((t - 1.5) / 0.25)
    shadowed_text(img, (755, 930), "ABOUT HALF", font("serif", 40), (*TERRACOTTA,), shadow=0, blur=1,
                  alpha=half)
    d = ImageDraw.Draw(img)
    d.text((540, 1105), "Lab tests, right amount of water only", font=font("italic", 34),
           anchor="mm", fill=INK)
    chip(img, (540, 215), "UNIVERSITY OF AMSTERDAM · 2014", size=34)
    return img
