"""Translation router with caching.

Luganda, Acholi, Kiswahili -> Sunbird AI (Ugandan-built models)
Chinese, German (and Kiswahili fallback) -> configured LLM
Nothing configured -> original English text is returned and `provider` is None,
so the UI can show "translation unavailable" instead of a wrong translation.
"""
import threading

from . import llm, sunbird
from .i18n import LANGUAGES

_cache = {}
_lock = threading.Lock()


def available_for(lang):
    if lang == "en":
        return True
    if LANGUAGES.get(lang, {}).get("sunbird") and sunbird.available():
        return True
    return llm.available()


def translate(text, target, source="en"):
    """Returns (translated_text, provider_or_None)."""
    if not text or target == source:
        return text, "none-needed"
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
    return out


def to_english(text, source):
    """Translate a traveller's query into English for matching. Returns text or None."""
    if source == "en" or not text:
        return None
    translated, provider = translate(text, "en", source)
    return translated if provider else None
