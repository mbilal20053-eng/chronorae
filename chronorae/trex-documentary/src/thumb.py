from PIL import Image, ImageDraw, ImageFilter, ImageEnhance
import numpy as np
from common import ROOT, LIB, font
W, H = 1280, 720
im = Image.open(LIB / "skull_trex/c04_sue-s-head_1b169c.jpg").convert("RGB")
s = 1.25 * H / im.height * 1.0
im = im.resize((int(im.width * s * 1.0), int(im.height * s)), Image.LANCZOS)
bg = Image.new("RGB", (W, H), (24, 15, 9))
x = W - im.width + 120
bg.paste(im, (x, (H - im.height) // 2 + 20))
a = np.asarray(bg).astype(float)
# warm grade + contrast
a = a * np.array([1.12, 0.98, 0.78]); a = (a - 110) * 1.25 + 110
# left-to-right dark gradient for text
xs = np.linspace(0, 1, W)[None, :, None]
g = np.clip(1.15 - xs * 1.35, 0, 1) ** 1.2
a = a * (1 - 0.92 * g) + np.array([24, 15, 9]) * 0.92 * g
yy, xx = np.mgrid[0:H, 0:W]
v = 1 - 0.55 * (((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) ** 1.3 / 2
a = a * np.clip(v, 0.35, 1)[..., None]
im2 = Image.fromarray(np.clip(a, 0, 255).astype("uint8"))
d = ImageDraw.Draw(im2)
def txt(xy, t, f, fill):
    for dx in range(-4, 5, 2):
        for dy in range(-4, 5, 2):
            d.text((xy[0] + dx, xy[1] + dy), t, font=f, fill=(24, 15, 9))
    d.text(xy, t, font=f, fill=fill)
fb = font("display", 190)
txt((56, 95), "T. REX", fb, (255, 246, 232))
txt((56, 285), "3 HOURS", font("display", 118), (255, 183, 48))
txt((60, 430), "EVERYTHING SCIENCE KNOWS", font("body", 46), (255, 246, 232))
d.rounded_rectangle((60, 500, 400, 510), 5, fill=(158, 70, 40))
txt((60, 640), "C H R O N O R A E", font("display", 36), (255, 246, 232))
d.text((W - 330, H - 26), "Photo: gfairchild · CC BY 2.0 · edited", font=font("light", 15), fill=(255, 246, 232))
im2.save(ROOT / "thumbnail_1280x720.png")
im2.convert("RGB").save(ROOT / "thumbnail_1280x720.jpg", quality=92)
