"""Generate the Chronorae identity: icon, logo lockups, banner, watermark, brand sheet.

All artwork is drawn from the geometry below, so SVG and PNG files match.
Usage:  python brand.py        (needs pillow, numpy, fonttools)
"""
import io
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "fonts"

COLOURS = {
    "Night Umber": "#180F09",
    "Clay": "#3A2214",
    "Terracotta": "#B64A26",
    "Sun Amber": "#FFB730",
    "Old Gold": "#C99E54",
    "Parchment": "#EAD5AA",
    "Linen": "#FFF4DE",
    "Nile": "#347080",
}
NIGHT, CLAY, TERRA, AMBER, GOLD, PARCH, LINEN, NILE = COLOURS.values()
NAME = "CHRONORAE"
TAGLINE = "FOLLOW THE EVIDENCE THROUGH TIME"
DISPLAY, BODY = ("Cinzel-variable.ttf", 700), ("SourceSans3-variable.ttf", 600)


def rgb(colour, alpha=255):
    return tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5)) + (alpha,)


# --------------------------------------------------------------------------- the mark
# Drawn on a 1000 x 1000 grid. An open "C" is a time dial, the monument inside is the
# subject, and the sun in the opening marks the moment being examined.

CX = CY = 500
R_OUT, R_IN = 340, 245
GAP = 38  # half-angle of the opening, degrees
TICKS = range(60, 301, 30)
SUN = (792, 500, 54)
FACE_LIGHT = [(500, 350), (336, 630), (540, 630)]
FACE_SHADE = [(500, 350), (540, 630), (664, 630)]

SCHEMES = {
    "dark": dict(ring=AMBER, notch=NIGHT, light=LINEN, shade=TERRA, sun=TERRA),
    "light": dict(ring=TERRA, notch=PARCH, light=NIGHT, shade="#7A5230", sun="#E08E12"),
    "cream": dict(ring=LINEN, notch=None, light=LINEN, shade=GOLD, sun=LINEN),
    "ink": dict(ring=NIGHT, notch=None, light=NIGHT, shade="#6B4A33", sun=NIGHT),
}


def polar(radius, degrees):
    a = math.radians(degrees)
    return (CX + radius * math.cos(a), CY + radius * math.sin(a))


def notch_polygon(angle):
    a = math.radians(angle)
    side = (-math.sin(a) * 5.5, math.cos(a) * 5.5)
    inner, outer = polar(R_OUT - 38, angle), polar(R_OUT + 3, angle)
    return [(inner[0] + side[0], inner[1] + side[1]), (outer[0] + side[0], outer[1] + side[1]),
            (outer[0] - side[0], outer[1] - side[1]), (inner[0] - side[0], inner[1] - side[1])]


def mark_svg_group(scheme, notches=True):
    c = SCHEMES[scheme]
    p = lambda pt: f"{pt[0]:.2f} {pt[1]:.2f}"
    poly = lambda pts, fill: f'<polygon points="{" ".join(f"{x:.2f},{y:.2f}" for x, y in pts)}" fill="{fill}"/>'
    ring = (f'M {p(polar(R_OUT, GAP))} A {R_OUT} {R_OUT} 0 1 1 {p(polar(R_OUT, -GAP))} '
            f'L {p(polar(R_IN, -GAP))} A {R_IN} {R_IN} 0 1 0 {p(polar(R_IN, GAP))} Z')
    out = [f'<path d="{ring}" fill="{c["ring"]}"/>']
    if notches and c["notch"]:
        out += [poly(notch_polygon(a), c["notch"]) for a in TICKS]
    out += [poly(FACE_LIGHT, c["light"]), poly(FACE_SHADE, c["shade"]),
            f'<circle cx="{SUN[0]}" cy="{SUN[1]}" r="{SUN[2]}" fill="{c["sun"]}"/>']
    return "\n".join(out)


def mark_png(size, scheme, notches=True):
    """Transparent RGBA rendering of the full 1000 x 1000 grid."""
    c = SCHEMES[scheme]
    big = size * 4
    k = big / 1000
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    s = lambda pts: [(x * k, y * k) for x, y in pts]
    arc = [GAP + (360 - 2 * GAP) * i / 360 for i in range(361)]
    d.polygon(s([polar(R_OUT, a) for a in arc] + [polar(R_IN, a) for a in reversed(arc)]), fill=rgb(c["ring"]))
    if notches and c["notch"]:
        for a in TICKS:
            d.polygon(s(notch_polygon(a)), fill=rgb(c["notch"]))
    d.polygon(s(FACE_LIGHT), fill=rgb(c["light"]))
    d.polygon(s(FACE_SHADE), fill=rgb(c["shade"]))
    x, y, r = SUN
    d.ellipse([(x - r) * k, (y - r) * k, (x + r) * k, (y + r) * k], fill=rgb(c["sun"]))
    return img.resize((size, size), Image.LANCZOS)


def radial(size, centre_colour, edge_colour, centre=(0.5, 0.46), spread=0.72):
    yy, xx = np.mgrid[0:size[1], 0:size[0]].astype(np.float32)
    d = np.hypot((xx - centre[0] * size[0]) / size[0], (yy - centre[1] * size[1]) / size[1]) / spread
    t = np.clip(d, 0, 1)[..., None]
    t = t * t * (3 - 2 * t)
    arr = np.array(rgb(centre_colour)[:3]) * (1 - t) + np.array(rgb(edge_colour)[:3]) * t
    arr += np.random.default_rng(3).uniform(-1.2, 1.2, (size[1], size[0], 1))
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert("RGBA")


def icon(size, scheme):
    bg = radial((size, size), CLAY, NIGHT) if scheme == "dark" else radial((size, size), "#F6E8C8", "#DDBF8A")
    bg.alpha_composite(mark_png(size, scheme, notches=size >= 200))
    return bg.convert("RGB")


def icon_svg(scheme):
    inner, outer = (CLAY, NIGHT) if scheme == "dark" else ("#F6E8C8", "#DDBF8A")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 1000" width="1000" height="1000">\n'
            f'<defs><radialGradient id="bg" cx="50%" cy="46%" r="72%"><stop offset="0" stop-color="{inner}"/>'
            f'<stop offset="1" stop-color="{outer}"/></radialGradient></defs>\n'
            f'<rect width="1000" height="1000" fill="url(#bg)"/>\n{mark_svg_group(scheme)}\n</svg>\n')


# --------------------------------------------------------------------------- type

@lru_cache(maxsize=None)
def outline_font(face):
    file, weight = face
    # Instanced in memory only, to read glyph outlines; the font files are not altered.
    static = instancer.instantiateVariableFont(TTFont(FONTS / file), {"wght": weight})
    buffer = io.BytesIO()
    static.save(buffer)
    buffer.seek(0)
    return TTFont(buffer)


@lru_cache(maxsize=None)
def raster_font(face, size):
    f = ImageFont.truetype(str(FONTS / face[0]), size)
    f.set_variation_by_axes([face[1]])
    return f


def layout(text, face, size, tracking):
    """Return [(character, x offset)] and the total width; tracking is in em."""
    font = outline_font(face)
    cmap, metrics = font.getBestCmap(), font["hmtx"]
    unit = size / font["head"].unitsPerEm
    x, placed = 0.0, []
    for ch in text:
        placed.append((ch, x))
        x += metrics[cmap[ord(ch)]][0] * unit + tracking * size
    return placed, x - tracking * size


def cap_height(face, size):
    font = outline_font(face)
    return font["OS/2"].sCapHeight * size / font["head"].unitsPerEm


def text_png(draw, x, baseline, text, face, size, tracking, colour):
    f = raster_font(face, int(round(size)))
    for ch, dx in layout(text, face, size, tracking)[0]:
        draw.text((x + dx, baseline), ch, font=f, anchor="ls", fill=rgb(colour))


def text_svg(x, baseline, text, face, size, tracking, colour):
    font = outline_font(face)
    glyphs, cmap = font.getGlyphSet(), font.getBestCmap()
    unit = size / font["head"].unitsPerEm
    paths = []
    for ch, dx in layout(text, face, size, tracking)[0]:
        pen = SVGPathPen(glyphs)
        glyphs[cmap[ord(ch)]].draw(TransformPen(pen, (unit, 0, 0, -unit, x + dx, baseline)))
        if pen.getCommands():
            paths.append(pen.getCommands())
    return f'<path d="{" ".join(paths)}" fill="{colour}"/>'


# --------------------------------------------------------------------------- lockups

def lockup_spec(kind):
    """Positions in a design-unit canvas shared by the SVG and PNG outputs."""
    name_size, tag_size = 200, 62
    name_w = layout(NAME, DISPLAY, name_size, 0.05)[1]
    tracking = 0.16
    base_w = layout(TAGLINE, BODY, tag_size, tracking)[1]
    tag_size *= min(1.0, name_w / base_w)
    tag_w = layout(TAGLINE, BODY, tag_size, tracking)[1]
    if kind == "horizontal":
        mark = 460  # size of the mark's 1000-unit grid
        text_x = 40 + mark * 0.844 + 75
        width, height = int(text_x + name_w + 60), 440
        return dict(size=(width, height), mark=(40 - mark * 0.16, 220 - mark / 2, mark),
                    name=(text_x, 232, name_size), tag=(text_x + (name_w - tag_w) / 2, 340, tag_size))
    width, mark = int(name_w + 140), 720
    return dict(size=(width, 1000), mark=(width / 2 - mark * 0.502, -60, mark),
                name=(70, 800, name_size), tag=((width - tag_w) / 2, 915, tag_size))


def write_lockup(kind, tone):
    spec = lockup_spec(kind)
    scheme, name_colour, tag_colour = (("dark", LINEN, AMBER) if tone == "on_dark"
                                       else ("light", NIGHT, TERRA))
    if tone == "on_light":
        SCHEMES["light"]["notch"] = None  # transparent files have no paper behind the notches
    w, h = spec["size"]
    mx, my, ms = spec["mark"]
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">',
           f'<g transform="translate({mx:.2f} {my:.2f}) scale({ms / 1000:.4f})">',
           mark_svg_group(scheme), "</g>",
           text_svg(*spec["name"][:2], NAME, DISPLAY, spec["name"][2], 0.05, name_colour),
           text_svg(*spec["tag"][:2], TAGLINE, BODY, spec["tag"][2], 0.16, tag_colour), "</svg>"]
    (ROOT / "logo" / f"lockup_{kind}_{tone}.svg").write_text("\n".join(svg), encoding="utf-8")
    scale = 2
    img = Image.new("RGBA", (w * scale, h * scale), (0, 0, 0, 0))
    layer = mark_png(int(ms * scale), scheme)
    img.paste(layer, (int(mx * scale), int(my * scale)), layer)
    d = ImageDraw.Draw(img)
    for key, text, face, tracking, colour in (("name", NAME, DISPLAY, 0.05, name_colour),
                                             ("tag", TAGLINE, BODY, 0.16, tag_colour)):
        x, base, size = spec[key]
        text_png(d, x * scale, base * scale, text, face, size * scale, tracking, colour)
    img.save(ROOT / "logo" / f"lockup_{kind}_{tone}.png", optimize=True)
    SCHEMES["light"]["notch"] = PARCH
    return img


# --------------------------------------------------------------------------- banner

BW, BH = 2560, 1440
SAFE = (507, 508, 2053, 931)
BASE = 898  # ground line for the monuments


def banner():
    S = 2
    ys = np.linspace(0, BH, BH)
    stops = [(0, "#100905"), (430, "#1E1109"), (700, "#35190D"), (BASE, "#9A4A20"),
             (BASE + 2, "#241309"), (BH, "#0E0704")]
    cols = np.stack([np.interp(ys, [s[0] for s in stops], [rgb(s[1])[i] for s in stops])
                     for i in range(3)], axis=1)
    sky = np.repeat(cols[:, None, :], BW, axis=1)
    sky += np.random.default_rng(11).uniform(-1.5, 1.5, (BH, BW, 1))
    img = Image.fromarray(np.clip(sky, 0, 255).astype(np.uint8)).convert("RGBA")

    lines = Image.new("RGBA", (BW * S, BH * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(lines)

    def line(pts, colour, width, alpha=255):
        d.line([(x * S, y * S) for x, y in pts], fill=rgb(colour, alpha), width=max(1, int(width * S)),
               joint="curve")

    def poly(pts, colour, alpha=255):
        d.polygon([(x * S, y * S) for x, y in pts], fill=rgb(colour, alpha))

    def circle(x, y, r, colour=None, outline=None, width=1, alpha=255):
        d.ellipse([(x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S],
                  fill=rgb(colour, alpha) if colour else None,
                  outline=rgb(outline, alpha) if outline else None, width=int(width * S))

    # old-chart linework: graticule, rhumb lines and two compass roses
    for x in range(80, BW, 240):
        bend = (x - BW / 2) * 0.09
        line([(x + bend * ((y - 720) / 720) ** 2, y) for y in range(0, BASE, 30)], PARCH, 1.5, 17)
    for y in range(90, BASE - 60, 190):
        line([(x, y + 46 * ((x - BW / 2) / (BW / 2)) ** 2) for x in range(0, BW + 40, 40)], PARCH, 1.5, 17)
    for cx, cy, r in ((2190, 250, 150), (430, 1340, 70)):
        for i in range(16):
            a = i * math.pi / 8
            line([(cx, cy), (cx + math.cos(a) * 760, cy + math.sin(a) * 760)], GOLD, 1.2, 20)
        for rr, al in ((r, 80), (r * 0.8, 50)):
            circle(cx, cy, rr, outline=GOLD, width=2, alpha=al)
        for i in range(8):
            a = i * math.pi / 4 - math.pi / 2
            long = r * (1.14 if i % 2 == 0 else 0.72)
            tip = (cx + math.cos(a) * long, cy + math.sin(a) * long)
            side = lambda s: (cx + math.cos(a + s) * r * 0.17, cy + math.sin(a + s) * r * 0.17)
            poly([(cx, cy), side(-math.pi / 4), tip], GOLD, 120)
            poly([(cx, cy), side(math.pi / 4), tip], GOLD, 55)

    dark, rim = "#160B05", "#4A2010"

    def box(x0, y0, x1, y1, colour=dark):
        poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], colour)

    # left: pyramids and an obelisk
    for apex, half, top in ((205, 185, 640), (372, 105, 752)):
        poly([(apex - half, BASE), (apex, top), (apex + half, BASE)], dark)
        poly([(apex, top), (apex + half, BASE), (apex + half * 0.24, BASE)], rim)
    poly([(432, BASE), (440, 668), (452, 640), (464, 668), (472, BASE)], dark)
    # right: Greek temple
    box(2084, BASE - 18, 2296, BASE)
    box(2096, BASE - 32, 2284, BASE - 18)
    for i in range(5):
        x = 2108 + i * 39
        box(x, 762, x + 18, BASE - 30)
        box(x - 5, 754, x + 23, 766)
    box(2094, 732, 2286, 756)
    poly([(2086, 734), (2190, 678), (2294, 734)], dark)
    # pagoda
    for i in range(4):
        y = BASE - i * 58
        half = 66 - i * 11
        box(2372 - half * 0.55, y - 50, 2372 + half * 0.55, y)
        poly([(2372 - half - 14, y - 40), (2372 - half * 0.5, y - 66), (2372 + half * 0.5, y - 66),
              (2372 + half + 14, y - 40), (2372 + half * 0.6, y - 48), (2372 - half * 0.6, y - 48)], dark)
    line([(2372, BASE - 240), (2372, BASE - 288)], dark, 6)
    # castle tower
    box(2462, 724, 2532, BASE)
    box(2452, 704, 2542, 732)
    for x in range(2452, 2542, 35):
        box(x, 682, x + 20, 706)
    box(2489, 770, 2505, 806, "#9A4A20")
    box(2425, 828, 2468, BASE)
    for x in (2425, 2447):
        box(x, 814, x + 11, 830)

    # timeline along the ground
    line([(0, BASE + 14), (BW, BASE + 14)], GOLD, 3, 220)
    for x in range(40, BW, 40):
        major = x % 200 == 80
        line([(x, BASE + 14), (x, BASE + (30 if major else 22))], GOLD, 3 if major else 2, 200)
    # dashed route with way-points (seen on TV layouts)
    ctrl = [(-40, 1250), (260, 1130), (620, 1215), (980, 1085), (1360, 1170), (1720, 1065),
            (2080, 1190), (2340, 1085), (2600, 1150)]
    route = []
    for i in range(len(ctrl) - 1):
        p0, p1, p2, p3 = ctrl[max(i - 1, 0)], ctrl[i], ctrl[i + 1], ctrl[min(i + 2, len(ctrl) - 1)]
        for j in range(40):
            t = j / 40
            route.append(tuple(0.5 * (2 * p1[k] + (-p0[k] + p2[k]) * t
                                      + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t * t
                                      + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t ** 3) for k in (0, 1)))
    for i in range(0, len(route) - 6, 10):
        line(route[i:i + 6], TERRA, 8)
    for x, y in ctrl[1:-1]:
        circle(x, y, 19, colour=LINEN)
        circle(x, y, 11, colour=TERRA)
    img.alpha_composite(lines.resize((BW, BH), Image.LANCZOS))

    # lockup, centred in the safe area
    mark_size, gap, tracking = 440, 62, 0.05
    mark_w = mark_size * 0.684
    size = 188.0
    available = (SAFE[2] - SAFE[0]) - 130 - mark_w - gap
    size *= min(1.0, available / layout(NAME, DISPLAY, size, tracking)[1])
    name_w = layout(NAME, DISPLAY, size, tracking)[1]
    left = BW / 2 - (mark_w + gap + name_w) / 2
    text_x = left + mark_w + gap
    cap = cap_height(DISPLAY, size)
    tag_size = 66.0
    tag_size *= min(1.0, name_w / layout(TAGLINE, BODY, tag_size, 0.1)[1])
    tag_w = layout(TAGLINE, BODY, tag_size, 0.1)[1]
    centre_y = 706
    name_base = centre_y - 38 + cap / 2
    tag_base = name_base + 98
    text = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
    mark = mark_png(mark_size, "dark")
    text.paste(mark, (int(left - mark_size * 0.16), int(centre_y - mark_size / 2)), mark)
    d2 = ImageDraw.Draw(text)
    text_png(d2, text_x, name_base, NAME, DISPLAY, size, tracking, LINEN)
    text_png(d2, text_x + (name_w - tag_w) / 2, tag_base, TAGLINE, BODY, tag_size, 0.1, AMBER)
    soft = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
    soft.paste((8, 4, 2, 255), (0, 10), text.getchannel("A").point(lambda v: v * 3 // 4))
    img.alpha_composite(soft.filter(ImageFilter.GaussianBlur(14)))
    img.alpha_composite(text)
    bounds = text.getchannel("A").getbbox()
    assert (bounds[0] >= SAFE[0] and bounds[1] >= SAFE[1] and bounds[2] <= SAFE[2]
            and bounds[3] <= SAFE[3]), f"lockup {bounds} leaves the safe area {SAFE}"
    return img.convert("RGB"), bounds


# --------------------------------------------------------------------------- sheet

def circle_crop(im, size):
    im = im.resize((size, size), Image.LANCZOS).convert("RGBA")
    mask = Image.new("L", (size * 4, size * 4), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size * 4 - 1, size * 4 - 1), fill=255)
    im.putalpha(mask.resize((size, size), Image.LANCZOS))
    return im


def sheet(banner_img, on_dark, on_light):
    W, H = 2000, 2840
    img = Image.new("RGBA", (W, H), rgb("#F3E7CD"))
    d = ImageDraw.Draw(img)

    def label(y, text):
        text_png(d, 100, y, text, BODY, 38, 0.2, TERRA)
        d.line((100, y + 22, W - 100, y + 22), fill=rgb(GOLD), width=3)

    def fit(im, width):
        return im.resize((width, int(im.height * width / im.width)), Image.LANCZOS)

    label(100, "LOGO")
    d.rectangle((100, 150, 995, 520), fill=rgb(NIGHT))
    d.rectangle((1005, 150, 1900, 520), fill=rgb(PARCH))
    for art, x in ((on_dark, 140), (on_light, 1045)):
        small = fit(art, 815)
        img.alpha_composite(small, (x, 335 - small.height // 2))

    label(630, "CHANNEL ICON")
    dark, light = icon(1024, "dark"), icon(1024, "light")
    x = 100
    for im, size in ((dark, 440), (light, 440), (dark, 196), (dark, 98), (dark, 48)):
        img.alpha_composite(circle_crop(im, size), (x, 890 - size // 2))
        text_png(d, x, 1165, f"{size} px", BODY, 30, 0.02, CLAY)
        x += size + 80

    label(1260, "BANNER: FULL (TV)")
    img.alpha_composite(fit(banner_img, 1130).convert("RGBA"), (100, 1305))
    text_png(d, 1290, 1360, "Desktop crop", BODY, 32, 0.02, CLAY)
    img.alpha_composite(fit(banner_img.crop((0, 508, 2560, 931)), 610).convert("RGBA"), (1290, 1385))
    text_png(d, 1290, 1570, "Phone crop (safe area)", BODY, 32, 0.02, CLAY)
    img.alpha_composite(fit(banner_img.crop(SAFE), 610).convert("RGBA"), (1290, 1595))

    label(2040, "COLOUR")
    for i, (name, value) in enumerate(COLOURS.items()):
        x = 100 + i * 228
        d.rounded_rectangle((x, 2090, x + 204, 2260), 16, fill=rgb(value), outline=rgb(CLAY), width=2)
        text_png(d, x, 2305, name, BODY, 30, 0.0, NIGHT)
        text_png(d, x, 2345, value, BODY, 28, 0.04, CLAY)

    label(2450, "TYPE")
    text_png(d, 100, 2570, "CINZEL BOLD", DISPLAY, 86, 0.05, NIGHT)
    text_png(d, 100, 2625, "Name, titles and date cards", BODY, 34, 0.02, CLAY)
    text_png(d, 1050, 2565, "Source Sans 3 SemiBold", BODY, 70, 0.0, NIGHT)
    text_png(d, 1050, 2625, "Tagline, labels, descriptions  ·  0123456789", BODY, 34, 0.02, CLAY)
    text_png(d, 100, 2760, "Open ring = time dial   ·   Monument = the subject   ·   Sun = the moment examined",
             BODY, 36, 0.02, TERRA)
    img.convert("RGB").save(ROOT / "brand_sheet.png", optimize=True)


def main():
    for folder in ("icon", "banner", "logo", "watermark"):
        (ROOT / folder).mkdir(exist_ok=True)

    for scheme, suffix in (("dark", ""), ("light", "_light")):
        icon(800, scheme).save(ROOT / "icon" / f"icon{suffix}_800.png", optimize=True)
        icon(2048, scheme).save(ROOT / "icon" / f"icon{suffix}_2048.png", optimize=True)
        (ROOT / "icon" / f"icon{suffix}.svg").write_text(icon_svg(scheme), encoding="utf-8")
    for scheme in ("cream", "ink"):
        mark_png(2048, scheme).save(ROOT / "icon" / f"mark_{scheme}_transparent.png", optimize=True)
        (ROOT / "icon" / f"mark_{scheme}.svg").write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 1000" width="1000" height="1000">\n'
            f"{mark_svg_group(scheme)}\n</svg>\n", encoding="utf-8")

    lockups = {(k, t): write_lockup(k, t) for k in ("horizontal", "stacked") for t in ("on_dark", "on_light")}

    art, bounds = banner()
    art.save(ROOT / "banner" / "banner_2560x1440.png", optimize=True)
    guide = art.convert("RGBA")
    veil = Image.new("RGBA", guide.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(veil)
    d.rectangle((0, 508, BW - 1, 931), outline=(80, 200, 255, 255), width=4)
    d.rectangle(SAFE, outline=(90, 255, 120, 255), width=5)
    d.text((SAFE[0] + 14, SAFE[1] - 44), "safe area (all devices)", font=raster_font(BODY, 34),
           fill=(90, 255, 120, 255))
    d.text((20, 462), "desktop strip", font=raster_font(BODY, 34), fill=(80, 200, 255, 255))
    guide.alpha_composite(veil)
    guide.convert("RGB").resize((1280, 720), Image.LANCZOS).save(ROOT / "banner" / "safe_area_check.jpg",
                                                                  quality=90)

    # watermark: the mark on a dark disc, transparent corners
    disc = circle_crop(radial((600, 600), CLAY, NIGHT), 600)
    big = mark_png(720, "dark", notches=False)
    disc.alpha_composite(big, (-60, -60))
    disc.putalpha(circle_crop(disc, 600).getchannel("A"))
    disc.resize((150, 150), Image.LANCZOS).save(ROOT / "watermark" / "watermark_150.png", optimize=True)

    sheet(art, lockups[("horizontal", "on_dark")], lockups[("horizontal", "on_light")])
    print("lockup bounds inside safe area:", bounds)
    for path in sorted(ROOT.rglob("*")):
        if path.is_file() and path.suffix in (".png", ".svg", ".jpg"):
            size = ""
            if path.suffix != ".svg":
                with Image.open(path) as im:
                    size = f"{im.width}x{im.height}"
            print(f"{path.relative_to(ROOT).as_posix():44} {size:11} {path.stat().st_size / 1e6:6.2f} MB")


if __name__ == "__main__":
    main()
