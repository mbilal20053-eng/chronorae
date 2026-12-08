"""Download the openly licensed images and map data used in the video.

Writes assets/images/*.jpg, assets/geo/*.geojson and assets/manifest.json.
File records come from Wikipedia's public API (which serves Wikimedia Commons
file data).
"""
import io
import json
import re
import time
from pathlib import Path

import requests
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
IMAGES = ROOT / "assets" / "images"
GEO = ROOT / "assets" / "geo"

COMMONS = {
    "davis": "File:Chicxulub impact - artist impression.jpg",
    "trex": "File:Tyrannosaurus Rex skeleton is on display in the Dinosaurs hall at the Smithsonian's National Museum of Natural History in Washington, D.C..jpg",
    "knight": "File:Tyrannosaurus Rex and Triceratops, painting by Charles R Knight.jpg",
    "boundary": "File:K–Pg boundary in Colorado.JPG",
    "iridium": "File:Iridium (Element - 77) 1.jpg",
    "alvarez": "File:LWA with Walt.JPG",
    "crater": "File:Chicxulub.jpg",
    "bennu": "File:BennuAsteroid.jpg",
    "triceratops": "File:HustonTriceratops.jpg",
    "deccan": "File:Deccan Traps.jpg",
    "deccan_wide": "File:Deccan Trap.jpg",
    "cassowary": "File:Cassowary head frontal.jpg",
    "heron": "File:211 Great blue Heron.jpg",
}
NATURAL_EARTH = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/"
GEO_FILES = ["ne_10m_land.geojson"]

session = requests.Session()
session.headers["User-Agent"] = "ChronoraeVideoBuilder/1.0 (educational history video)"


def get(url, **kw):
    for attempt in range(8):
        r = session.get(url, timeout=120, **kw)
        if r.status_code == 429:
            time.sleep(min(int(r.headers.get("retry-after", 0)) or 8 * (attempt + 1), 60))
            continue
        r.raise_for_status()
        return r
    r.raise_for_status()


def plain(value):
    return " ".join(re.sub("<[^>]+>", " ", str(value or "")).split())


def save_image(key, url):
    target = IMAGES / f"{key}.jpg"
    if not target.exists():
        Image.open(io.BytesIO(get(url).content)).convert("RGB").save(target, quality=95)
        time.sleep(3)


def main():
    IMAGES.mkdir(parents=True, exist_ok=True)
    GEO.mkdir(parents=True, exist_ok=True)
    manifest = {}

    data = get("https://en.wikipedia.org/w/api.php", params={
        "action": "query", "format": "json", "prop": "imageinfo",
        "titles": "|".join(COMMONS.values()),
        "iiprop": "url|size|extmetadata", "iiurlwidth": 1920}).json()["query"]
    renamed = {n["to"]: n["from"] for n in data.get("normalized", [])}
    by_title = {title: key for key, title in COMMONS.items()}
    for page in data["pages"].values():
        key = by_title[renamed.get(page["title"], page["title"])]
        info = page["imageinfo"][0]
        meta = {k: v.get("value") for k, v in info["extmetadata"].items()}
        licence = meta.get("LicenseShortName", "")
        if not re.match(r"(public domain|cc0|cc by \d)", licence, re.I):
            raise SystemExit(f"{key}: licence '{licence}' is not on the allowed list")
        save_image(key, info.get("thumburl") or info["url"])
        manifest[key] = {
            "title": COMMONS[key].replace("File:", ""), "author": plain(meta.get("Artist")),
            "source": "Wikimedia Commons", "page": info["descriptionurl"],
            "license": licence, "license_url": meta.get("LicenseUrl", ""),
        }

    for name in GEO_FILES:
        target = GEO / name
        if not target.exists():
            target.write_bytes(get(NATURAL_EARTH + name).content)

    manifest = {k: manifest[k] for k in COMMONS}
    (ROOT / "assets" / "manifest.json").write_text(
        json.dumps(manifest, indent=1, ensure_ascii=False), encoding="utf-8")
    for key, m in manifest.items():
        with Image.open(IMAGES / f"{key}.jpg") as im:
            print(f"{key:16} {im.size} {m['license']:14} {m['author'][:50]}")


if __name__ == "__main__":
    main()
