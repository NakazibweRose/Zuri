"""Pre-translate the whole app into Luganda / Acholi (or any language) and SAVE it.

    cd backend
    python -m engine.translate_catalog --langs lg ach          # UI + all destination content
    python -m engine.translate_catalog --langs lg --ui-only     # just the interface

Needs SUNBIRD_TOKEN (Luganda, Acholi, Kiswahili) or an LLM (Chinese, German).
Results go to engine/data/machine_translations.json — commit that file, and the
app shows Luganda/Acholi everywhere even with no internet on demo day.
It resumes where it stopped, so you can re-run it safely.
Machine translations are labelled "MT" in the app and should be reviewed.
"""
import argparse
import sys
import time

from . import i18n, lexicon, sunbird, translate
from .data import seed_data

CONTENT_FIELDS = ("summary", "description", "best_time", "hours", "fees", "how_to_get_there", "accessibility")
LIST_FIELDS = ("activities", "protocols")


def texts_to_translate(ui_only=False):
    items = []
    for key, text in i18n.STRINGS["en"].items():
        items.append(("ui:" + key, text))
    for info in lexicon.TAGS.values():
        items.append(("tag", info["label"]["en"]))
    if ui_only:
        return items
    for d in seed_data.DESTINATIONS:
        for f in CONTENT_FIELDS:
            if d.get(f):
                items.append((d["slug"] + "." + f, d[f]))
        for f in LIST_FIELDS:
            for x in d.get(f, []):
                items.append((d["slug"] + "." + f, x))
    return items


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--langs", nargs="+", default=["lg", "ach"])
    ap.add_argument("--ui-only", action="store_true")
    args = ap.parse_args()

    for lang in args.langs:
        lang = i18n.lang_or_default(lang)
        if lang == "en":
            continue
        if not translate.available_for(lang) or (i18n.LANGUAGES[lang].get("sunbird") and not sunbird.available()):
            print(f"✗ {lang}: no translator. Set SUNBIRD_TOKEN (lg/ach/sw) or LLM_PROVIDER + LLM_API_KEY (zh/de).")
            continue
        items = texts_to_translate(args.ui_only)
        hand = i18n.STRINGS.get(lang, {})
        done = skipped = failed = 0
        start = time.time()
        for n, (where, text) in enumerate(items, 1):
            if where.startswith("ui:") and where[3:] in hand:
                skipped += 1  # a human translation already exists
                continue
            if translate.cached(text, lang):
                skipped += 1
                continue
            out, provider = translate.translate(text, lang)
            if provider and translate.placeholders_ok(text, out) and text.count("\n") == out.count("\n"):
                done += 1
            else:
                failed += 1
                if provider:  # drop translations that broke {placeholders} or menu lines
                    translate._cache.pop((text, lang, "en"), None)
                    translate._save()
            if n % 10 == 0:
                print(f"  {lang}: {n}/{len(items)} …", flush=True)
        print(f"✓ {lang}: {done} new, {skipped} already done, {failed} failed/kept English "
              f"({time.time() - start:.0f}s). Saved to {translate.STORE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
