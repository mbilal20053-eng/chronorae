"""End card for the Megalodon Short: brand lockup on a dark background."""
import math
from functools import lru_cache

from PIL import Image

from common import H, ROOT, TERRACOTTA, W, chip, drift, ease_out, lerp, vertical_gradient


def zoomed(still, p, z0=1.0, z1=1.09, cx=540, cy=800):
    z = lerp(z0, z1, drift(p))
    w, h = W / z, H / z
    x0, y0 = cx - cx / z, cy - cy / z
    return still.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + w, y0 + h))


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
