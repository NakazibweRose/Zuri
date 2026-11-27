"""Booking requests shared by web, USSD and SMS.

Flow: traveller requests -> status "pending" -> provider gets SMS -> provider
replies YES/NO <ref> -> status "confirmed"/"rejected" -> traveller gets SMS.
A booking is NEVER shown as confirmed until the provider confirms on the server.
"""
from datetime import date

from . import config, i18n, notify
from .repo import overlaps, parse_date
from .util import normalize_phone, same_phone


class BookingError(Exception):
    def __init__(self, code, message=""):
        super().__init__(message or code)
        self.code = code


def check_availability(repo, acc, check_in, nights):
    """Server-side double-booking protection: count overlapping active bookings."""
    rooms = int(acc.get("rooms") or 0)
    taken = 0
    for b in repo.active_bookings_for(acc["id"]):
        b_in = parse_date(b["check_in"])
        if b_in and overlaps(check_in, nights, b_in, int(b.get("nights", 1))):
            taken += 1
    return taken < rooms


def create(repo, *, accommodation_id, traveler_phone, traveler_name="", check_in, nights=1, guests=1,
           channel="web", lang="en", send=True, async_sms=False):
    acc = repo.accommodation(accommodation_id)
    if not acc:
        raise BookingError("accommodation_not_found")
    if not acc.get("bookable"):
        raise BookingError("not_bookable", "This place takes bookings directly.")
    phone = normalize_phone(traveler_phone)
    if len(phone) < 10:
        raise BookingError("invalid_phone")
    d = parse_date(check_in)
    if not d or d < date.today():
        raise BookingError("invalid_date")
    nights = max(1, min(int(nights or 1), 30))
    guests = max(1, min(int(guests or 1), 20))
    if not check_availability(repo, acc, d, nights):
        raise BookingError("fully_booked")
    lang = i18n.lang_or_default(lang)
    booking = repo.create_booking({
        "accommodation_id": acc["id"], "accommodation_name": acc["name"], "traveler_phone": phone,
        "traveler_name": (traveler_name or "").strip()[:80] or "Guest", "check_in": d.isoformat(),
        "nights": nights, "guests": guests, "channel": channel, "lang": lang,
        "provider_phone": acc.get("provider_phone") or config.demo_provider_phone(),
        "price_per_night_ugx": acc.get("price_from_ugx"), "status": "pending",
    })
    if send:
        app = config.app_name()
        sender = notify.send_sms_async if async_sms else notify.send_sms
        sender(repo, phone, i18n.t(lang, "sms.request_received", app=app, ref=booking["ref"], stay=acc["name"],
                                   date=booking["check_in"], guests=guests))
        # Provider messages in English + Kiswahili-friendly YES/NO keywords
        sender(repo, booking["provider_phone"], i18n.t("en", "sms.provider_new", app=app, ref=booking["ref"],
                                                       name=booking["traveler_name"], phone=phone,
                                                       date=booking["check_in"], nights=nights, guests=guests))
    return booking


def respond(repo, *, ref, from_phone, accept, send=True):
    """Provider accepts/declines. Only the listing's provider phone may respond."""
    booking = repo.get_booking(ref)
    if not booking or not same_phone(booking.get("provider_phone"), from_phone):
        raise BookingError("unknown_ref")
    if booking["status"] != "pending":
        return booking
    status = "confirmed" if accept else "rejected"
    booking = repo.update_booking_status(ref, status)
    if send:
        app = config.app_name()
        key = "sms.confirmed" if accept else "sms.rejected"
        notify.send_sms(repo, booking["traveler_phone"], i18n.t(booking.get("lang", "en"), key, app=app, ref=ref,
                                                               stay=booking["accommodation_name"], date=booking["check_in"]))
    return booking


def public_view(b):
    """What a traveller may see about their own booking."""
    return {k: b.get(k) for k in ("ref", "accommodation_id", "accommodation_name", "check_in", "nights", "guests",
                                  "status", "channel", "created_at")}
