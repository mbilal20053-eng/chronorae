"""Shared constants, chapter table, script parsing and fonts for the T. rex documentary."""
import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path

from PIL import ImageFont

ROOT = Path(__file__).resolve().parent.parent
BRAND = ROOT.parent / "brand"
LIB = ROOT / "assets" / "library"
OUT = ROOT / "build"
W, H, FPS = 1920, 1080, 24

NIGHT, CLAY, TERRA, AMBER, GOLD, PARCH, LINEN, NILE = (
    (24, 15, 9), (58, 34, 20), (182, 74, 38), (255, 183, 48), (201, 158, 84), (234, 213, 170), (255, 244, 222), (52, 112, 128))

# (id, title, minutes). Minutes sum to 180.
CHAPTERS = [(0, "Cold Open", 3), (1, "Discovery", 15), (2, "Deep Roots", 12), (3, "The World of Hell Creek", 11), (4, "Anatomy of a Giant", 14), (5, "The Bite", 12), (6, "Senses and Brain", 11), (7, "Movement", 11), (8, "Predator, Scavenger, or Both?", 13), (9, "Pack or Loner?", 8), (10, "Growing Up Rex", 11), (11, "Skin, Feathers, Colour", 9), (12, "Lifespan, Injuries, Disease", 8), (13, "Extinction", 14), (14, "Fossil Hunting and Preparation", 11), (15, "Famous Specimens", 9), (16, "Open Questions", 8)]
assert sum(c[2] for c in CHAPTERS) == 180
VOICE = "en-GB-RyanNeural"


@lru_cache(maxsize=None)
def font(kind, size):
    if kind == "display":
        f = ImageFont.truetype(str(BRAND / "fonts" / "Cinzel-variable.ttf"), size)
        try:
            f.set_variation_by_axes([700])
        except Exception:  # noqa: BLE001
            pass
        return f
    f = ImageFont.truetype(str(BRAND / "fonts" / "SourceSans3-variable.ttf"), size)
    try:
        f.set_variation_by_axes([600 if kind == "body" else 400])
    except Exception:  # noqa: BLE001
        pass
    return f


def parse_chapter(n):
    """Return blocks: ('title', 'MAIN | sub') or ('para', pool, [sentences], chart)."""
    blocks, pool, chart, sents = [], "", None, []

    def flush():
        nonlocal sents, chart
        if sents:
            blocks.append(("para", pool, sents, chart))
            sents, chart = [], None

    for raw in (ROOT / "chapters" / f"c{n:02d}.txt").read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("@title"):
            flush()
            blocks.append(("title", line[6:].strip()))
        elif line.startswith("@pool"):
            flush()
            pool = line[5:].strip()
        elif line.startswith("@interlude"):
            flush()
            secs, _, ipool = line[10:].partition("|")
            blocks.append(("interlude", int(secs.strip()), ipool.strip()))
        elif line.startswith("@chart") or line.startswith("@stat"):
            flush()
            chart = line[1:].strip()
        else:
            sents.append(line)
            if len(sents) >= 5 and line.endswith((".", "?")):
                flush()
    flush()
    return blocks


def words_in(n):
    return sum(len(s.split()) for b in parse_chapter(n) if b[0] == "para" for s in b[2])
