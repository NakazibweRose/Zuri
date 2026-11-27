"""Voice IVR (Africa's Talking Voice).

Call flow
  1. Language: 1 English, 2 Kiswahili, 3 Luganda, 4 Acholi
  2. Menu: 1 wildlife, 2 waterfalls, 3 culture, 4 birds  -> spoken suggestions + SMS
           9 ask your own question -> <Record> -> answer by SMS
  Luganda/Acholi/Kiswahili prompts are spoken with Sunbird AI text-to-speech
  (<Play>) when SUNBIRD_TOKEN is set; otherwise English <Say> is used.

Recorded questions are processed in a background thread (speech-to-text ->
search -> SMS), because transcription + AI takes longer than a caller should
wait in silence.

Session state is kept in memory keyed by sessionId, so run ONE worker process
(gunicorn --workers 1 --threads 8). That is what the Dockerfile does.
"""
import logging
import threading
import time
from xml.sax.saxutils import escape, quoteattr

from . import config, i18n, notify, recommender, sunbird
from .lexicon import CATEGORY_TAGS
from .sms_inbound import sms_suggestions
from .ussd import LANG_CHOICES, short_name
from .util import http_request

log = logging.getLogger(__name__)
_sessions = {}
_audio_cache = {}
_lock = threading.Lock()


def _callback():
    base = config.public_base_url()
    return f' callbackUrl={quoteattr(base + "/at/voice")}' if base else ""


def prompt(text, lang):
    """<Play> Sunbird audio for Ugandan languages, otherwise <Say>."""
    if lang in ("lg", "ach", "sw") and sunbird.available():
        key = (text, lang)
        now = time.time()
        with _lock:
            cached = _audio_cache.get(key)
        if cached and now - cached[1] < 25 * 60:  # signed URLs last ~30 min
            url = cached[0]
        else:
            url = sunbird.speak_url(text, lang)
            if url:
                with _lock:
                    _audio_cache[key] = (url, now)
        if url:
            return f"<Play url={quoteattr(url)}/>"
    if lang in ("lg", "ach"):  # no TTS available: fall back to English words
        return None
    return f"<Say>{escape(text)}</Say>"


def _say(lang, key, **kw):
    text = i18n.t(lang, key, app=config.app_name(), **kw)
    p = prompt(text, lang)
    if p is None:
        p = f"<Say>{escape(i18n.t('en', key, app=config.app_name(), **kw))}</Say>"
    return p


def _xml(inner):
    return f'<?xml version="1.0" encoding="UTF-8"?><Response>{inner}</Response>'


def _menu_inner(lang):
    return f'<GetDigits numDigits="1" timeout="20"{_callback()}>{_say(lang, "voice.menu")}</GetDigits>'


def _menu(lang):
    return _xml(_menu_inner(lang))


def handle(repo, params):
    session = params.get("sessionId", "")
    caller = params.get("callerNumber", "")
    if params.get("isActive", "1") == "0":
        with _lock:
            _sessions.pop(session, None)
        return _xml("")
    digits = (params.get("dtmfDigits") or "").strip()
    recording = params.get("recordingUrl")
    with _lock:
        state = _sessions.setdefault(session, {"step": "start", "lang": "en"})
    lang = state["lang"]

    if recording and state["step"] == "recording":
        threading.Thread(target=answer_recording, args=(repo, caller, recording, lang), daemon=True).start()
        state["step"] = "done"
        return _xml(_say(lang, "voice.thanks_sms"))

    if state["step"] == "start" or (state["step"] == "lang" and not digits):
        state["step"] = "lang"
        return _xml(f'<GetDigits numDigits="1" timeout="20"{_callback()}>'
                    f'<Say>{escape(i18n.t("en", "voice.welcome", app=config.app_name()))}</Say></GetDigits>')

    if state["step"] == "lang":
        state["lang"] = lang = LANG_CHOICES.get(digits, "en")
        repo.set_pref(caller, lang)
        state["step"] = "menu"
        return _menu(lang)

    if state["step"] == "menu":
        if digits == "9":
            state["step"] = "recording"
            return _xml(f'<Record finishOnKey="#" maxLength="20" trimSilence="true" playBeep="true"{_callback()}>'
                        f'{_say(lang, "voice.ask")}</Record>')
        tags = CATEGORY_TAGS.get(digits)
        if not tags:
            return _xml(_say(lang, "voice.invalid") + _menu_inner(lang))
        result = recommender.search(repo, " ".join(tags), lang="en", limit=3)
        names = ", ".join(short_name(r["name"]).replace(" NP", " National Park") for r in result["results"])
        notify.send_sms_async(repo, caller, sms_suggestions(result, lang))
        state["step"] = "done"
        return _xml(_say(lang, "voice.results", list=names))

    return _xml("")


def answer_recording(repo, caller, recording_url, lang):
    """Background: download recording -> Sunbird STT -> search -> SMS."""
    try:
        text = None
        if sunbird.available():
            _, audio, headers = http_request("GET", recording_url, timeout=30)
            ctype = headers.get("Content-Type", "audio/mpeg")
            ext = "wav" if "wav" in ctype else "mp3"
            text = sunbird.transcribe(audio, lang, filename=f"call.{ext}", content_type=ctype)
        if not text:
            notify.send_sms(repo, caller, i18n.t(lang, "sms.help", app=config.app_name()))
            return
        log.info("Voice question from %s (%s): %s", caller, lang, text)
        result = recommender.search(repo, text, lang=lang, limit=3)
        notify.send_sms(repo, caller, sms_suggestions(result, lang))
    except Exception as exc:  # never crash the worker
        log.warning("Voice answer failed: %s", exc)
        notify.send_sms(repo, caller, i18n.t(lang, "sms.help", app=config.app_name()))
