"""Original artwork: maps, a globe, diagrams and illustrations."""
import json
import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from common import (AMBER, CREAM, DARK, GEO, GOLD, H, IMAGES, INK, NILE, ROOT, TERRACOTTA, W, chip, clamp,
                    drift, ease_out, font, lerp, noise_layer, parchment, paste_alpha, shadowed_text,
                    smooth, vertical_gradient)

SS = 2  # supersampling factor for line art
CHICXULUB = (-89.52, 21.29)
GUBBIO = (12.577, 43.353)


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


@lru_cache(maxsize=1)
def end_background():
    img = vertical_gradient((W, H), [(0, (24, 15, 9)), (0.42, (58, 34, 20)), (1, (24, 15, 9))])
    lockup = Image.open(ROOT.parent / "brand" / "logo" / "lockup_stacked_on_dark.png").convert("RGBA")
    lockup = lockup.crop(lockup.getbbox())
    lockup.thumbnail((720, 640), Image.LANCZOS)
    img.paste(lockup, (540 - lockup.width // 2, 620 - lockup.height // 2), lockup)
    return img


def end_card(p, t):
    img = zoomed(end_background(), p, 1.0, 1.04, cy=700)
    a = ease_out((t - 0.08) / 0.35)
    pulse = 1 + 0.035 * math.sin(max(0.0, t - 0.5) * 7)
    chip(img, (540, 1130 + 40 * (1 - a)), "SUBSCRIBE FOR MORE", alpha=a, size=int(62 * pulse),
         fill=TERRACOTTA)
    return img


def label_tag(img, tag="ILLUSTRATION", y=215):
    chip(img, (540, y), tag, size=30)


def zoomed(still, p, z0=1.0, z1=1.09, cx=540, cy=800):
    z = lerp(z0, z1, drift(p))
    w, h = W / z, H / z
    x0, y0 = cx - cx / z, cy - cy / z
    return still.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + w, y0 + h))


# --------------------------------------------------------------------------- maps

PPD = 130  # pixels per degree of latitude in a regional base map


@lru_cache(maxsize=1)
def land_rings():
    data = json.loads((GEO / "ne_10m_land.geojson").read_text(encoding="utf-8"))
    rings = []
    for feature in data["features"]:
        g = feature["geometry"]
        polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
        for poly in polys:
            rings.append([[c[:2] for c in ring] for ring in poly])
    return rings


@lru_cache(maxsize=None)
def region_base(lon0, lon1, lat0, lat1, mid_lat):
    cos = math.cos(math.radians(mid_lat))

    def xy(lon, lat):
        return ((lon - lon0) * PPD * cos, (lat1 - lat) * PPD)

    size = tuple(int(v) for v in xy(lon1, lat0))
    sea = parchment(size, base=(92, 128, 128), seed=31, strength=0.8)
    land = parchment(size, base=(231, 205, 156), seed=11)
    mask = Image.new("L", size, 0)
    md = ImageDraw.Draw(mask)
    coast = []
    for poly in land_rings():
        for n, ring in enumerate(poly):
            xs, ys = [c[0] for c in ring], [c[1] for c in ring]
            if max(xs) > lon0 and min(xs) < lon1 and max(ys) > lat0 and min(ys) < lat1:
                pts = [xy(*c) for c in ring]
                md.polygon(pts, fill=255 if n == 0 else 0)  # inner rings are lakes
                coast.append(pts)
    halo = mask.filter(ImageFilter.GaussianBlur(16))
    sea = Image.composite(Image.new("RGB", size, (168, 188, 170)), sea, halo)
    img = Image.composite(land, sea, mask)
    d = ImageDraw.Draw(img)
    for pts in coast:
        d.line(pts + [pts[0]], fill=(96, 70, 42), width=3)
    return img, xy


def map_view(bounds, p, t, start, end, names):
    """start / end are (lon, lat, width in degrees). Returns the image and a lon/lat -> screen function."""
    base, xy = region_base(*bounds)
    cos = math.cos(math.radians(bounds[4]))
    e = smooth(p * 1.3)
    vw = lerp(start[2], end[2], e) * PPD * cos
    cx, cy = xy(lerp(start[0], end[0], e), lerp(start[1], end[1], e))
    k = W / vw
    x0, y0 = cx - 540 / k, cy - 800 / k
    img = base.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + vw, y0 + H / k))

    def to_screen(lon, lat):
        x, y = xy(lon, lat)
        return ((x - x0) * k, (y - y0) * k)

    for text, lon, lat, size, colour, face, shown in names:
        sx, sy = to_screen(lon, lat)
        alpha = shown(e)
        if alpha > 0.05 and -200 < sx < W + 200:
            shadowed_text(img, (sx, sy), text, font(face, size), colour, shadow=0, blur=2, alpha=alpha)
    return img, to_screen


def drop_pin(img, xy, t, delay):
    if t <= delay:
        return img
    big = canvas2x(img)
    pen = Pen(big)
    x, y = xy
    drop = ease_out((t - delay) / 0.4)
    pulse = ((t - delay) * 1.3) % 1
    pen.ellipse(x, y, 20 + 100 * pulse, outline=(*TERRACOTTA, int(255 * (1 - pulse))), width=8)
    py = y - (1 - drop) * 260
    pen.poly([(x, py), (x - 36, py - 58), (x + 36, py - 58)], fill=(*AMBER, 255), outline=(*DARK, 255), width=4)
    pen.ellipse(x, py - 76, 44, fill=(*AMBER, 255), outline=(*DARK, 255), width=5)
    pen.ellipse(x, py - 76, 15, fill=(*DARK, 255))
    return big.reduce(SS)


def always(_):
    return 1.0


def italy_map(p, t):
    names = (("ITALY", 11.2, 45.0, 60, INK, "serif", always),
             ("Adriatic Sea", 15.6, 43.3, 38, CREAM, "italic", always),
             ("Mediterranean Sea", 9.4, 39.6, 40, CREAM, "italic", lambda e: 1 - e))
    img, to_screen = map_view((0.0, 26.0, 30.0, 56.0, 43), p, t, (12.8, 42.0, 15.0), (12.7, 43.0, 8.5), names)
    spot = to_screen(*GUBBIO)
    img = drop_pin(img, spot, t, 0.2)
    chip(img, (clamp(spot[0], 220, 860), spot[1] + 85), "Gubbio", alpha=clamp((t - 0.4) * 5), size=52,
         fill=TERRACOTTA)
    return img


def mexico_map(p, t):
    names = (("MEXICO", -98.0, 20.8, 60, INK, "serif", lambda e: 1 - e),
             ("Gulf of Mexico", -92.3, 22.5, 46, CREAM, "italic", always),
             ("Yucatán", -88.9, 19.6, 48, INK, "italic", clamp),
             ("MEXICO", -92.0, 18.1, 46, INK, "serif", lambda e: clamp(e * 2 - 1)),
             ("Caribbean Sea", -86.3, 18.7, 34, CREAM, "italic", clamp))
    img, to_screen = map_view((-106.0, -76.0, 2.0, 36.0, 21), p, t, (-93.5, 21.5, 19.0), (-89.4, 20.9, 8.6), names)
    spot = to_screen(*CHICXULUB)
    img = drop_pin(img, spot, t, 1.75)
    chip(img, (clamp(spot[0], 260, 820), spot[1] + 80), "CHICXULUB", alpha=clamp((t - 2.15) * 5), size=56,
         fill=TERRACOTTA)
    return img


# --------------------------------------------------------------------------- globe

@lru_cache(maxsize=1)
def world_mask():
    """Equirectangular land mask, 0.1 degree per pixel."""
    mask = Image.new("L", (3600, 1800), 0)
    d = ImageDraw.Draw(mask)
    for poly in land_rings():
        for n, ring in enumerate(poly):
            d.polygon([((lon + 180) * 10, (90 - lat) * 10) for lon, lat in ring], fill=255 if n == 0 else 0)
    return np.asarray(mask, np.float32) / 255


@lru_cache(maxsize=1)
def starfield():
    img = vertical_gradient((W, H), [(0, (10, 9, 16)), (0.5, (22, 16, 22)), (1, (14, 9, 8))])
    rng = np.random.default_rng(66)
    d = ImageDraw.Draw(img, "RGBA")
    for _ in range(520):
        x, y = rng.uniform(0, W), rng.uniform(0, H)
        r = rng.choice([1, 1, 1, 2, 3], p=[0.4, 0.3, 0.18, 0.09, 0.03])
        d.ellipse((x - r / 2, y - r / 2, x + r / 2, y + r / 2), fill=(255, 240, 215, int(rng.uniform(70, 235))))
    return img


def globe(img, centre, radius, lon_c, lat_c, dust=0.0, light=1.0):
    """Orthographic globe of today's coastlines. `dust` is the angular radius (radians) of a cloud."""
    n = radius * 2
    ys, xs = np.mgrid[0:n, 0:n].astype(np.float32)
    x = (xs - radius + 0.5) / radius
    y = (radius - ys - 0.5) / radius
    rr = x * x + y * y
    z = np.sqrt(np.clip(1 - rr, 0, 1))
    p0, l0 = math.radians(lat_c), math.radians(lon_c)
    lat = np.arcsin(np.clip(z * math.sin(p0) + y * math.cos(p0), -1, 1))
    lon = l0 + np.arctan2(x, z * math.cos(p0) - y * math.sin(p0))
    mask = world_mask()
    col = ((np.degrees(lon) + 180) % 360 * 10).astype(np.int32) % 3600
    row = np.clip(((90 - np.degrees(lat)) * 10).astype(np.int32), 0, 1799)
    land = mask[row, col][..., None]
    rgb = land * np.array([214, 178, 112], np.float32) + (1 - land) * np.array([46, 92, 110], np.float32)
    # soft sunlight from the upper left
    shade = np.clip(0.30 + 0.85 * np.clip(-0.45 * x + 0.35 * y + 0.82 * z, 0, 1), 0, 1.08)
    rgb = rgb * shade[..., None]
    if dust > 0:
        a_lat, a_lon = math.radians(CHICXULUB[1]), math.radians(CHICXULUB[0])
        angle = np.arccos(np.clip(np.sin(lat) * math.sin(a_lat)
                                  + np.cos(lat) * math.cos(a_lat) * np.cos(lon - a_lon), -1, 1))
        texture = noise_layer((n, n), 38, 3) * 0.28 + noise_layer((n, n), 11, 4) * 0.16
        cover = np.clip((dust - angle + texture) / 0.35, 0, 1)[..., None]
        cloud = np.array([104, 76, 56], np.float32) * (1 + texture[..., None] * 0.9) * shade[..., None]
        rgb = rgb * (1 - 0.9 * cover) + cloud * 0.9 * cover
    rgb = np.clip(rgb * light, 0, 255).astype(np.uint8)
    disc = Image.fromarray(rgb)
    edge = np.clip((1 - np.sqrt(rr)) * radius, 0, 1)
    glow = Image.new("L", (W, H), 0)
    g = radius + 14
    ImageDraw.Draw(glow).ellipse((centre[0] - g, centre[1] - g, centre[0] + g, centre[1] + g), fill=int(150 * light))
    img = Image.composite(Image.new("RGB", (W, H), (150, 190, 205)), img, glow.filter(ImageFilter.GaussianBlur(26)))
    img.paste(disc, (centre[0] - radius, centre[1] - radius), Image.fromarray((edge * 255).astype(np.uint8)))
    return img


def globe_search(p, t):
    img = globe(starfield().copy(), (540, 760), 360, lerp(40, -75, smooth(p)), 22)
    a = ease_out(t / 0.35)
    shadowed_text(img, (540, 760), "?", font("serif", int(300 + 80 * a)), AMBER, stroke=8, alpha=a)
    chip(img, (540, 300), "WHERE DID IT HIT?", alpha=a, size=60, fill=TERRACOTTA)
    chip(img, (540, 1175), "TODAY’S COASTLINES", size=28)
    return img


def darkness_scene(p, t):
    sky = starfield().copy()
    fade = smooth(p * 1.15)
    sun = Image.new("L", (W, H), 0)
    ImageDraw.Draw(sun).ellipse((60, 250, 360, 550), fill=int(lerp(255, 55, fade)))
    sky = Image.composite(Image.new("RGB", (W, H), (255, 214, 130)), sky, sun.filter(ImageFilter.GaussianBlur(52)))
    core = Image.new("L", (W, H), 0)
    ImageDraw.Draw(core).ellipse((150, 340, 270, 460), fill=int(lerp(255, 70, fade)))
    sky = Image.composite(Image.new("RGB", (W, H), (255, 244, 214)), sky, core.filter(ImageFilter.GaussianBlur(5)))
    img = globe(sky, (590, 750), 350, -84, 20, dust=lerp(0.12, 1.65, smooth(p)), light=lerp(1.0, 0.68, fade))
    label_tag(img, "ILLUSTRATION · NOT TO SCALE · TODAY’S COASTLINES")
    for i, word in enumerate(("SOOT", "SULPHUR", "DUST")):
        a = ease_out((t - 0.08 - i * 0.42) / 0.25)
        chip(img, (230 + i * 310, 1170 + 24 * (1 - a)), word, alpha=a, size=46, fill=TERRACOTTA)
    return img


# --------------------------------------------------------------------------- evidence diagrams

@lru_cache(maxsize=1)
def board_background():
    return parchment((W, H), base=(226, 200, 152), seed=81, strength=1.2)


def iridium_chart(p, t):
    img = canvas2x(board_background())
    pen = Pen(img)
    base = 1120
    pen.line([(110, base), (970, base)], (*INK, 255), 7)
    grow = ease_out((t - 0.45) / 0.9)
    tall = 530
    pen.rect((210, base - tall / 30, 440, base), fill=(*NILE, 255), outline=(*INK, 255), width=4)
    top = base - lerp(tall / 30, tall, grow)
    pen.rect((640, top, 870, base), fill=(*TERRACOTTA, 255), outline=(*INK, 255), width=4)
    img = img.reduce(SS)
    d = ImageDraw.Draw(img)
    d.text((540, 340), "IRIDIUM", font=font("serif", 110), anchor="mm", fill=INK)
    d.text((540, 425), "level compared with usual", font=font("italic", 42), anchor="mm", fill=INK)
    d.text((325, base - tall / 30 - 55), "1×", font=font("serif", 70), anchor="mm", fill=INK)
    number = int(round(lerp(1, 30, grow)))
    shadowed_text(img, (755, top - 62), f"≈{number}×", font("serif", 96), TERRACOTTA, shadow=0, blur=1)
    d = ImageDraw.Draw(img)
    d.text((325, base + 50), "USUAL", font=font("serif", 44), anchor="mm", fill=INK)
    d.text((755, base + 50), "CLAY LAYER", font=font("serif", 44), anchor="mm", fill=INK)
    chip(img, (540, 215), "ITALY · STUDY PUBLISHED 1980", size=34)
    return img


@lru_cache(maxsize=1)
def asteroid_sprite():
    """NASA's Bennu mosaic with the black sky made transparent."""
    im = Image.open(IMAGES / "bennu.jpg").convert("RGB")
    solid = im.convert("L").point(lambda v: 255 if v > 14 else 0).filter(ImageFilter.MedianFilter(5))
    solid = solid.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.MinFilter(9))
    padded = Image.new("L", (im.width + 2, im.height + 2), 0)
    padded.paste(solid, (1, 1))
    ImageDraw.floodfill(padded, (0, 0), 128)
    alpha = padded.crop((1, 1, im.width + 1, im.height + 1)).point(lambda v: 0 if v == 128 else 255)
    alpha = alpha.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.9))
    out = im.convert("RGBA")
    out.putalpha(alpha)
    return out.crop(alpha.getbbox())


def place_asteroid(img, centre, width, angle):
    rock = asteroid_sprite()
    rock = rock.resize((width, int(width * rock.height / rock.width)), Image.LANCZOS)
    rock = rock.rotate(angle, Image.BICUBIC, expand=True)
    warm = np.asarray(rock, np.float32) * [1.04, 0.95, 0.85, 1.0]
    rock = Image.fromarray(np.clip(warm, 0, 255).astype(np.uint8), "RGBA")
    img.paste(rock, (int(centre[0] - rock.width / 2), int(centre[1] - rock.height / 2)), rock)


@lru_cache(maxsize=1)
def iridium_card():
    im = Image.open(IMAGES / "iridium.jpg").convert("RGB")
    im.thumbnail((430, 390), Image.LANCZOS)
    card = Image.new("RGBA", (im.width + 24, im.height + 78), (*CREAM, 255))
    card.paste(im, (12, 12))
    d = ImageDraw.Draw(card)
    d.text((card.width / 2, im.height + 45), "Iridium, element 77", font=font("italic", 30), anchor="mm", fill=INK)
    d.rectangle((0, 0, card.width - 1, card.height - 1), outline=GOLD, width=4)
    return card


def asteroid_iridium(p, t):
    img = starfield().copy()
    e = drift(p)
    place_asteroid(img, (int(lerp(700, 630, e)), int(lerp(920, 960, e))), int(lerp(560, 650, e)), lerp(-8, 9, e))
    card = iridium_card()
    a = ease_out(t / 0.3)
    paste_alpha(img, card, (70, 280 - 20 * (1 - a)), a)
    b = ease_out((t - 1.0) / 0.35)
    chip(img, (740, 400), "MORE COMMON", alpha=b, size=40, fill=TERRACOTTA)
    chip(img, (740, 485), "IN ASTEROIDS", alpha=b, size=40, fill=TERRACOTTA)
    chip(img, (540, 1180), "Example shown: asteroid Bennu (NASA)", size=28)
    return img


def size_scene(p, t):
    """Asteroid width against Everest's height above sea level, both at 52 px per km."""
    km = 52
    sea = 1100
    img = vertical_gradient((W, H), [(0, (28, 17, 20)), (0.4, (112, 56, 36)), (sea / H, (232, 150, 78)),
                                     (1, (120, 76, 42))])
    big = canvas2x(img)
    pen = Pen(big)
    peak = sea - 8.85 * km
    ridge = [(20, sea), (95, sea - 130), (150, sea - 178), (205, sea - 300), (252, sea - 318), (330, peak),
             (368, peak + 96), (412, peak + 120), (462, sea - 205), (515, sea - 118), (575, sea)]
    pen.poly(ridge, fill=(74, 52, 48, 255))
    pen.poly([(252, sea - 318), (330, peak), (368, peak + 96), (342, peak + 76), (322, peak + 128),
              (298, peak + 92), (274, peak + 136)], fill=(244, 232, 214, 255))
    pen.rect((0, sea, W, H), fill=(38, 74, 88, 255))
    pen.line([(0, sea), (W, sea)], (*CREAM, 255), 5)
    a = ease_out(t / 0.6)
    width = 10 * km
    cx, cy = 790 + 260 * (1 - a), sea - width / 2 - 30 - 240 * (1 - a)
    big_img = big.reduce(SS)
    place_asteroid(big_img, (int(cx), int(cy)), width, lerp(-6, 6, p))
    big = canvas2x(big_img)
    pen = Pen(big)
    m = ease_out((t - 0.55) / 0.4)
    if m > 0:
        y = sea - width - 80
        x0, x1 = 790 - width / 2 * m, 790 + width / 2 * m
        pen.line([(x0, y), (x1, y)], (*AMBER, 255), 8)
        for x in (x0, x1):
            pen.line([(x, y - 26), (x, y + 26)], (*AMBER, 255), 8)
        pen.line([(48, sea), (48, sea - 8.85 * km * m)], (*CREAM, 255), 6)
        pen.line([(26, sea - 8.85 * km * m), (330, sea - 8.85 * km * m)], (*CREAM, 130), 3)
    img = big.reduce(SS)
    chip(img, (770, sea - width - 165), "ASTEROID ≈ 10 KM", alpha=m, size=48, fill=TERRACOTTA)
    chip(img, (290, sea + 60), "Everest: 8.8 km above sea level", alpha=m, size=29)
    chip(img, (540, 215), "SCALE COMPARISON · SHAPE: ASTEROID BENNU", size=30)
    return img


# --------------------------------------------------------------------------- after the impact

def branch(pen, x, y, angle, length, width, depth, colour):
    x1, y1 = x + math.cos(angle) * length, y - math.sin(angle) * length
    pen.line([(x, y), (x1, y1)], colour, width)
    if depth:
        for turn, shrink in ((0.52, 0.72), (-0.44, 0.66)):
            branch(pen, x1, y1, angle + turn, length * shrink, width * 0.66, depth - 1, colour)


@lru_cache(maxsize=1)
def winter_background():
    img = vertical_gradient((W, H), [(0, (24, 24, 32)), (0.3, (74, 74, 86)), (0.52, (150, 146, 146)),
                                     (0.56, (126, 128, 134)), (1, (30, 30, 38))])
    glow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(glow).ellipse((620, 470, 780, 630), fill=125)
    img = Image.composite(Image.new("RGB", (W, H), (226, 196, 160)), img, glow.filter(ImageFilter.GaussianBlur(34)))
    big = canvas2x(img)
    pen = Pen(big)
    pen.poly([(0, 1060), (170, 950), (330, 1030), (560, 920), (790, 1040), (930, 975), (1080, 1050),
              (1080, 1920), (0, 1920)], fill=(72, 74, 84, 255))
    pen.poly([(0, 1180), (260, 1105), (520, 1170), (820, 1095), (1080, 1175), (1080, 1920), (0, 1920)],
             fill=(150, 154, 166, 255))
    pen.poly([(0, 1320), (390, 1250), (700, 1330), (1080, 1270), (1080, 1920), (0, 1920)],
             fill=(100, 103, 116, 255))
    for x, y, size, lean in ((150, 1215, 190, 0.06), (930, 1190, 235, -0.1), (380, 1130, 95, 0.0),
                             (720, 1125, 70, 0.08)):
        branch(pen, x, y, math.pi / 2 + lean, size, size * 0.14, 5, (30, 24, 26, 255))
    return big.reduce(SS)


def frost_scene(p, t):
    img = zoomed(winter_background(), p, 1.0, 1.09, cy=1000)
    big = canvas2x(img)
    pen = Pen(big)
    rng = np.random.default_rng(12)
    for x, y, r, speed in zip(rng.uniform(0, W, 170), rng.uniform(0, H, 170), rng.uniform(2, 6, 170),
                              rng.uniform(90, 260, 170)):
        yy = (y + speed * t) % H
        pen.ellipse((x + 24 * math.sin(t * 1.7 + y)) % W, yy, r, fill=(232, 238, 246, 190))
    pen.rect((482, 520, 556, 905), fill=(*CREAM, 255), outline=(*DARK, 255), width=5, radius=37)
    pen.ellipse(519, 930, 70, fill=(*CREAM, 255), outline=(*DARK, 255), width=5)
    pen.ellipse(519, 930, 48, fill=(*NILE, 255))
    level = lerp(570, 830, smooth(p * 1.25))
    pen.rect((502, level, 536, 920), fill=(*NILE, 255), radius=10)
    for i in range(6):
        pen.line([(566, 590 + i * 52), (592, 590 + i * 52)], (*CREAM, 255), 6)
    img = big.reduce(SS)
    chip(img, (540, 355), "A COLDER PLANET", alpha=ease_out(t / 0.35), size=62, fill=TERRACOTTA)
    label_tag(img)
    return img


def leaf_shape(cx, cy, length, half):
    top, bottom = [], []
    for i in range(41):
        f = i / 40
        x = cx - length / 2 + length * f
        spread = half * math.sin(math.pi * f ** 0.8) * (1 - 0.15 * f)
        top.append((x, cy - spread - 50 * (f - 0.5)))
        bottom.append((x, cy + spread - 50 * (f - 0.5)))
    return top + bottom[::-1]


def leaf_scene(p, t):
    dim = smooth(p * 1.2)
    img = canvas2x(vertical_gradient((W, H), [(0, (66, 40, 28)), (0.5, (38, 24, 20)), (1, (16, 11, 9))]))
    pen = Pen(img)
    for i in range(7):
        x = 130 + i * 140
        reach = lerp(760, 330, clamp(dim * 1.25 - (i % 3) * 0.08))
        pen.line([(x + 90, 250), (x + 90 - (reach - 250) * 0.22, reach)],
                 (255, 196, 80, int(lerp(230, 60, dim))), 13)
    # dust band that the light does not get through
    for n in range(260):
        rng = np.random.default_rng(1000 + n)
        x = (rng.uniform(0, W) + t * rng.uniform(15, 55)) % W
        y = rng.normal(565, 55)
        pen.ellipse(x, y, rng.uniform(8, 30) * lerp(0.45, 1.0, dim), fill=(112, 84, 62, int(150 * lerp(0.5, 1, dim))))
    green = tuple(int(lerp(a, b, dim)) for a, b in zip((104, 150, 62), (108, 96, 72)))
    leaf = leaf_shape(540, 870, 640, 200)
    pen.poly(leaf, fill=(*green, 255), outline=(*CREAM, 255), width=5)
    pen.line([(190, 895), (850, 843)], (*CREAM, 230), 7)
    for i in range(1, 6):
        f = i / 6.4
        x, y = lerp(230, 850, f), lerp(892, 843, f)
        pen.line([(x, y), (x + 90, y - 120 * math.sin(math.pi * f))], (*CREAM, 170), 4)
        pen.line([(x, y), (x + 90, y + 112 * math.sin(math.pi * f))], (*CREAM, 170), 4)
    img = img.reduce(SS)
    chip(img, (540, 215), "COMPUTER MODEL · STUDY OF 2023", size=34)
    a = ease_out((t - 0.55) / 0.4)
    chip(img, (540, 1160), "PHOTOSYNTHESIS STALLS", alpha=a, size=54, fill=TERRACOTTA)
    return img


def years_scene(p, t):
    img = canvas2x(parchment((W, H), base=(48, 31, 22), seed=91, strength=0.8))
    pen = Pen(img)
    filled = 22 * ease_out(t / 1.1)
    for i in range(24):
        x, y = 150 + (i % 6) * 135, 640 + (i // 6) * 135
        on = clamp(filled - i)
        pen.rect((x, y, x + 105, y + 105), fill=(30, 20, 15, 255), radius=16)
        if on > 0:
            pen.rect((x, y, x + 105, y + 105), fill=(*TERRACOTTA, int(255 * on)), radius=16)
        pen.rect((x, y, x + 105, y + 105), outline=(*GOLD, 255), width=4, radius=16)
    img = img.reduce(SS)
    shadowed_text(img, (540, 400), "ALMOST", font("serif", 78), CREAM, stroke=3)
    shadowed_text(img, (540, 505), "2 YEARS", font("serif", 130), AMBER, stroke=4)
    chip(img, (540, 215), "ONE MODEL’S ESTIMATE", size=34)
    shadowed_text(img, (540, 1215), "each square = one month", font("italic", 36), CREAM)
    return img


def species_scene(p, t):
    img = canvas2x(board_background())
    pen = Pen(img)
    rng = np.random.default_rng(75)
    order = rng.permutation(100)
    gone = int(75 * smooth((t - 0.35) / 1.4))
    lost = set(order[:gone].tolist())
    for i in range(100):
        x, y = 252 + (i % 10) * 64, 535 + (i // 10) * 64
        if i in lost:
            pen.ellipse(x, y, 22, outline=(120, 96, 72, 130), width=4)
        else:
            pen.ellipse(x, y, 25, fill=(*TERRACOTTA, 255), outline=(*INK, 255), width=3)
    img = img.reduce(SS)
    d = ImageDraw.Draw(img)
    d.text((540, 330), "ABOUT 3 IN 4", font=font("serif", 112), anchor="mm", fill=INK)
    d.text((540, 430), "species died out", font=font("italic", 52), anchor="mm", fill=INK)
    chip(img, (540, 215), "ESTIMATE · EACH DOT = 1%", size=34)
    return img
