"""Download the openly licensed images and map data used in the video.

Writes assets/images/*.jpg, assets/geo/*.geojson and assets/manifest.json.
File records come from Wikipedia's public API (which serves Wikimedia Commons
file data) and from the Cleveland Museum of Art open access API.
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
    "great_pyramid": "File:Kheops-Pyramid.jpg",
    "sphinx_roberts": "File:The Great Sphinx, Pyramids of Gizeh-1839) by David Roberts, RA.jpg",
    "khufu_statuette": "File:Kairo Museum Statuette Cheops 03 (cropped).jpg",
    "giza_1914": "File:Egypt, Giza.jpg",
    "casing_stone": "File:KhufuPyramidCasingStone-BritishMuseum-August19-08.jpg",
    "rennell_map": "File:MemphisJamesRennell01.jpg",
    "tura_lepsius": "File:Tourah-lepsius.jpg",
    "ti_boats": "File:Saqqara BW 11 c.jpg",
    "meketre_boat": "File:Model Paddling Boat MET 20.3.5 EGDP011928.jpg",
    "colossus": "File:Colosse-djéhoutihétep2.jpg",
    "sphinx_bonfils": "File:Sphinx partially excavated2.jpg",
}
CLEVELAND = {"giza_roberts": 169914}
NATURAL_EARTH = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/"
GEO_FILES = ["ne_10m_land.geojson", "ne_10m_rivers_lake_centerlines.geojson"]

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

    for key, object_id in CLEVELAND.items():
        d = get(f"https://openaccess-api.clevelandart.org/api/artworks/{object_id}").json()["data"]
        if d["share_license_status"] != "CC0":
            raise SystemExit(f"{key}: not CC0")
        save_image(key, (d["images"].get("print") or d["images"]["web"])["url"])
        manifest[key] = {
            "title": f"{d['title']} ({d['creation_date']})",
            "author": "David Roberts; lithograph by Louis Haghe",
            "source": f"Cleveland Museum of Art, {d['creditline']}", "page": d["url"],
            "license": "CC0", "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
        }

    for name in GEO_FILES:
        target = GEO / name
        if not target.exists():
            target.write_bytes(get(NATURAL_EARTH + name).content)

    order = list(COMMONS) + list(CLEVELAND)
    manifest = {k: manifest[k] for k in order}
    (ROOT / "assets" / "manifest.json").write_text(
        json.dumps(manifest, indent=1, ensure_ascii=False), encoding="utf-8")
    for key, m in manifest.items():
        with Image.open(IMAGES / f"{key}.jpg") as im:
            print(f"{key:16} {im.size} {m['license']:14} {m['author'][:50]}")


if __name__ == "__main__":
    main()
