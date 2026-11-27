"""Sunbird AI client (Ugandan-language translation, speech-to-text, text-to-speech).

Docs: https://docs.sunbird.ai — get a token at https://api.sunbird.ai and set
SUNBIRD_TOKEN (sign up at https://api.sunbird.ai/register, copy it from https://api.sunbird.ai/keys).
"""
import logging

from . import config
from .i18n import LANGUAGES, SUNBIRD_VOICES
from .util import encode_multipart, http_json, http_request

log = logging.getLogger(__name__)
BASE = "https://api.sunbird.ai"


def available():
    return bool(config.sunbird_token())


def _headers():
    return {"Authorization": "Bearer " + config.sunbird_token(), "Accept": "application/json"}


def code_for(lang):
    return LANGUAGES.get(lang, {}).get("sunbird")


def translate(text, target_lang, source_lang=None):
    target = code_for(target_lang)
    if not (available() and target and text):
        return None
    body = {"target_language": target, "text": text}
    src = code_for(source_lang) if source_lang else None
    if src and src != target:
        body["source_language"] = src
    try:
        data = http_json("POST", BASE + "/tasks/translate", headers=_headers(), json_body=body, timeout=30)
        return (data.get("output") or {}).get("translated_text")
    except Exception as exc:
        log.warning("Sunbird translate failed: %s", exc)
        return None


def transcribe(audio_bytes, lang, filename="audio.webm", content_type="audio/webm"):
    code = code_for(lang)
    if not (available() and code and audio_bytes):
        return None
    body, ctype = encode_multipart({"language": code}, {"audio": (filename, audio_bytes, content_type)})
    headers = _headers()
    headers["Content-Type"] = ctype
    try:
        _, raw, _ = http_request("POST", BASE + "/tasks/audio/transcriptions", headers=headers, data=body, timeout=60)
        import json
        return (json.loads(raw.decode("utf-8")) or {}).get("audio_transcription")
    except Exception as exc:
        log.warning("Sunbird STT failed: %s", exc)
        return None


def speak_url(text, lang):
    """Return a signed audio URL (valid ~30 min) or None."""
    code = code_for(lang)
    if not (available() and code and text):
        return None
    body = {"text": text[:1500], "language": code, "response_mode": "url"}
    voice = SUNBIRD_VOICES.get(lang)
    if voice:
        body["voice"] = voice
    try:
        data = http_json("POST", BASE + "/tasks/audio/speech", headers=_headers(), json_body=body, timeout=45)
        return data.get("audio_url")
    except Exception as exc:
        log.warning("Sunbird TTS failed: %s", exc)
        return None
