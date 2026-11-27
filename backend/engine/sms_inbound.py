"""Two-way SMS (Africa's Talking incoming messages callback).

Providers reply   YES 1042 / NO 1042   to accept or decline a booking.
Travellers text   what they want to experience, e.g. "ostriches" or
                  "nataka kuona tembo", and get suggestions back.
Anyone can text   HELP / SOS for emergency numbers.
"""
import re

from . import bookings, config, i18n, notify, recommender, services
from .ussd import short_name
from .util import has_cjk, normalize, truncate

YES = r"(yes|y|ok|accept|ndiyo|sawa|ja|yee|ye|kale|是|好)"
NO = r"(no|n|decline|reject|hapana|nein|nedda|pe|不)"
HELP_WORDS = {"help", "sos", "msaada", "hilfe", "obuyambi", "kony", "救命", "帮助", "emergency", "dharura"}

LANG_HINTS = {
    "sw": ["nataka", "wapi", "kuona", "ninaweza", "naomba", "safari ya", "karibu", "tafadhali"],
    "lg": ["njagala", "nsobola", "okulaba", "wa we", "nkwagala", "mwattu", "ssebo", "nnyabo", "ndaba"],
    "de": ["ich", "wo kann", "mochte", "sehen", "bitte", "und", "wir"],
    "ach": ["amito", "kwene", "neno", "apwoyo"],
}


def guess_lang(text, fallback="en"):
    if has_cjk(text):
        return "zh"
    norm = " " + normalize(text) + " "
    best, hits = fallback, 0
    for lang, words in LANG_HINTS.items():
        n = sum(1 for w in words if f" {w} " in norm or norm.strip().startswith(w + " "))
        if n > hits:
            best, hits = lang, n
    return best


def handle(repo, from_phone, text, send=True):
    """Returns a dict describing the action (and the reply text)."""
    raw = (text or "").strip()
    norm = normalize(raw)
    app = config.app_name()
    lang = repo.get_pref(from_phone) or guess_lang(raw, config.default_lang())

    m_yes = re.match(rf"^{YES}\s*#?\s*(\d{{4,5}})\b", norm)
    m_no = re.match(rf"^{NO}\s*#?\s*(\d{{4,5}})\b", norm)
    if m_yes or m_no:
        ref = (m_yes or m_no).group(2)
        try:
            b = bookings.respond(repo, ref=ref, from_phone=from_phone, accept=bool(m_yes), send=send)
            reply = i18n.t("en", "sms.provider_ack", ref=ref, status=b["status"].upper())
        except bookings.BookingError:
            try:  # guide / transport / escort request
                r = services.respond(repo, ref=ref, from_phone=from_phone, accept=bool(m_yes), send=send)
                reply = i18n.t("en", "sms.provider_ack", ref=ref, status=r["status"].upper())
            except services.ServiceError:
                reply = i18n.t("en", "sms.unknown_ref", ref=ref)
        if send:
            notify.send_sms(repo, from_phone, reply)
        return {"action": "booking_response", "ref": ref, "reply": reply}

    if norm in HELP_WORDS or norm.split(" ")[0] in HELP_WORDS:
        repo.create_sos({"phone": from_phone, "channel": "sms", "message": raw[:300]})
        reply = i18n.t(lang, "sms.emergency", app=app)
        if send:
            notify.send_sms(repo, from_phone, reply)
            if config.safety_admin_phone():
                notify.send_sms(repo, config.safety_admin_phone(), f"{app} SOS from {from_phone} via SMS: {raw[:100]}")
        return {"action": "emergency", "reply": reply}

    m_lang = re.match(r"^lang(uage)?\s+(\w+)$", norm)
    if m_lang:
        new = i18n.lang_or_default(m_lang.group(2))
        repo.set_pref(from_phone, new)
        reply = i18n.t(new, "ussd.lang_set")
        if send:
            notify.send_sms(repo, from_phone, reply)
        return {"action": "language", "lang": new, "reply": reply}

    if len(norm) < 2:
        reply = i18n.t(lang, "sms.help", app=app)
        if send:
            notify.send_sms(repo, from_phone, reply)
        return {"action": "help", "reply": reply}

    result = recommender.search(repo, raw, lang=lang, limit=3)
    reply = sms_suggestions(result, lang)
    if send:
        notify.send_sms(repo, from_phone, reply)
    return {"action": "suggestions", "reply": reply, "lang": lang, "tags": result["tags"]}


def sms_suggestions(result, lang, limit=3):
    app = config.app_name()
    lines = [i18n.t(lang, "sms.suggest_intro", app=app)]
    for i, r in enumerate(result["results"][:limit]):
        why = ", ".join(r["why"][:2])
        stay = next((s["name"].replace(" (Demo)", "") for s in r["stays"] if s.get("bookable")), None)
        line = f"{i + 1}) {short_name(r['name'])}" + (f" - {why}" if why else "")
        if stay:
            line += f". Stay: {stay}"
        lines.append(line)
    return truncate("\n".join(lines), 459)  # max 3 SMS segments
