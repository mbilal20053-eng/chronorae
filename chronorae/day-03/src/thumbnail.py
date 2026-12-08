"""Make thumbnail.png (1080x1920) and thumbnail_1280x720.png from the 3D scene (shark above a school bus)."""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import scene3d as S
import scenes
from common import AMBER, CREAM, DARK, ROOT, TERRACOTTA, font, shadowed_text


def shade(img, stops, horizontal=False):
    length = img.width if horizontal else img.height
    k = np.interp(np.arange(length), [s[0] for s in stops], [s[1] for s in stops])
    k = k[None, :, None] if horizontal else k[:, None, None]
    return Image.fromarray((np.asarray(img, np.float32) * k).astype(np.uint8))


def hero_frame():
    """A dramatic low angle: the megalodon towering over a school bus."""
    floor_y = -7.5
    eye, target, fov = (-4.0, floor_y + 2.0, 36.0), (0.0, 0.5, 0), 56
    objs = [scenes.floor(floor_y),
            dict(mesh="bus", M=S.place(-3.0, floor_y + 0.02, 2.5, yaw=0), mode=3),
            scenes.shark(scenes.MEG, 2.0, 3.0, 0, -6, 1.1)]
    return scenes.R().render(eye, target, fov, objs, 1.1, fog=0.012, rays=1.3)


def brand(img, xy, anchor="mm"):
    shadowed_text(img, xy, "C H R O N O R A E", font("serif", 34), CREAM, anchor=anchor, stroke=2)


def vertical(art):
    img = shade(art, [(0, 0.55), (700, 0.9), (1000, 1.0), (1600, 0.85), (1920, 0.4)])
    shadowed_text(img, (540, 400), "HOW BIG?", font("caption", 190), CREAM, stroke=10, shadow=18, blur=18)
    shadowed_text(img, (540, 590), "MEGALODON", font("caption", 128), AMBER, stroke=10, shadow=18, blur=18)
    ImageDraw.Draw(img).rounded_rectangle((330, 715, 750, 733), 9, fill=TERRACOTTA, outline=DARK, width=2)
    brand(img, (540, 1790))
    img.save(ROOT / "thumbnail.png", optimize=True)


def horizontal(art):
    crop = art.crop((0, 560, 1080, 1166)).resize((1280, 720), Image.LANCZOS)
    img = shade(crop, [(0, 0.35), (520, 0.55), (850, 1.0), (1280, 1.0)], horizontal=True)
    shadowed_text(img, (60, 190), "HOW BIG?", font("caption", 170), CREAM, anchor="lm", stroke=8,
                  shadow=12, blur=12)
    shadowed_text(img, (60, 350), "MEGALODON", font("caption", 120), AMBER, anchor="lm", stroke=8,
                  shadow=12, blur=12)
    ImageDraw.Draw(img).rounded_rectangle((66, 450, 366, 464), 7, fill=TERRACOTTA, outline=DARK, width=2)
    brand(img, (64, 655), anchor="lm")
    img.save(ROOT / "thumbnail_1280x720.png", optimize=True)


if __name__ == "__main__":
    art = hero_frame()
    vertical(art)
    horizontal(art)
    print("thumbnails written")
