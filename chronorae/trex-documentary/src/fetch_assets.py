"""Download openly licensed images for the T. rex documentary via the Openverse API.

Only CC0, public-domain-mark and CC BY images are kept (no NonCommercial, NoDerivatives or ShareAlike).
Writes assets/raw/<chapter>/<id>.jpg and assets/manifest.json (title, creator, licence, source page, attribution).
Re-running skips what is already downloaded.   Usage: python fetch_assets.py [--per-query 8]
"""
import argparse
import hashlib
import io
import json
import re
import time
from pathlib import Path

import requests
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "assets" / "raw"
MANIFEST = ROOT / "assets" / "manifest.json"
ALLOWED = {"cc0", "pdm", "by"}
MIN_W = 1000
UA = "ChronoraeVideoBuilder/1.0 (educational documentary)"

# (chapter, query, must-contain words in title/tags (any), max keep)
Q = [
    # 1 discovery
    (1, "Barnum Brown paleontologist", ["brown", "barnum", "paleontolog"], 3),
    (1, "Henry Fairfield Osborn", ["osborn"], 2),
    (1, "Othniel Charles Marsh", ["marsh"], 2),
    (1, "Edward Drinker Cope", ["cope"], 2),
    (1, "dinosaur bone excavation historic photograph", ["dinosaur", "excavat", "quarry", "fossil"], 4),
    (1, "American Museum of Natural History Tyrannosaurus", ["tyrannosaur", "t. rex", "t-rex", "trex"], 4),
    (1, "Carnegie Museum Tyrannosaurus rex", ["tyrannosaur", "t. rex", "t-rex", "trex"], 3),
    (1, "Hell Creek Formation Montana", ["hell creek", "montana", "badlands"], 4),
    # 2 evolution
    (2, "Tarbosaurus skeleton", ["tarbosaur"], 4),
    (2, "Albertosaurus", ["albertosaur"], 3),
    (2, "Daspletosaurus", ["daspletosaur"], 3),
    (2, "Gorgosaurus", ["gorgosaur"], 3),
    (2, "Dilong paradoxus feathered tyrannosaur", ["dilong", "tyrannosaur", "feather"], 2),
    (2, "Yutyrannus huali", ["yutyrannus", "feather"], 2),
    (2, "Gobi desert Mongolia fossils", ["gobi", "mongolia", "fossil"], 4),
    (2, "tyrannosaur skull museum", ["tyrannosaur", "skull"], 4),
    (2, "Alioramus Teratophoneus Lythronax tyrannosaur", ["alioramus", "lythronax", "teratophoneus", "tyrannosaur"], 3),
    # 3 Hell Creek world
    (3, "Montana badlands landscape", ["badland", "montana"], 5),
    (3, "Triceratops skeleton museum", ["triceratops"], 5),
    (3, "Edmontosaurus", ["edmontosaur"], 4),
    (3, "Ankylosaurus", ["ankylosaur"], 3),
    (3, "Pachycephalosaurus", ["pachycephal"], 2),
    (3, "Thescelosaurus", ["thescelo"], 2),
    (3, "Cretaceous fossil leaves", ["fossil", "leaf", "leaves", "cretaceous"], 4),
    (3, "cycad palm ferns", ["cycad", "fern", "palm"], 3),
    (3, "alligator river swamp", ["alligator", "swamp", "river"], 3),
    (3, "Western Interior Seaway", ["seaway", "interior"], 2),
    (3, "mosasaur skeleton", ["mosasaur"], 2),
    # 4 anatomy
    (4, "Tyrannosaurus rex skeleton", ["tyrannosaur", "t. rex", "t-rex", "trex"], 9),
    (4, "Tyrannosaurus rex skull", ["tyrannosaur", "t. rex", "t-rex", "trex", "skull"], 6),
    (4, "Sue Tyrannosaurus Field Museum", ["sue", "tyrannosaur"], 5),
    (4, "Tyrannosaurus arm forelimb", ["tyrannosaur", "arm", "forelimb"], 3),
    (4, "dinosaur foot claw fossil", ["foot", "claw", "dinosaur"], 3),
    (4, "dinosaur vertebra fossil", ["vertebra", "dinosaur"], 3),
    (4, "Scotty Tyrannosaurus Royal Saskatchewan Museum", ["scotty", "tyrannosaur", "saskatchewan"], 3),
    (4, "Trix Tyrannosaurus Naturalis", ["trix", "naturalis", "tyrannosaur"], 3),
    (4, "Stan Tyrannosaurus", ["stan", "tyrannosaur"], 3),
    # 5 bite
    (5, "Tyrannosaurus teeth", ["tooth", "teeth", "tyrannosaur"], 5),
    (5, "alligator skull jaws", ["alligator", "crocodil", "skull", "jaw"], 4),
    (5, "fossil bone bite marks", ["bite", "tooth mark", "bone"], 3),
    (5, "crocodile jaws", ["crocodile", "jaw"], 3),
    (5, "CT scan skull", ["ct", "scan", "skull"], 3),
    (5, "coprolite fossil", ["coprolite"], 2),
    # 6 senses
    (6, "eagle eye closeup", ["eagle", "eye"], 3),
    (6, "turkey vulture", ["vulture"], 3),
    (6, "cassowary", ["cassowary"], 3),
    (6, "crocodile eye", ["crocodile", "eye"], 2),
    (6, "bird brain anatomy", ["brain"], 2),
    (6, "owl face", ["owl"], 2),
    # 7 movement
    (7, "ostrich running", ["ostrich"], 3),
    (7, "dinosaur trackway footprints", ["track", "footprint", "dinosaur"], 4),
    (7, "emu", ["emu"], 2),
    (7, "elephant walking", ["elephant"], 2),
    (7, "Komodo dragon", ["komodo"], 3),
    # 8 predator or scavenger
    (8, "Triceratops skull", ["triceratops", "skull"], 3),
    (8, "lion hunting", ["lion"], 3),
    (8, "spotted hyena scavenging carcass", ["hyena"], 3),
    (8, "vultures carcass", ["vulture", "carcass"], 3),
    (8, "Komodo dragon eating", ["komodo"], 2),
    (8, "grey wolf hunting", ["wolf"], 2),
    # 9 pack or loner
    (9, "Dinosaur Provincial Park Alberta", ["dinosaur provincial", "alberta", "badlands"], 4),
    (9, "wolf pack", ["wolf", "pack"], 3),
    (9, "lion pride", ["lion", "pride"], 2),
    (9, "bonebed fossil quarry", ["bone", "quarry", "fossil"], 3),
    # 10 growing up
    (10, "bone thin section histology microscope", ["histolog", "thin section", "bone", "microscop"], 3),
    (10, "tree rings cross section", ["tree", "ring"], 3),
    (10, "Jane Tyrannosaurus Burpee Museum", ["jane", "burpee", "tyrannosaur"], 3),
    (10, "juvenile dinosaur skull", ["juvenile", "skull", "dinosaur"], 3),
    (10, "dinosaur egg nest fossil", ["egg", "nest", "dinosaur"], 3),
    (10, "Nanotyrannus", ["nanotyrannus"], 3),
    # 11 skin feathers colour
    (11, "dinosaur skin impression fossil", ["skin", "dinosaur", "fossil"], 3),
    (11, "feathered dinosaur fossil", ["feather", "fossil", "dinosaur"], 4),
    (11, "Archaeopteryx fossil", ["archaeopteryx"], 3),
    (11, "crocodile skin scales", ["crocodile", "scale", "skin"], 2),
    (11, "feather macro", ["feather"], 3),
    # 12 lifespan injuries
    (12, "fossil bone injury healed fracture", ["fossil", "bone", "fracture", "injur"], 3),
    (12, "dinosaur jaw fossil", ["jaw", "dinosaur"], 3),
    (12, "old crocodile", ["crocodile"], 2),
    # 13 extinction
    (13, "Chicxulub crater", ["chicxulub", "crater"], 3),
    (13, "asteroid impact artist", ["asteroid", "impact"], 3),
    (13, "Cretaceous Paleogene boundary layer", ["boundary", "k-pg", "k-t", "iridium"], 3),
    (13, "Deccan Traps basalt", ["deccan", "basalt"], 3),
    (13, "volcanic eruption lava", ["volcan", "lava", "eruption"], 4),
    (13, "Yucatan cenote", ["cenote", "yucatan"], 2),
    (13, "meteorite", ["meteorite"], 2),
    (13, "forest fire wildfire", ["fire"], 2),
    # 14 fieldwork and prep
    (14, "paleontologist excavating fossil dig", ["dig", "excavat", "paleontolog"], 5),
    (14, "plaster field jacket fossil", ["jacket", "plaster", "fossil"], 3),
    (14, "fossil preparation laboratory", ["prepar", "lab", "fossil"], 4),
    (14, "fossil preparator working", ["prepar", "fossil"], 3),
    (14, "CT scanner medical", ["scanner", "ct"], 2),
    (14, "badlands field camp paleontology", ["camp", "badland", "paleontolog"], 3),
    # 15 famous specimens
    (15, "Wankel Tyrannosaurus Museum of the Rockies", ["wankel", "rockies", "tyrannosaur"], 3),
    (15, "Tyrannosaurus rex museum hall", ["tyrannosaur", "hall", "museum"], 5),
    (15, "Black Beauty Tyrannosaurus", ["black beauty", "tyrannosaur"], 2),
    (15, "Tyrannosaurus rex cast museum", ["tyrannosaur", "cast"], 4),
    # 16 closing / atmosphere
    (16, "museum dinosaur exhibit visitors", ["museum", "dinosaur"], 4),
    (16, "starry night sky milky way", ["milky way", "star"], 3),
    (16, "sunrise badlands", ["sunrise", "badland"], 3),
    (16, "prairie thunderstorm", ["storm", "prairie"], 3),
    (16, "child looking at dinosaur skeleton", ["dinosaur", "skeleton"], 2),
]

s = requests.Session()
s.headers["User-Agent"] = UA


def api(params):
    for attempt in range(8):
        r = s.get("https://api.openverse.org/v1/images/", params=params, timeout=60)
        if r.status_code == 429:
            time.sleep(15 * (attempt + 1))
            continue
        r.raise_for_status()
        return r.json()
    raise SystemExit("rate limited")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-query", type=int, default=0, help="override the keep limit")
    args = ap.parse_args()
    manifest = json.loads(MANIFEST.read_text("utf-8")) if MANIFEST.exists() else {}
    seen_hash = {m["sha1"] for m in manifest.values()}
    seen_url = {m["url"] for m in manifest.values()}
    for ch, query, words, keep in Q:
        keep = args.per_query or keep
        have = sum(1 for m in manifest.values() if m["query"] == query)
        if have >= keep:
            continue
        try:
            data = api({"q": query, "license": "cc0,pdm,by", "page_size": 20, "mature": "false",
                        "extension": "jpg,jpeg,png"})
        except Exception as e:  # noqa: BLE001
            print("query failed", query, e)
            continue
        for r in data["results"]:
            if have >= keep:
                break
            if r["license"] not in ALLOWED or (r.get("width") or 0) < MIN_W or r["url"] in seen_url:
                continue
            text = f"{r['title']} {' '.join(t['name'] for t in r.get('tags') or [])}".lower()
            if not any(w in text for w in words):
                continue
            if "upload.wikimedia.org" in r["url"]:
                continue  # that host is unreachable from this machine
            try:
                resp = s.get(r["url"], timeout=60)
                resp.raise_for_status()
                im = Image.open(io.BytesIO(resp.content))
                im.load()
                im = im.convert("RGB")
            except Exception:  # noqa: BLE001
                continue
            if im.width < MIN_W or im.width < im.height * 0.9:  # landscape-ish only
                continue
            digest = hashlib.sha1(im.resize((32, 32)).tobytes()).hexdigest()
            if digest in seen_hash:
                continue
            if im.width > 2600:
                im = im.resize((2600, round(im.height * 2600 / im.width)), Image.LANCZOS)
            key = f"c{ch:02d}_{re.sub('[^a-z0-9]+', '-', r['title'].lower())[:40].strip('-')}_{r['id'][:6]}"
            path = RAW / f"c{ch:02d}" / f"{key}.jpg"
            path.parent.mkdir(parents=True, exist_ok=True)
            im.save(path, quality=92)
            manifest[key] = {
                "chapter": ch, "query": query, "file": str(path.relative_to(ROOT)).replace("\\", "/"),
                "title": r["title"], "creator": r.get("creator") or "", "creator_url": r.get("creator_url") or "",
                "license": r["license"], "license_version": r.get("license_version") or "",
                "license_url": r.get("license_url") or "", "source": r.get("source") or "",
                "page": r.get("foreign_landing_url") or "", "attribution": r.get("attribution") or "",
                "url": r["url"], "sha1": digest, "size": [im.width, im.height],
            }
            seen_hash.add(digest)
            seen_url.add(r["url"])
            have += 1
            time.sleep(0.4)
        MANIFEST.parent.mkdir(parents=True, exist_ok=True)
        MANIFEST.write_text(json.dumps(manifest, indent=1, ensure_ascii=False), "utf-8")
        print(f"ch{ch:02d} {query[:44]:44} kept {have}/{keep}   total {len(manifest)}", flush=True)
        time.sleep(3)
    print("DONE", len(manifest))


if __name__ == "__main__":
    main()
