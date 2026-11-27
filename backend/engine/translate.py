"""Translation router with caching.

Luganda, Acholi, Kiswahili -> Sunbird AI (Ugandan-built models)
Chinese, German (and Kiswahili fallback) -> configured LLM
Nothing configured -> original English text is returned and `provider` is None,
so the UI can show "translation unavailable" instead of a wrong translation.
"""
import json
import re
import threading
from pathlib import Path

from . import llm, sunbird
from .i18n import LANGUAGES

# Translations are saved here and committed, so the demo works even if Sunbird/LLM
# are unreachable. Fill it with:  python -m engine.translate_catalog --langs lg ach
STORE = Path(__file__).resolve().parent / "data" / "machine_translations.json"
_cache = {}
_lock = threading.Lock()
_loaded = False


def _load():
    global _loaded
    if _loaded:
        return
    _loaded = True
    try:
        data = json.loads(STORE.read_text("utf-8"))
    except (FileNotFoundError, ValueError):
        return
    for pair, entries in data.items():
        source, target = pair.split(">", 1)
        for text, translated in entries.items():
            _cache[(text, target, source)] = (translated, "saved")


def _save():
    data = {}
    for (text, target, source), (translated, provider) in _cache.items():
        if provider:
            data.setdefault(f"{source}>{target}", {})[text] = translated
    try:
        STORE.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True), "utf-8")
    except OSError:
        pass  # read-only filesystem: keep in memory


def cached(text, target, source="en"):
    """Saved translation or None (never calls an API)."""
    _load()
    hit = _cache.get((text, target, source))
    return hit[0] if hit else None


PLACEHOLDER = re.compile(r"\{\w+\}")


def placeholders_ok(original, translated):
    return sorted(PLACEHOLDER.findall(original)) == sorted(PLACEHOLDER.findall(translated or ""))


def available_for(lang):
    if lang == "en":
        return True
    _load()
    if any(t == lang for (_, t, _s) in _cache):  # saved translations exist
        return True
    if LANGUAGES.get(lang, {}).get("sunbird") and sunbird.available():
        return True
    return llm.available()


def translate(text, target, source="en"):
    """Returns (translated_text, provider_or_None)."""
    if not text or target == source:
        return text, "none-needed"
    _load()
    key = (text, target, source)
    with _lock:
        if key in _cache:
            return _cache[key]
    result, provider = None, None
    if LANGUAGES.get(target, {}).get("sunbird") and LANGUAGES.get(source, {}).get("sunbird"):
        result = sunbird.translate(text, target, source)
        provider = "sunbird" if result else None
    if not result:
        tname = LANGUAGES.get(target, {}).get("name", target)
        sname = LANGUAGES.get(source, {}).get("name", source)
        result = llm.chat(
            f"You are a professional translator for a tourism app. Translate the user's text from {sname} "
            f"into {tname}. Keep names of places, numbers, prices and phone numbers unchanged. "
            "Return only the translation.",
            [{"role": "user", "content": text}], max_tokens=800, temperature=0)
        provider = "llm" if result else None
    out = (result, provider) if result else (text, None)
    if result:
        with _lock:
            _cache[key] = out
            _save()
    return out


def to_english(text, source):
    """Translate a traveller's query into English for matching. Returns text or None."""
    if source == "en" or not text:
        return None
    translated, provider = translate(text, "en", source)
    return translated if provider else None
