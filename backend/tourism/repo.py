"""Django ORM implementation of the engine repo interface (see engine/repo.py)."""
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from engine import config
from engine.repo import BaseRepo, parse_date
from engine.util import normalize_phone, same_phone

from .models import (Accommodation, Booking, Destination, Guide, PhonePreference, SafetyAlert, SmsLog,
                     SosRequest)


class DjangoRepo(BaseRepo):
    def destinations(self):
        return [d.to_dict() for d in Destination.objects.filter(is_published=True)]

    def destination(self, slug):
        d = Destination.objects.filter(slug=slug, is_published=True).first()
        return d.to_dict() if d else None

    def accommodations(self):
        out = []
        for a in Accommodation.objects.select_related("destination"):
            d = a.to_dict()
            if d["bookable"] and not d["provider_phone"]:
                d["provider_phone"] = config.demo_provider_phone()
            out.append(d)
        return out

    def accommodation(self, acc_id):
        try:
            a = Accommodation.objects.select_related("destination").get(pk=int(acc_id))
        except (Accommodation.DoesNotExist, TypeError, ValueError):
            return None
        d = a.to_dict()
        if d["bookable"] and not d["provider_phone"]:
            d["provider_phone"] = config.demo_provider_phone()
        return d

    def guides(self, destination_slug=None):
        qs = Guide.objects.select_related("destination")
        if destination_slug:
            qs = qs.filter(destination__slug=destination_slug)
        return [g.to_dict() for g in qs]

    def alerts(self, destination_slug=None):
        now = timezone.now()
        qs = SafetyAlert.objects.filter(active=True).filter(Q(expires_at__isnull=True) | Q(expires_at__gt=now))
        if destination_slug:
            qs = qs.filter(Q(destination__isnull=True) | Q(destination__slug=destination_slug))
        else:
            qs = qs.filter(destination__isnull=True)
        return [a.to_dict() for a in qs.select_related("destination")]

    # ---- bookings
    def create_booking(self, data):
        with transaction.atomic():
            b = Booking.objects.create(
                ref=data.get("ref") or self.new_ref(), accommodation_id=data["accommodation_id"],
                accommodation_name=data["accommodation_name"], traveler_name=data.get("traveler_name", ""),
                traveler_phone=data["traveler_phone"], provider_phone=data.get("provider_phone", ""),
                check_in=parse_date(data["check_in"]), nights=data.get("nights", 1), guests=data.get("guests", 1),
                status=data.get("status", "pending"), channel=data.get("channel", "web"), lang=data.get("lang", "en"),
                price_per_night_ugx=data.get("price_per_night_ugx"))
        return b.to_dict()

    def get_booking(self, ref):
        b = Booking.objects.filter(ref=str(ref)).first()
        return b.to_dict() if b else None

    def update_booking_status(self, ref, status):
        b = Booking.objects.filter(ref=str(ref)).first()
        if not b:
            return None
        b.status = status
        b.save(update_fields=["status", "updated_at"])
        return b.to_dict()

    def bookings_for_phone(self, phone):
        p = normalize_phone(phone)
        return [b.to_dict() for b in Booking.objects.filter(traveler_phone=p)]

    def active_bookings_for(self, accommodation_id):
        return [b.to_dict() for b in Booking.objects.filter(accommodation_id=accommodation_id,
                                                            status__in=["pending", "confirmed"])]

    def all_bookings(self):
        return [b.to_dict() for b in Booking.objects.all()[:500]]

    # ---- misc
    def create_sos(self, data):
        def num(v):
            try:
                return float(v)
            except (TypeError, ValueError):
                return None
        s = SosRequest.objects.create(phone=data.get("phone", ""), channel=data.get("channel", "web"),
                                      message=data.get("message", ""), lat=num(data.get("lat")), lng=num(data.get("lng")))
        return s.to_dict()

    def sos_requests(self):
        return [s.to_dict() for s in SosRequest.objects.all()[:50]]

    def log_sms(self, to, message, status, direction="out"):
        return SmsLog.objects.create(to=to or "", message=message or "", status=(status or "")[:200],
                                     direction=direction).to_dict()

    def recent_sms(self, limit=20):
        return [s.to_dict() for s in SmsLog.objects.all()[:limit]]

    def get_pref(self, phone):
        p = PhonePreference.objects.filter(phone=normalize_phone(phone)).first()
        return p.lang if p else None

    def set_pref(self, phone, lang):
        PhonePreference.objects.update_or_create(phone=normalize_phone(phone), defaults={"lang": lang})


REPO = DjangoRepo()

__all__ = ["DjangoRepo", "REPO", "same_phone"]
