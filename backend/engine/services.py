"""Guides, transport and security escorts: trust signals, requests and reviews.

Trust rules (what travellers see):
* "Verified" only when an admin recorded WHO verified the provider, a licence /
  registration number and the date. Demo records say so explicitly.
* Ratings come only from travellers whose request to that provider was
  CONFIRMED (one review per request), so reviews can't be invented or spammed.
* Requests work like stay bookings: provider gets an SMS, replies YES/NO <ref>.
"""
from datetime import date

from . import config, i18n, notify
from .repo import parse_date
from .util import normalize_phone, same_phone

KINDS = ("guide", "transport", "security", "health")


class ServiceError(Exception):
    def __init__(self, code, message=""):
        super().__init__(message or code)
        self.code = code


def trust(repo, p):
    """Public view of a provider with verification + rating summary (never the private phone)."""
    reviews = repo.reviews_for(p["id"])
    ratings = [int(r["rating"]) for r in reviews if r.get("rating")]
    out = {k: p.get(k) for k in ("id", "kind", "name", "destinations", "languages", "description", "vehicle",
                                 "capacity", "price_from_ugx", "price_unit", "verified", "verified_by", "licence_no",
                                 "verified_on", "is_demo", "bookable")}
    # Official public numbers (999, …) are shown; private providers are contacted via a request.
    out["public_phone"] = p.get("phone") if (not p.get("bookable") and p.get("phone")) else None
    out["rating_avg"] = round(sum(ratings) / len(ratings), 1) if ratings else None
    out["rating_count"] = len(ratings)
    out["recent_reviews"] = [{"rating": r["rating"], "comment": r.get("comment", ""), "created_at": r.get("created_at")}
                             for r in sorted(reviews, key=lambda r: r.get("created_at", ""), reverse=True)[:3]]
    return out


def list_for(repo, destination_slug=None, kind=None):
    items = [trust(repo, p) for p in repo.providers(kind, destination_slug)]
    # verified first, then best rated, then bookable, then name
    items.sort(key=lambda p: (not p["verified"], -(p["rating_avg"] or 0), not p["bookable"], p["name"]))
    return items


def request(repo, *, provider_id, traveler_phone, traveler_name="", date_str, pickup="", notes="",
            destination="", people=1, related_booking="", lang="en", async_sms=False, channel="web"):
    p = repo.provider(provider_id)
    if not p:
        raise ServiceError("provider_not_found")
    if not p.get("bookable"):
        raise ServiceError("not_bookable", "Contact this service directly.")
    phone = normalize_phone(traveler_phone)
    if len(phone) < 10:
        raise ServiceError("invalid_phone")
    d = parse_date(date_str)
    if not d or d < date.today():
        raise ServiceError("invalid_date")
    lang = i18n.lang_or_default(lang)
    r = repo.create_service_request({
        "provider_id": p["id"], "provider_name": p["name"], "kind": p["kind"],
        "provider_phone": p.get("phone") or config.demo_provider_phone(),
        "traveler_phone": phone, "traveler_name": (traveler_name or "Guest").strip()[:80],
        "date": d.isoformat(), "pickup": (pickup or "").strip()[:120], "notes": (notes or "").strip()[:300],
        "destination": destination or "", "people": max(1, min(int(people or 1), 30)),
        "related_booking": str(related_booking or ""), "lang": lang, "channel": channel,
        "price_from_ugx": p.get("price_from_ugx"), "status": "pending",
    })
    app = config.app_name()
    send = notify.send_sms_async if async_sms else notify.send_sms
    what = {"guide": "guide", "transport": "transport", "security": "escort"}.get(p["kind"], p["kind"])
    send(repo, phone, i18n.t(lang, "sms.service_received", app=app, ref=r["ref"], name=p["name"], date=r["date"]))
    pickup_txt = f", pick-up: {r['pickup']}" if r["pickup"] else ""
    send(repo, r["provider_phone"],
         f"{app}: NEW {what} request #{r['ref']}: {r['traveler_name']} {phone}, {r['date']}, {r['people']} people"
         f"{pickup_txt}. Reply YES {r['ref']} to accept or NO {r['ref']} to decline.")
    return r


def respond(repo, *, ref, from_phone, accept, send=True):
    r = repo.get_service_request(ref)
    if not r or not same_phone(r.get("provider_phone"), from_phone):
        raise ServiceError("unknown_ref")
    if r["status"] != "pending":
        return r
    r = repo.update_service_request_status(ref, "confirmed" if accept else "rejected")
    if send:
        key = "sms.service_confirmed" if accept else "sms.service_rejected"
        notify.send_sms(repo, r["traveler_phone"], i18n.t(r.get("lang", "en"), key, app=config.app_name(), ref=ref,
                                                          name=r["provider_name"], date=r["date"]))
    return r


def review(repo, *, ref, phone, rating, comment=""):
    """Only the traveller of a CONFIRMED request can review, once."""
    r = repo.get_service_request(ref)
    if not r or not same_phone(r["traveler_phone"], phone):
        raise ServiceError("unknown_ref")
    if r["status"] != "confirmed":
        raise ServiceError("not_confirmed", "You can rate after the provider confirmed your request.")
    if any(str(x.get("request_ref")) == str(ref) for x in repo.reviews_for(r["provider_id"])):
        raise ServiceError("already_reviewed")
    try:
        rating = int(rating)
    except (TypeError, ValueError):
        raise ServiceError("invalid_rating") from None
    if not 1 <= rating <= 5:
        raise ServiceError("invalid_rating")
    return repo.add_review({"provider_id": r["provider_id"], "request_ref": str(ref), "rating": rating,
                            "comment": (comment or "").strip()[:300], "traveler_phone": normalize_phone(phone)})


def public_view(r):
    return {k: r.get(k) for k in ("ref", "provider_id", "provider_name", "kind", "date", "pickup", "people",
                                  "destination", "related_booking", "status", "created_at")}
