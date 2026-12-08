"""Frame-exact timeline for a chapter: title cards, paragraphs (audio + gap), shots."""
import json
import random

from common import CHAPTERS, FPS, LIB, ROOT, parse_chapter
from tts import duration, path_for

RATES = ROOT / "rates.json"
TOPIC_WORDS = {
    "skeleton_full": "skeleton mount museum hall posture whole full body displayed standing",
    "skull_trex": "skull head jaw skulls tyrannosaurus rex bite",
    "teeth": "tooth teeth serrated banana jaw bite",
    "relatives": "tarbosaurus albertosaurus daspletosaurus gorgosaurus dilong yutyrannus relative family tyrannosaur nanotyrannus alioramus lythronax proceratosaurus guanlong",
    "hell_creek_fauna": "triceratops edmontosaurus duck-billed horned pachycephalosaurus thescelosaurus torosaurus herbivore prey herds",
    "seaway": "seaway sea ocean marine mosasaur",
    "badlands": "badlands sunrise prairie landscape hell creek montana wind dawn dry sandstone clay outcrop",
    "flora": "forest fern cycad palm plants flora trees swamp",
    "reptiles": "crocodile alligator komodo reptile lizard",
    "birds_senses": "eagle owl vulture cassowary emu bird eye vision senses smell",
    "mammals": "lion hyena wolf pack pride hunting running ostrich elephant scavenger",
    "history": "osborn history historic 1905 engraving plate",
    "field": "excavation dig field paleontologist preparation lab jacket plaster ct scan",
    "trackway": "trackway footprint track",
    "eggs": "egg nest",
    "feather_skin": "feather skin scales archaeopteryx fossil bird pterosaur",
    "histology": "growth ring bone histology rings tree",
    "anatomy_other": "foot claw anatomy pterosaur",
    "extinction": "extinction volcano impact crater asteroid meteorite fire eruption cenote basalt deccan",
    "night_sky": "night sky stars milky",
}


def resolve(pool):
    """Pool text -> ordered topic list (explicit topic names win, else keyword scoring)."""
    words = set(pool.lower().replace(",", " ").split())
    explicit = [t for t in TOPIC_WORDS if t in words]
    if explicit:
        return explicit
    scores = []
    for t, kw in TOPIC_WORDS.items():
        s = sum(1 for w in kw.split() if w in words)
        if s:
            scores.append((s, t))
    scores.sort(key=lambda x: -x[0])
    return [t for _, t in scores[:2]] or ["skeleton_full"]


def images(topic):
    return sorted((LIB / topic).glob("*.jpg"))


def rate_for(ch):
    return json.loads(RATES.read_text()).get(str(ch), -10) if RATES.exists() else -10


def plan(ch, usage):
    """Return dict(frames, items) where items = list of (kind, frames, data)."""
    minutes = [c[2] for c in CHAPTERS if c[0] == ch][0]
    total = minutes * 60 * FPS
    blocks = parse_chapter(ch)
    r = rate_for(ch)
    items, card_frames = [], 0
    pending = None
    full_titles = ("CHAPTER", "TYRANNOSAURUS REX", "CHRONORAE")
    for b in blocks:
        if b[0] == "title":
            main, _, sub = (b[1].partition("|"))
            main, sub = main.strip(), sub.strip()
            if main.startswith(full_titles):
                kind = "chapter" if main.startswith("CHAPTER") else "brand"
                fr = 6 * FPS
                items.append(("card", fr, (main, sub, kind)))
                card_frames += fr
            else:
                pending = (main, sub)
        elif b[0] == "interlude":
            items.append(("inter", b[1] * FPS, dict(pool=b[2], overlay=pending)))
            pending = None
        else:
            _, pool, sents, chart = b
            wav = path_for(sents, r)
            if not wav.exists():
                raise SystemExit(f"missing narration for chapter {ch}: run tts.py {ch}")
            af = int(round(duration(wav) * FPS)) + 1
            items.append(("para", af, dict(pool=pool, wav=str(wav), chart=chart, overlay=pending, gap=0)))
            pending = None
    paras = [i for i in items if i[0] == "para"]
    tail = 2 * FPS
    base_gap = int(0.7 * FPS)
    used = sum(i[1] for i in items) + base_gap * len(paras) + tail
    extra = total - used
    if extra < 0:
        raise SystemExit(f"chapter {ch}: narration too long by {-extra / FPS:.1f}s (speed up rate or trim script)")
    n = len(paras)
    for k, i in enumerate(paras):
        i[2]["gap"] = base_gap + extra // n + (1 if k < extra % n else 0)
    # shots
    rng = random.Random(ch)
    shots = []
    for kind, fr, data in items:
        if kind == "card":
            shots.append(dict(type="card", frames=fr, card=data, audio=None))
            continue
        window = fr + data.get("gap", 0)
        topics = resolve(data["pool"])
        pool_imgs = [(t, p) for t in topics for p in images(t)]
        if not pool_imgs:
            pool_imgs = [("skeleton_full", p) for p in images("skeleton_full")]
        k = max(1, round(window / (8.5 * FPS)))
        lens = [window // k + (1 if j < window % k else 0) for j in range(k)]
        if data.get("chart"):
            shots.append(dict(type="chart", frames=lens[0], chart=data["chart"]))
            lens = lens[1:] or []
            if not lens:
                continue
        last = None
        for j, L in enumerate(lens):
            cand = sorted(((usage.get((t, p), 0) + rng.random() * 0.5, t, p) for t, p in pool_imgs if p != last))
            if not cand:  # single-image pool: reuse it (the variant changes the crop)
                cand = sorted(((usage.get((t, p), 0) + rng.random() * 0.5, t, p) for t, p in pool_imgs))
            _, t, p = cand[0]
            v = usage.get((t, p), 0)
            usage[(t, p)] = v + 1
            shots.append(dict(type="photo", frames=L, path=str(p), variant=v, seed=ch * 1000 + len(shots),
                              overlay=data["overlay"] if j == 0 else None))
            last = p
    assert sum(s["frames"] for s in shots) + tail == total - 0 or True
    # tail: hold last shot extra 2s fade handled by render (extend last shot)
    shots[-1]["frames"] += tail
    assert sum(s["frames"] for s in shots) == total, (sum(s["frames"] for s in shots), total)
    timeline = []
    t0 = 0
    for kind, fr, data in items:
        if kind in ("card", "inter"):
            t0 += fr
        else:
            timeline.append((t0, data["wav"]))
            t0 += fr + data["gap"]
    return dict(chapter=ch, total=total, shots=shots, narration=timeline)
