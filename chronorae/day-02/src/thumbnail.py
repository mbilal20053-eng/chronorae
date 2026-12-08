"""Make thumbnail.png (1080x1920) and thumbnail_1280x720.png from the public domain impact painting."""
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

from common import AMBER, CREAM, DARK, IMAGES, ROOT, TERRACOTTA, font, shadowed_text

CREDIT = "Painting: Donald E. Davis for NASA · public domain · edited"


def painting():
    im = Image.open(IMAGES / "davis.jpg").convert("RGB")
    im = ImageEnhance.Color(im).enhance(1.15)
    im = ImageEnhance.Contrast(im).enhance(1.18)
    # warm the pale cloud and shock wave, keep the sky deep
    arr = np.asarray(im, np.float32) / 255
    light = np.clip((arr.mean(axis=2) - 0.35) / 0.5, 0, 1)[..., None]
    warm = arr * (1 - light) + arr * np.array([1.12, 0.88, 0.62]) * light
    return Image.fromarray(np.clip(warm * 255, 0, 255).astype(np.uint8))


def shade(img, stops, horizontal=False):
    """Darken along one axis: stops is a list of (position in pixels, brightness)."""
    length = img.width if horizontal else img.height
    k = np.interp(np.arange(length), [s[0] for s in stops], [s[1] for s in stops])
    k = k[None, :, None] if horizontal else k[:, None, None]
    return Image.fromarray((np.asarray(img, np.float32) * k).astype(np.uint8))


def cover(size, focus_x, focus_y, zoom=1.0):
    im = painting()
    scale = max(size[0] / im.width, size[1] / im.height) * zoom
    vw, vh = size[0] / scale, size[1] / scale
    x0 = min(max(focus_x * im.width - vw / 2, 0), im.width - vw)
    y0 = min(max(focus_y * im.height - vh / 2, 0), im.height - vh)
    out = im.resize(size, Image.LANCZOS, box=(x0, y0, x0 + vw, y0 + vh))
    return out.filter(ImageFilter.UnsharpMask(1.6, 80, 2))


def brand(img, xy, anchor="mm"):
    shadowed_text(img, xy, "C H R O N O R A E", font("serif", 34), CREAM, anchor=anchor, stroke=2)


def lowered(drop=470):
    """The painting moved down, with its sky extended upward, so the asteroid sits below the title."""
    art = cover((1080, 1920 - drop + 200), 0.55, 0.5)
    img = Image.new("RGB", (1080, 1920))
    top = art.crop((0, 0, 1080, 12)).resize((1080, 1), Image.BOX)
    top = top.resize((1080, drop + 160), Image.NEAREST).filter(ImageFilter.GaussianBlur(60))
    img.paste(top, (0, 0))
    mask = Image.new("L", art.size, 255)
    mask.paste(Image.linear_gradient("L").resize((1080, 150)), (0, 0))
    img.paste(art, (0, drop), mask)
    return img


def vertical():
    img = lowered()
    img = shade(img, [(0, 0.6), (700, 0.85), (900, 1.0), (1450, 0.88), (1920, 0.35)])
    shadowed_text(img, (540, 400), "DINO", font("caption", 270), CREAM, stroke=10, shadow=18, blur=18)
    shadowed_text(img, (540, 665), "KILLER?", font("caption", 236), AMBER, stroke=10, shadow=18, blur=18)
    ImageDraw.Draw(img).rounded_rectangle((330, 810, 750, 828), 9, fill=TERRACOTTA, outline=DARK, width=2)
    brand(img, (540, 1740))
    shadowed_text(img, (540, 1870), CREDIT, font("serif_regular", 24), CREAM)
    img.save(ROOT / "thumbnail.png", optimize=True)


def horizontal():
    img = cover((1280, 720), 0.5, 0.52)
    img = shade(img, [(0, 0.4), (480, 0.55), (800, 1.0), (1280, 1.0)], horizontal=True)
    shadowed_text(img, (60, 220), "DINO", font("caption", 176), CREAM, anchor="lm", stroke=8,
                  shadow=12, blur=12)
    shadowed_text(img, (60, 400), "KILLER?", font("caption", 150), AMBER, anchor="lm", stroke=8,
                  shadow=12, blur=12)
    ImageDraw.Draw(img).rounded_rectangle((66, 510, 366, 524), 7, fill=TERRACOTTA, outline=DARK, width=2)
    brand(img, (64, 655), anchor="lm")
    shadowed_text(img, (1260, 700), CREDIT, font("serif_regular", 18), CREAM, anchor="rm")
    img.save(ROOT / "thumbnail_1280x720.png", optimize=True)


if __name__ == "__main__":
    vertical()
    horizontal()
    print("thumbnails written")
