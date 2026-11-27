"""Download a real, freely-licensed photo for every destination from Wikimedia Commons.

    python scripts/fetch_images.py            # fetch missing photos
    python scripts/fetch_images.py --force    # re-fetch all
    python scripts/fetch_images.py --only sipi-falls

Saves frontend/images/<slug>.jpg and frontend/images/credits.json (photographer +
licence), which the app shows under each photo, as CC licences require.

ALWAYS look at the downloaded photos before the demo. If one is wrong, pick a
better photo on commons.wikimedia.org and put its exact file name in OVERRIDES
below (e.g. "File:Sipi Falls Uganda.jpg"), then run with --only <slug> --force.
Standard library only.
"""
import argparse
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from engine.data.seed_data import DESTINATIONS  # noqa: E402

OUT = ROOT / "frontend" / "images"
API = "https://commons.wikimedia.org/w/api.php"
HEADERS = {"User-Agent": "EchoTrail/1.0 (hackathon project; https://github.com/NakazibweRose/Zuri)"}

# Search phrases that tend to return good landscape photos.
QUERIES = {
    "kidepo-valley-np": ["Kidepo Valley National Park", "Kidepo"],
    "pian-upe-wr": ["Pian Upe", "Pian Upe Wildlife Reserve"],
    "murchison-falls-np": ["Murchison Falls Uganda", "Murchison Falls National Park"],
    "queen-elizabeth-np": ["Queen Elizabeth National Park Uganda", "Kazinga Channel"],
    "bwindi-np": ["Bwindi Impenetrable gorilla", "Bwindi Impenetrable Forest"],
    "lake-mburo-np": ["Lake Mburo National Park zebra", "Lake Mburo"],
    "sipi-falls": ["Sipi Falls", "Sipi Falls Uganda"],
    "jinja-source-of-the-nile": ["Source of the Nile Jinja", "Jinja Nile rafting"],
    "mabamba-swamp": ["Shoebill Uganda", "Mabamba"],
    "ndere-cultural-centre": ["Ndere Cultural Centre", "Ugandan traditional dance"],
    "kasubi-tombs": ["Kasubi Tombs", "Kasubi"],
    "lake-bunyonyi": ["Lake Bunyonyi", "Bunyonyi"],
    "ziwa-rhino-sanctuary": ["Ziwa Rhino Sanctuary", "white rhino Uganda Ziwa"],
    "ssese-islands": ["Ssese Islands", "Kalangala Lake Victoria"],
    "entebbe-botanical-gardens": ["Entebbe Botanical Gardens", "Entebbe botanical garden"],
}

# Set an exact Commons file name here to force a specific photo.
OVERRIDES = {
    # "sipi-falls": "File:Example.jpg",
}

BAD_WORDS = re.compile(r"map|locator|logo|flag|coat of arms|diagram|chart|sign|stamp|svg|banknote|plan\b", re.I)


def api(params):
    params = {**params, "format": "json", "formatversion": "2"}
    req = urllib.request.Request(API + "?" + urllib.parse.urlencode(params), headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


IMAGEINFO = {"prop": "imageinfo", "iiprop": "url|size|mime|extmetadata", "iiurlwidth": "1400"}


def candidates_for(query):
    data = api({"action": "query", "generator": "search", "gsrsearch": f"{query} filetype:bitmap",
                "gsrnamespace": "6", "gsrlimit": "15", **IMAGEINFO})
    pages = sorted((data.get("query") or {}).get("pages", []), key=lambda p: p.get("index", 0))
    return pages


def by_title(title):
    data = api({"action": "query", "titles": title, **IMAGEINFO})
    return (data.get("query") or {}).get("pages", [])


def good(page):
    info = (page.get("imageinfo") or [{}])[0]
    if info.get("mime") not in ("image/jpeg", "image/png", "image/webp"):
        return False
    if BAD_WORDS.search(page.get("title", "")):
        return False
    w, h = info.get("width", 0), info.get("height", 0)
    return w >= 900 and h >= 500 and w >= h * 1.15  # landscape, big enough


def strip_html(text):
    return re.sub(r"<[^>]+>", "", text or "").strip()


def credit(page):
    info = page["imageinfo"][0]
    meta = info.get("extmetadata") or {}
    return {
        "title": page["title"],
        "author": strip_html((meta.get("Artist") or {}).get("value")) or "Unknown",
        "license": strip_html((meta.get("LicenseShortName") or {}).get("value")) or "See source",
        "source": info.get("descriptionurl") or "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(page["title"]),
    }


def download(url, path):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=60) as r:
        path.write_bytes(r.read())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--only")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    credits_path = OUT / "credits.json"
    credits = json.loads(credits_path.read_text("utf-8")) if credits_path.exists() else {}

    for d in DESTINATIONS:
        slug = d["slug"]
        if args.only and slug != args.only:
            continue
        target = OUT / f"{slug}.jpg"
        if target.exists() and not args.force:
            print(f"✓ {slug}: already have a photo")
            continue
        chosen = None
        try:
            if slug in OVERRIDES:
                chosen = next(iter(by_title(OVERRIDES[slug])), None)
            else:
                for q in QUERIES.get(slug, [d["name"]]):
                    chosen = next((p for p in candidates_for(q) if good(p)), None)
                    if chosen:
                        break
            if not chosen or not chosen.get("imageinfo"):
                print(f"✗ {slug}: no suitable photo found — add one to OVERRIDES")
                continue
            info = chosen["imageinfo"][0]
            download(info.get("thumburl") or info["url"], target)
            credits[slug] = credit(chosen)
            print(f"✓ {slug}: {chosen['title']}  ({credits[slug]['license']}, {credits[slug]['author'][:40]})")
        except Exception as exc:  # keep going with the others
            print(f"✗ {slug}: {exc}")

    credits_path.write_text(json.dumps(credits, indent=2, ensure_ascii=False), "utf-8")
    print(f"\nSaved to {OUT}. Open the folder and CHECK every photo before the demo.")


if __name__ == "__main__":
    main()
