"""The 3D scenes of the Megalodon video. Each scene is a function (progress 0..1, seconds) -> PIL image."""
import math

import numpy as np
from PIL import Image, ImageDraw

import scene3d as S
from common import AMBER, CREAM, DARK, H, TERRACOTTA, W, chip, clamp, ease_out, font, lerp, shadowed_text, smooth

_R = None
FOG = (0.03, 0.17, 0.24)
DEEP = (0.012, 0.075, 0.11)
MEG = 16.5          # drawn length in metres (sources give about 15 to 18 m)
GREAT_WHITE = 5.5   # about a third of that


def R():
    global _R
    if _R is None:
        _R = S.Renderer()
        for name, mesh in (("shark", S.shark_mesh()), ("shark_slim", S.shark_mesh(0.80)),
                           ("shark_bulk", S.shark_mesh(1.22)), ("sand", S.terrain_mesh()),
                           ("tooth", S.tooth_mesh()), ("bus", S.bus_mesh()), ("diver", S.diver_mesh()),
                           ("vert", S.vertebra_mesh())):
            _R.add_mesh(name, mesh)
    return _R


def shark(length, x, y, z, yaw, t, mesh="shark", mode=0, phase=0.0, alpha=1.0, pitch=0.0):
    return dict(mesh=mesh, M=S.place(x, y, z, yaw=yaw, pitch=pitch, size=length), mode=mode, swim=0.028,
                phase=t * 2.8 + phase, alpha=alpha)


def floor(y):
    return dict(mesh="sand", M=S.translate(0, y, 0), mode=1)


def shot(eye, target, fov, objects, t, **kw):
    return R().render(eye, target, fov, objects, t, **kw)


def px(eye, target, fov, point):
    return R().project(R().camera(eye, target, fov), point)


def dim_line(img, a, b, text, grow=1.0, size=46, fill=TERRACOTTA):
    """Amber measuring bar with end ticks and a label, drawn from a towards b."""
    if grow <= 0:
        return
    b = (lerp(a[0], b[0], grow), lerp(a[1], b[1], grow))
    d = ImageDraw.Draw(img)
    for colour, width in ((DARK, 14), (AMBER, 7)):
        d.line([a, b], fill=colour, width=width)
        for p in (a, b):
            d.line([(p[0], p[1] - 24), (p[0], p[1] + 24)], fill=colour, width=width)
    if grow > 0.85:
        chip(img, ((a[0] + b[0]) / 2, a[1] - 62), text, alpha=clamp((grow - 0.85) * 8), size=size, fill=fill)


def darken(img, amount):
    return Image.blend(img, Image.new("RGB", img.size, (0, 6, 10)), amount)


# --------------------------------------------------------------------------- scenes

def hook(p, t):
    """A school bus on the sea floor, a megalodon cruising above it."""
    eye, target, fov = (lerp(1.5, -1.0, p), -3.0, lerp(46, 40, drift_(p))), (0, -3.0, 0), 50
    floor_y = -7.5
    objs = [floor(floor_y),
            dict(mesh="bus", M=S.place(-0.5, floor_y + 0.02, 1.2, yaw=0), mode=3),
            shark(MEG, lerp(-1.5, 1.5, p), 3.0, 0, -4, t)]
    img = shot(eye, target, fov, objs, t, fog=0.012)
    bus_a, bus_b = px(eye, target, fov, (-0.5 - 5.5, floor_y + 4.0, 1.2)), px(eye, target, fov, (-0.5 + 5.5, floor_y + 4.0, 1.2))
    dim_line(img, bus_a, bus_b, "SCHOOL BUS ≈ 11 M", ease_out((t - 0.5) / 0.7), size=40)
    x = lerp(-1.5, 1.5, p)
    top = 3.0 + 0.12 * MEG + 1.0
    dim_line(img, px(eye, target, fov, (x - MEG / 2, top, 0)), px(eye, target, fov, (x + MEG / 2, top, 0)),
             "MEGALODON ≈ 15–18 M", ease_out((t - 1.0) / 0.7), size=40)
    return img


def drift_(p):
    return smooth(p)


def hero(p, t):
    eye, target, fov = (-24 + 6 * p, -6 + 2 * p, 16), (3, 1.5, 0), 52
    objs = [floor(-26), shark(MEG, lerp(-3, 5, p), 1.2, 0, 7, t)]
    return shot(eye, target, fov, objs, t, fog=0.017, rays=1.2)


def timeline(p, t):
    eye, target, fov = (0, 0, 0), (0, 0.05, -1), 55
    objs = [shark(MEG, lerp(-9, 9, p), -4.5, -30, 0, t)]
    img = darken(shot(eye, target, fov, objs, t, fog=0.02, particle_box=40), 0.28)
    d = ImageDraw.Draw(img)
    x0, x1, y = 110, 970, 740

    def xm(mya):
        return x0 + (25 - mya) / 25 * (x1 - x0)

    chip(img, (540, 320), "WHEN IT LIVED", alpha=ease_out(t / 0.3), size=58, fill=TERRACOTTA)
    d.rounded_rectangle((x0, y - 9, x1, y + 9), 9, fill=(24, 40, 52), outline=(120, 170, 190), width=2)
    a = ease_out((t - 0.15) / 1.6)
    right = lerp(xm(23), xm(3.6), a)
    d.rounded_rectangle((xm(23), y - 14, right, y + 14), 12, fill=AMBER, outline=DARK, width=3)
    for mya, text in ((23, "23"), (3.6, "3.6")):
        if (mya == 23) or a > 0.99:
            shadowed_text(img, (xm(mya), y - 100), text, font("serif", 96), AMBER, stroke=4)
            shadowed_text(img, (xm(mya), y - 30 - 0), "▼", font("serif", 40), CREAM, shadow=2, blur=3) if False else None
            d.polygon([(xm(mya) - 20, y - 48), (xm(mya) + 20, y - 48), (xm(mya), y - 20)], fill=CREAM)
    shadowed_text(img, (540, y + 100), "MILLION YEARS AGO", font("serif", 52), CREAM, stroke=3)
    d.line([(x1, y - 24), (x1, y + 24)], fill=CREAM, width=5)
    shadowed_text(img, (x1 - 6, y + 52), "TODAY", font("sans", 30), CREAM, anchor="rm", shadow=2, blur=3)
    return img


def ghost(p, t):
    eye, target, fov = (-6 + 5 * p, 1.0, 31), (0.5, 0.6, 0), 50
    cx, cy = lerp(-1, 1, p), 1.2
    pulse = 0.6 + 0.4 * math.sin(t * 5)
    objs = [shark(MEG, cx, cy, 0, 0, t, mode=5, alpha=1.0)]
    for i in range(7):    # a few vertebrae, drawn much larger than life
        objs.append(dict(mesh="vert", M=S.place(cx - 3.2 + i * 1.18, cy + 0.15, 0, pitch=90, size=11),
                         mode=6, glow=0.10 * pulse))
    img = shot(eye, target, fov, objs, t, fog=0.004, fog_color=DEEP, rays=0.25, light=(0.1, 0.9, 0.5), particle_box=70)
    chip(img, (540, 320), "NO COMPLETE SKELETON", alpha=ease_out(t / 0.3), size=52, fill=TERRACOTTA)
    chip(img, (540, 215), "ILLUSTRATION · TEETH AND BONES ENLARGED", size=28)
    return img


def tooth(p, t):
    eye, target, fov = (0.12, 0.17, 0.62 - 0.08 * p), (0.0, 0.085, 0), 40
    objs = [dict(mesh="tooth", M=S.place(0, 0, 0, yaw=-35 + 70 * p), mode=2)]
    img = shot(eye, target, fov, objs, t, fog=0.12, fog_color=DEEP, rays=0.5, particle_box=2.2,
               light=(0.35, 0.8, 0.45))
    a = px(eye, target, fov, (0.1, 0.0, 0.0))
    b = px(eye, target, fov, (0.1, 0.18, 0.0))
    dim_line(img, a, b, "UP TO 18 CM", ease_out((t - 0.3) / 0.8), size=44) if False else _vert_dim(img, a, b, "UP TO 18 CM", ease_out((t - 0.3) / 0.8))
    chip(img, (540, 320), "A MEGALODON TOOTH", alpha=ease_out(t / 0.3), size=54, fill=TERRACOTTA)
    chip(img, (540, 215), "3D MODEL OF A FOSSIL TOOTH", size=28)
    return img


def _vert_dim(img, a, b, text, grow):
    if grow <= 0:
        return
    b = (a[0] + (b[0] - a[0]) * grow, a[1] + (b[1] - a[1]) * grow)
    d = ImageDraw.Draw(img)
    for colour, width in ((DARK, 14), (AMBER, 7)):
        d.line([a, b], fill=colour, width=width)
        for p in (a, b):
            d.line([(p[0] - 24, p[1]), (p[0] + 24, p[1])], fill=colour, width=width)
    if grow > 0.85:
        chip(img, (min(a[0] + 30, 760), (a[1] + b[1]) / 2 + 190), text, alpha=clamp((grow - 0.85) * 8), size=44,
             fill=TERRACOTTA)


def vertebrae(p, t):
    ang = math.radians(lerp(25, 85, p))
    eye = (1.3 * math.cos(ang), 0.35, 1.3 * math.sin(ang))
    target, fov = (0.0, 0.0, 0), 38
    objs = []
    for i in range(4):
        objs.append(dict(mesh="vert", M=S.place(-0.3 + i * 0.2, 0.0, 0.0, pitch=90, roll=0, size=1.0), mode=6))
    img = shot(eye, target, fov, objs, t, fog=0.10, fog_color=DEEP, rays=0.5, particle_box=2.4,
               light=(0.3, 0.8, 0.5))
    chip(img, (540, 320), "A FEW HUGE VERTEBRAE", alpha=ease_out(t / 0.3), size=52, fill=TERRACOTTA)
    chip(img, (540, 215), "3D MODEL · ILLUSTRATIVE ARRANGEMENT", size=28)
    return img


def _side(eye_y=0.5, dist=36):
    return (0, eye_y, dist), (0, eye_y, 0), 50


def scale_a(p, t):
    eye, target, fov = _side()
    cx, cy = lerp(-0.5, 0.5, p), 4.0
    objs = [floor(-4.8), shark(MEG, cx, cy, 0, 0, t),
            dict(mesh="diver", M=S.place(cx + 3.0, -1.0 + 0.2 * math.sin(t * 1.5), 0.8, yaw=0, pitch=6, size=1.0), mode=4)]
    img = shot(eye, target, fov, objs, t, fog=0.012)
    top = cy + 0.12 * MEG + 1.2
    dim_line(img, px(eye, target, fov, (cx - MEG / 2, top, 0)), px(eye, target, fov, (cx + MEG / 2, top, 0)),
             "15–18 M", ease_out((t - 0.2) / 0.9), size=56)
    dx = px(eye, target, fov, (cx + 3.4, -2.4, 0.8))
    chip(img, (dx[0], dx[1] + 20), "DIVER", alpha=ease_out((t - 0.8) / 0.4), size=32)
    return img


def scale_b(p, t):
    eye, target, fov = _side()
    cx, cy = 0.5, 4.0
    a = ease_out(t / 0.9)
    gx = lerp(cx + MEG / 2 - GREAT_WHITE / 2 + 12, cx + MEG / 2 - GREAT_WHITE / 2, a)
    objs = [floor(-4.8), shark(MEG, cx, cy, 0, 0, t), shark(GREAT_WHITE, gx, -0.8, 0.8, 0, t, phase=1.7)]
    img = shot(eye, target, fov, objs, t, fog=0.012)
    top = cy + 0.12 * MEG + 1.2
    dim_line(img, px(eye, target, fov, (cx - MEG / 2, top, 0)), px(eye, target, fov, (cx + MEG / 2, top, 0)),
             "15–18 M", 1.0, size=56)
    g = px(eye, target, fov, (gx, 0.6, 0.8))
    chip(img, (min(g[0], 700), g[1]), "LARGEST GREAT WHITE", alpha=ease_out((t - 0.8) / 0.4), size=36)
    shadowed_text(img, (540, 1110), "≈ 3× LONGER", font("serif", 92), AMBER, stroke=5, shadow=10, blur=10,
                  alpha=ease_out((t - 1.2) / 0.5))
    return img


def weight(p, t):
    eye, target, fov = (-9.5, -1.6, 19), (1.0, 0.6, 0), 52
    x = lerp(-3.5, 1.5, p)
    objs = [floor(-12), shark(MEG, x, 0.3, 0, -36, t)]
    img = shot(eye, target, fov, objs, t, fog=0.02, rays=1.3)
    shadowed_text(img, (540, 360), "OVER", font("serif", 74), CREAM, stroke=4, alpha=ease_out(t / 0.3))
    shadowed_text(img, (540, 500), "60 TONNES", font("serif", 130), AMBER, stroke=7, shadow=12, blur=14,
                  alpha=ease_out((t - 0.05) / 0.4))
    chip(img, (540, 640), "ONE 3D MODEL’S ESTIMATE", alpha=ease_out((t - 0.5) / 0.4), size=38, fill=TERRACOTTA)
    return img


def estimates(p, t):
    eye, target, fov = (0, 0, 44), (0, 0, 0), 50
    rows = ((14.0, 12.0, "14 M"), (16.0, 7.0, "16 M"), (18.0, 2.0, "18 M"), (20.3, -3.0, "20+ M"))
    objs = [floor(-34)]
    labels = []
    for i, (length, y, text) in enumerate(rows):
        a = ease_out((t - 0.12 * i) / 0.7)
        cx = 9.5 - length / 2 - 14 * (1 - a)
        objs.append(shark(length, cx, y, -0.4 * i, 0, t, phase=i * 0.9))
        labels.append((cx, y, text, a))
    img = shot(eye, target, fov, objs, t, fog=0.009, particle_box=80)
    for cx, y, text, a in labels:
        q = px(eye, target, fov, (cx, y - 0.4, 0))
        chip(img, q, text, alpha=clamp((a - 0.6) * 2.5), size=46, fill=TERRACOTTA)
    chip(img, (540, 215), "SIZE ESTIMATES DIFFER BY METHOD", size=32)
    return img


def shapes(p, t):
    eye, target, fov = (0, 0, 44), (0, 0, 0), 50
    objs = [floor(-34), shark(MEG, 0, 7.0, 0, 0, t, mesh="shark_slim"), shark(MEG, 0, -1.5, -0.5, 0, t, mesh="shark_bulk", phase=1.2)]
    img = shot(eye, target, fov, objs, t, fog=0.009, particle_box=80)
    a = px(eye, target, fov, (0, 7.0 - 1.3, 0))
    b = px(eye, target, fov, (0, -1.5 - 2.0, -0.5))
    chip(img, a, "SLENDER?", alpha=ease_out((t - 0.2) / 0.4), size=48, fill=TERRACOTTA)
    chip(img, b, "BULKIER?", alpha=ease_out((t - 0.7) / 0.4), size=48, fill=TERRACOTTA)
    chip(img, (540, 215), "BODY SHAPE IS DEBATED", size=32)
    return img


def ending(p, t):
    eye, target, fov = (0.22 - 0.1 * p, 0.115, 0.82), (-0.02, 0.105, -0.1), 36
    objs = [dict(mesh="tooth", M=S.place(0, 0, 0, yaw=24), mode=2),
            shark(MEG, lerp(-16, 16, p), 3.0, -42, 0, t)]
    img = shot(eye, target, fov, objs, t, fog=0.028, fog_color=DEEP, rays=0.6, particle_box=3.0,
               light=(0.3, 0.8, 0.5))
    chip(img, (540, 320), "GONE FOR MILLIONS OF YEARS", alpha=ease_out(t / 0.4), size=44, fill=TERRACOTTA)
    return img
