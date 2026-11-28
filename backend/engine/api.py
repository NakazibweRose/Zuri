"""Framework-independent HTTP routing.

Both the Django app and the zero-dependency lite server call `handle(...)`, so
behaviour is identical and fully unit-tested without Django.

handle() returns (status_code, content_type, body_text).
"""
import json
import logging
import re
import threading
import urllib.parse

from . import bookings, config, i18n, llm, notify, planner, qa, recommender, services, sms_inbound, sunbird, translate, ussd, voice
from .lexicon import TAGS, label

log = logging.getLogger(__name__)
JSON = "application/json; charset=utf-8"


def _json(status, data):
    return status, JSON, json.dumps(data, ensure_ascii=False, default=str)


def _form(body):
    return {k: v[0] for k, v in urllib.parse.parse_qs((body or b"").decode("utf-8", "replace"),
                                                     keep_blank_values=True).items()}


def _body_json(body):
    try:
        return json.loads((body or b"{}").decode("utf-8") or "{}")
    except ValueError:
        return {}


def features():
    return {
        "llm": llm.available(),
        "sunbird": sunbird.available(),
        "sms": bool(config.at_api_key()),
        "at_environment": "sandbox" if config.at_is_sandbox() else "live",
        "translation": {code: translate.available_for(code) for code in i18n.LANGUAGES},
        "server_speech": {code: bool(info.get("sunbird")) and sunbird.available() for code, info in i18n.LANGUAGES.items()},
    }


def destination_card(repo, d, lang):
    summary, mt = recommender.localized_summary(d, lang)
    return {"slug": d["slug"], "name": d["name"], "icon": d.get("icon", "📍"), "region": d["region"],
            "summary": summary, "machine_translated": mt, "tags": d.get("tags", []),
            "tag_labels": [label(t, lang) for t in d.get("tags", [])[:4]],
            "budget_level": d.get("budget_level"), "family_friendly": d.get("family_friendly"),
            "image_url": d.get("image_url", ""), "lat": d["lat"], "lng": d["lng"]}


TRANSLATABLE = ("description", "best_time", "hours", "fees", "how_to_get_there", "accessibility")


def destination_detail(repo, slug, lang, do_translate=False):
    d = repo.destination(slug)
    if not d:
        return None
    out = dict(d)
    out["summary"], out["summary_machine_translated"] = recommender.localized_summary(d, lang)
    out["machine_translated_fields"] = []
    if do_translate and lang != "en" and translate.available_for(lang):
        for field in TRANSLATABLE:
            if d.get(field):
                text, provider = translate.translate(d[field], lang)
                if provider:
                    out[field] = text
                    out["machine_translated_fields"].append(field)
        for field in ("activities", "protocols"):
            items = []
            for item in d.get(field, []):
                text, provider = translate.translate(item, lang)
                items.append(text)
            out[field] = items
    out["tag_labels"] = [label(t, lang) for t in d.get("tags", [])]
    out["stays"] = recommender.nearby_accommodations(repo, d, limit=6)
    for s in out["stays"]:
        s.pop("provider_phone", None)  # never expose provider numbers publicly
    providers = services.list_for(repo, slug)
    out["guides"] = [p for p in providers if p["kind"] == "guide"]
    out["transport"] = [p for p in providers if p["kind"] == "transport"]
    out["security"] = [p for p in providers if p["kind"] in ("security", "health")]
    out["enquiries"] = qa.enquiries(d)
    out["alerts"] = repo.alerts(slug)
    out["emergency_contacts"] = repo.emergency_contacts()
    return out


def stats(repo):
    all_b = repo.all_bookings()
    by_status = {}
    earnings = 0
    for b in all_b:
        by_status[b["status"]] = by_status.get(b["status"], 0) + 1
        if b["status"] == "confirmed" and b.get("price_per_night_ugx"):
            earnings += int(b["price_per_night_ugx"]) * int(b.get("nights", 1))
    by_channel = {}
    for b in all_b:
        by_channel[b.get("channel", "web")] = by_channel.get(b.get("channel", "web"), 0) + 1
    reqs = repo.all_service_requests()
    return {"service_requests_total": len(reqs),
            "recent_service_requests": sorted(reqs, key=lambda r: r.get("created_at", ""), reverse=True)[:10],
            "bookings_total": len(all_b), "bookings_by_status": by_status, "bookings_by_channel": by_channel,
            "community_earnings_ugx": earnings, "providers": len([a for a in repo.accommodations() if a.get("bookable")]),
            "destinations": len(repo.destinations()),
            "recent_sms": repo.recent_sms(15), "sos_requests": repo.sos_requests()[-10:],
            "recent_bookings": sorted(all_b, key=lambda b: b.get("created_at", ""), reverse=True)[:15]}


def handle(repo, method, path, query=None, body=b"", content_type="", headers=None):
    query = query or {}
    headers = {k.lower(): v for k, v in (headers or {}).items()}
    path = "/" + path.strip("/")
    method = method.upper()
    lang = i18n.lang_or_default(query.get("lang") or headers.get("x-lang"))

    try:
        # ------------------------------------------------------------- Africa's Talking
        if path == "/at/ussd" and method in ("POST", "GET"):
            f = _form(body) if method == "POST" else dict(query)
            return 200, "text/plain; charset=utf-8", ussd.handle(repo, f.get("sessionId", ""), f.get("phoneNumber", ""),
                                                               f.get("text", ""), f.get("serviceCode", ""))
        if path == "/at/sms" and method == "POST":
            f = _form(body)
            sender, text = f.get("from", ""), f.get("text", "")
            repo.log_sms(sender, text, "received", direction="in")
            threading.Thread(target=sms_inbound.handle, args=(repo, sender, text), daemon=True).start()
            return 200, "text/plain", "OK"
        if path == "/at/sms/delivery":
            return 200, "text/plain", "OK"
        if path == "/at/voice" and method == "POST":
            return 200, "application/xml", voice.handle(repo, _form(body))

        # ------------------------------------------------------------- public API
        if path == "/api/health":
            return _json(200, {"ok": True, "app": config.app_name()})
        if path == "/api/config":
            return _json(200, {"app_name": config.app_name(), "languages": i18n.LANGUAGES,
                               "sos_sms_number": config.get("SOS_SMS_NUMBER"),
                               "review_status": i18n.REVIEW_STATUS, "features": features(),
                               "emergency_contacts": repo.emergency_contacts(),
                               "popular_tags": [{"tag": t, "label": label(t, lang),
                                                 "labels": {c: label(t, c) for c in i18n.LANGUAGES}} for t in
                                                ("ostrich", "gorilla", "waterfall", "birds", "culture", "adventure",
                                                 "honeymoon", "family")]})
        m = re.fullmatch(r"/api/i18n/(\w+)", path)
        if m:
            return _json(200, i18n.bundle(m.group(1)))
        if path == "/api/search":
            data = _body_json(body) if method == "POST" else query
            lang = i18n.lang_or_default(data.get("lang") or lang)
            return _json(200, recommender.search(repo, data.get("q", ""), lang=lang, limit=int(data.get("limit", 5))))
        if path == "/api/destinations":
            return _json(200, {"results": [destination_card(repo, d, lang) for d in repo.destinations()
                                           if d.get("is_published", True)]})
        m = re.fullmatch(r"/api/destinations/([\w-]+)", path)
        if m and method == "GET":
            d = destination_detail(repo, m.group(1), lang, do_translate=query.get("translate") == "1")
            return _json(200, d) if d else _json(404, {"error": "not_found"})
        m = re.fullmatch(r"/api/destinations/([\w-]+)/ask", path)
        if m and method == "POST":
            data = _body_json(body)
            res = qa.answer(repo, m.group(1), data.get("question", ""), i18n.lang_or_default(data.get("lang") or lang),
                            data.get("history"))
            return _json(404 if res.get("error") else 200, res)
        if path == "/api/plan" and method == "POST":
            data = _body_json(body)
            budget = data.get("budget_ugx")
            budget = int(re.sub(r"\D", "", str(budget))) if budget and re.sub(r"\D", "", str(budget)) else None
            return _json(200, planner.plan(repo, data.get("days", 3), data.get("interests", ""), budget,
                                           i18n.lang_or_default(data.get("lang") or lang)))
        if path == "/api/bookings" and method == "POST":
            data = _body_json(body)
            try:
                b = bookings.create(repo, accommodation_id=data.get("accommodation_id"), traveler_phone=data.get("phone"),
                                    traveler_name=data.get("name", ""), check_in=data.get("check_in"),
                                    nights=data.get("nights", 1), guests=data.get("guests", 1), channel="web",
                                    lang=i18n.lang_or_default(data.get("lang") or lang), async_sms=True)
            except bookings.BookingError as e:
                return _json(400, {"error": e.code, "message": str(e)})
            out = bookings.public_view(b)
            tr = data.get("transport") or {}
            if tr.get("provider_id"):
                try:
                    r = services.request(repo, provider_id=tr["provider_id"], traveler_phone=data.get("phone"),
                                         traveler_name=data.get("name", ""), date_str=b["check_in"],
                                         pickup=tr.get("pickup", ""), people=data.get("guests", 1),
                                         related_booking=b["ref"], lang=b.get("lang", "en"), async_sms=True)
                    out["transport"] = services.public_view(r)
                except services.ServiceError as e:
                    out["transport_error"] = e.code
            return _json(201, out)
        if path == "/api/bookings/status":
            phone = query.get("phone", "")
            refs = [r for r in query.get("refs", "").split(",") if r]
            out = []
            for ref in refs[:20]:
                b = repo.get_booking(ref)
                from .util import same_phone
                if b and same_phone(b["traveler_phone"], phone):
                    out.append(bookings.public_view(b))
            return _json(200, {"bookings": out})
        if path == "/api/providers":
            return _json(200, {"providers": services.list_for(repo, query.get("destination"), query.get("kind"))})
        if path == "/api/services/request" and method == "POST":
            data = _body_json(body)
            try:
                r = services.request(repo, provider_id=data.get("provider_id"), traveler_phone=data.get("phone"),
                                     traveler_name=data.get("name", ""), date_str=data.get("date"),
                                     pickup=data.get("pickup", ""), notes=data.get("notes", ""),
                                     people=data.get("people", 1), destination=data.get("destination", ""),
                                     lang=i18n.lang_or_default(data.get("lang") or lang), async_sms=True)
            except services.ServiceError as e:
                return _json(400, {"error": e.code, "message": str(e)})
            return _json(201, services.public_view(r))
        if path == "/api/services/status":
            from .util import same_phone
            phone = query.get("phone", "")
            out = []
            for ref in [x for x in query.get("refs", "").split(",") if x][:20]:
                r = repo.get_service_request(ref)
                if r and same_phone(r["traveler_phone"], phone):
                    out.append(services.public_view(r))
            return _json(200, {"requests": out})
        if path == "/api/reviews" and method == "POST":
            data = _body_json(body)
            try:
                services.review(repo, ref=data.get("ref"), phone=data.get("phone"), rating=data.get("rating"),
                                comment=data.get("comment", ""))
            except services.ServiceError as e:
                return _json(400, {"error": e.code, "message": str(e)})
            return _json(201, {"ok": True})
        if path == "/api/sos" and method == "POST":
            data = _body_json(body)
            phone = data.get("phone", "")
            rec = repo.create_sos({"phone": phone, "channel": "web", "message": str(data.get("message", ""))[:300],
                                   "lat": data.get("lat"), "lng": data.get("lng")})
            app = config.app_name()
            if phone:
                notify.send_sms_async(repo, phone, i18n.t(lang, "sms.emergency", app=app))
            if config.safety_admin_phone():
                where = f" at {data.get('lat')},{data.get('lng')}" if data.get("lat") else ""
                notify.send_sms_async(repo, config.safety_admin_phone(), f"{app} SOS (web) from {phone or 'unknown'}{where}")
            return _json(201, {"ok": True, "emergency_contacts": repo.emergency_contacts(), "id": rec.get("id")})
        if path == "/api/alerts":
            return _json(200, {"alerts": repo.alerts(query.get("destination")),
                               "emergency_contacts": repo.emergency_contacts()})
        if path == "/api/speech/transcribe" and method == "POST":
            if not sunbird.available():
                return _json(503, {"error": "speech_unavailable"})
            text = sunbird.transcribe(body, lang, filename="speech.webm", content_type=content_type or "audio/webm")
            return _json(200 if text else 502, {"text": text or "", "lang": lang})
        if path == "/api/speech/tts" and method == "POST":
            data = _body_json(body)
            url = sunbird.speak_url(str(data.get("text", ""))[:1500], i18n.lang_or_default(data.get("lang") or lang))
            return _json(200 if url else 503, {"audio_url": url})
        if path == "/api/stats":
            token = config.get("ADMIN_TOKEN")
            if token and headers.get("x-admin-token") != token and query.get("token") != token:
                return _json(403, {"error": "forbidden"})
            return _json(200, stats(repo))
        if path == "/api/tags":
            return _json(200, {"tags": [{"tag": t, "label": label(t, lang)} for t in TAGS]})
    except Exception as exc:  # last line of defence: keep the demo alive
        log.exception("API error on %s %s", method, path)
        return _json(500, {"error": "server_error", "detail": str(exc)[:200]})

    return _json(404, {"error": "not_found", "path": path})
