"""Make thumbnail.png (1080x1920) and thumbnail_1280x720.png from one monument photo."""
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

from common import AMBER, CREAM, DARK, IMAGES, ROOT, TERRACOTTA, font, shadowed_text, vertical_gradient


def cutout():
    """The Great Pyramid and ground, with the plain sky made transparent."""
    im = Image.open(IMAGES / "great_pyramid.jpg").convert("RGB")
    arr = np.asarray(im, np.int16)
    sky = (arr[..., 2] - arr[..., 0]) > -9          # sky is neutral to blue, stone is warm
    sky[800:] = False                                # ground starts about here
    alpha = Image.fromarray(np.where(sky, 0, 255).astype(np.uint8))
    alpha = alpha.filter(ImageFilter.MedianFilter(5)).filter(ImageFilter.GaussianBlur(0.8))
    warm = ImageEnhance.Color(im).enhance(1.35)
    warm = ImageEnhance.Contrast(warm).enhance(1.16)
    warm = Image.fromarray(np.clip(np.asarray(warm, np.float32) * [1.12, 1.0, 0.82], 0, 255).astype(np.uint8))
    out = warm.convert("RGBA")
    sides = np.minimum(1, np.minimum(np.arange(im.width), np.arange(im.width)[::-1]) / 170)
    alpha = Image.fromarray((np.asarray(alpha) * sides[None, :]).astype(np.uint8))
    out.putalpha(alpha)
    return out


def sunset(size, sun_xy, sun_r):
    sky = vertical_gradient(size, [(0, (28, 14, 10)), (0.35, (96, 40, 24)), (0.68, (208, 104, 42)),
                                   (0.86, (252, 190, 96)), (1, (250, 200, 120))])
    glow = Image.new("L", size, 0)
    x, y = sun_xy
    ImageDraw.Draw(glow).ellipse((x - sun_r, y - sun_r, x + sun_r, y + sun_r), fill=235)
    glow = glow.filter(ImageFilter.GaussianBlur(sun_r * 0.55))
    return Image.composite(Image.new("RGB", size, (255, 226, 150)), sky, glow)


def place(canvas, art, width, centre_x, apex_y):
    scale = width / art.width
    art = art.resize((width, int(art.height * scale)), Image.LANCZOS)
    art = art.filter(ImageFilter.UnsharpMask(1.6, 90, 2))
    apex = (797 * scale, 260 * scale)  # apex position in the source photo
    canvas.paste(art, (int(centre_x - apex[0]), int(apex_y - apex[1])), art)
    return int(apex_y - apex[1]) + art.height


def shade_bottom(img, start):
    h = img.height
    ys = np.arange(h, dtype=np.float32)
    k = np.interp(ys, [0, start, h], [1.0, 1.0, 0.35])[:, None, None]
    return Image.fromarray((np.asarray(img, np.float32) * k).astype(np.uint8))


def brand(img, xy, anchor="mm"):
    shadowed_text(img, xy, "C H R O N O R A E", font("serif", 34), CREAM, anchor=anchor, stroke=2)


def vertical():
    img = sunset((1080, 1920), (540, 1000), 330)
    art = cutout()
    bottom = place(img, art, 2000, 540, 850)
    if bottom < 1920:  # extend the foreground down to the lower edge
        strip = img.crop((0, bottom - 60, 1080, bottom)).resize((1080, 1920 - bottom + 30), Image.BICUBIC)
        img.paste(strip.filter(ImageFilter.GaussianBlur(5)), (0, bottom - 30))
    img = shade_bottom(img, 1450)
    shadowed_text(img, (540, 400), "MOVING", font("caption", 200), CREAM, stroke=9, shadow=16, blur=16)
    shadowed_text(img, (540, 625), "PYRAMIDS", font("caption", 186), AMBER, stroke=9, shadow=16, blur=16)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((330, 748, 750, 764), 8, fill=TERRACOTTA, outline=DARK, width=2)
    brand(img, (540, 1740))
    shadowed_text(img, (540, 1870), "Photo: Nina · CC BY 2.5 · edited", font("serif_regular", 24), CREAM)
    img.save(ROOT / "thumbnail.png", optimize=True)


def horizontal():
    img = sunset((1280, 720), (900, 420), 250)
    bottom = place(img, cutout(), 1420, 850, 95)
    shade = np.interp(np.arange(1280), [0, 420, 760, 1280], [0.45, 0.65, 1.0, 1.0])[None, :, None]
    img = Image.fromarray((np.asarray(img, np.float32) * shade).astype(np.uint8))
    shadowed_text(img, (60, 220), "MOVING", font("caption", 128), CREAM, anchor="lm", stroke=7,
                  shadow=12, blur=12)
    shadowed_text(img, (60, 370), "PYRAMIDS", font("caption", 118), AMBER, anchor="lm", stroke=7,
                  shadow=12, blur=12)
    ImageDraw.Draw(img).rounded_rectangle((66, 462, 366, 476), 7, fill=TERRACOTTA, outline=DARK, width=2)
    brand(img, (64, 660), anchor="lm")
    shadowed_text(img, (1260, 700), "Photo: Nina · CC BY 2.5 · edited", font("serif_regular", 18), CREAM,
                  anchor="rm")
    img.save(ROOT / "thumbnail_1280x720.png", optimize=True)


if __name__ == "__main__":
    vertical()
    horizontal()
    print("thumbnails written")
