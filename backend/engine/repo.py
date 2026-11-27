"""Data access.

The engine talks to a "repo" object, never to a database directly. That keeps
all business logic testable without Django:

* MemoryRepo (here)       — loads the seed data into memory. Used by tests and
                            by the zero-dependency lite server.
* DjangoRepo (backend/tourism/repo.py) — the same methods on the Django ORM.

Every method returns plain dicts.
"""
import copy
import random
import threading
from datetime import date, datetime, timedelta, timezone

from . import config
from .data import seed_data


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class BaseRepo:
    # ---- catalogue
    def destinations(self):
        raise NotImplementedError

    def destination(self, slug):
        return next((d for d in self.destinations() if d["slug"] == slug), None)

    def accommodations(self):
        raise NotImplementedError

    def accommodation(self, acc_id):
        return next((a for a in self.accommodations() if str(a["id"]) == str(acc_id)), None)

    # ---- service providers (guides, transport, security, health)
    def providers(self, kind=None, destination_slug=None):
        raise NotImplementedError

    def provider(self, provider_id):
        return next((p for p in self.providers() if str(p["id"]) == str(provider_id)), None)

    def guides(self, destination_slug=None):
        return self.providers("guide", destination_slug)

    def alerts(self, destination_slug=None):
        raise NotImplementedError

    def emergency_contacts(self):
        return copy.deepcopy(seed_data.EMERGENCY_CONTACTS)

    # ---- bookings
    def create_booking(self, data):
        raise NotImplementedError

    def get_booking(self, ref):
        raise NotImplementedError

    def update_booking_status(self, ref, status):
        raise NotImplementedError

    def bookings_for_phone(self, phone):
        raise NotImplementedError

    def active_bookings_for(self, accommodation_id):
        """Pending + confirmed bookings for one accommodation."""
        raise NotImplementedError

    def all_bookings(self):
        raise NotImplementedError

    # ---- service requests (guide / transport / escort) and reviews
    def create_service_request(self, data):
        raise NotImplementedError

    def get_service_request(self, ref):
        raise NotImplementedError

    def update_service_request_status(self, ref, status):
        raise NotImplementedError

    def service_requests_for_phone(self, phone):
        raise NotImplementedError

    def all_service_requests(self):
        raise NotImplementedError

    def add_review(self, data):
        raise NotImplementedError

    def reviews_for(self, provider_id):
        raise NotImplementedError

    # ---- misc
    def create_sos(self, data):
        raise NotImplementedError

    def log_sms(self, to, message, status, direction="out"):
        raise NotImplementedError

    def recent_sms(self, limit=20):
        raise NotImplementedError

    def sos_requests(self):
        raise NotImplementedError

    def get_pref(self, phone):
        raise NotImplementedError

    def set_pref(self, phone, lang):
        raise NotImplementedError

    def new_ref(self):
        """4-digit refs for stays."""
        for _ in range(50):
            ref = str(random.randint(1000, 9999))
            if not self.get_booking(ref):
                return ref
        return str(random.randint(100000, 999999))

    def new_service_ref(self):
        """5-digit refs for guide/transport requests (never collide with stays)."""
        for _ in range(50):
            ref = str(random.randint(10000, 99999))
            if not self.get_service_request(ref):
                return ref
        return str(random.randint(1000000, 9999999))


def provider_covers(p, destination_slug):
    return destination_slug is None or not p.get("destinations") or destination_slug in p["destinations"]


def _with_phone(acc):
    acc = dict(acc)
    acc.setdefault("provider_phone", config.demo_provider_phone() if acc.get("bookable") else "")
    if not acc.get("provider_phone") and acc.get("bookable"):
        acc["provider_phone"] = config.demo_provider_phone()
    return acc


class MemoryRepo(BaseRepo):
    """In-memory store seeded from engine/data/seed_data.py."""

    def __init__(self):
        self._lock = threading.Lock()
        self._destinations = copy.deepcopy(seed_data.DESTINATIONS)
        for d in self._destinations:
            d.setdefault("is_demo", False)
        self._accommodations = [_with_phone(a) for a in copy.deepcopy(seed_data.ACCOMMODATIONS)]
        self._providers = []
        for p in copy.deepcopy(seed_data.PROVIDERS):
            if p.get("bookable") and not p.get("phone"):
                p["phone"] = config.demo_provider_phone()
            p.setdefault("phone", "")
            self._providers.append(p)
        self._service_requests = {}
        self._reviews = []
        self._alerts = copy.deepcopy(seed_data.ALERTS)
        self._bookings = {}
        self._sos = []
        self.sms_log = []
        self._prefs = {}

    def destinations(self):
        return self._destinations

    def accommodations(self):
        return self._accommodations

    def providers(self, kind=None, destination_slug=None):
        return [p for p in self._providers if kind in (None, p["kind"]) and provider_covers(p, destination_slug)]

    def create_service_request(self, data):
        with self._lock:
            r = dict(data)
            r.setdefault("ref", self.new_service_ref())
            r.setdefault("status", "pending")
            r["created_at"] = now_iso()
            self._service_requests[r["ref"]] = r
            return dict(r)

    def get_service_request(self, ref):
        r = self._service_requests.get(str(ref))
        return dict(r) if r else None

    def update_service_request_status(self, ref, status):
        with self._lock:
            r = self._service_requests.get(str(ref))
            if not r:
                return None
            r["status"] = status
            return dict(r)

    def service_requests_for_phone(self, phone):
        from .util import same_phone
        return sorted((dict(r) for r in self._service_requests.values() if same_phone(r["traveler_phone"], phone)),
                      key=lambda r: r["created_at"], reverse=True)

    def all_service_requests(self):
        return [dict(r) for r in self._service_requests.values()]

    def add_review(self, data):
        rec = dict(data, created_at=now_iso())
        self._reviews.append(rec)
        return rec

    def reviews_for(self, provider_id):
        return [dict(r) for r in self._reviews if str(r["provider_id"]) == str(provider_id)]

    def alerts(self, destination_slug=None):
        return [a for a in self._alerts if a.get("destination") in (None, destination_slug)]

    def create_booking(self, data):
        with self._lock:
            b = dict(data)
            b.setdefault("ref", self.new_ref())
            b.setdefault("status", "pending")
            b["created_at"] = now_iso()
            self._bookings[b["ref"]] = b
            return dict(b)

    def get_booking(self, ref):
        b = self._bookings.get(str(ref))
        return dict(b) if b else None

    def update_booking_status(self, ref, status):
        with self._lock:
            b = self._bookings.get(str(ref))
            if not b:
                return None
            b["status"] = status
            return dict(b)

    def bookings_for_phone(self, phone):
        from .util import same_phone
        return sorted((dict(b) for b in self._bookings.values() if same_phone(b["traveler_phone"], phone)),
                      key=lambda b: b["created_at"], reverse=True)

    def active_bookings_for(self, accommodation_id):
        return [dict(b) for b in self._bookings.values()
                if str(b["accommodation_id"]) == str(accommodation_id) and b["status"] in ("pending", "confirmed")]

    def all_bookings(self):
        return [dict(b) for b in self._bookings.values()]

    def create_sos(self, data):
        rec = dict(data, created_at=now_iso(), status="open")
        self._sos.append(rec)
        return rec

    def sos_requests(self):
        return list(self._sos)

    def log_sms(self, to, message, status, direction="out"):
        rec = {"to": to, "message": message, "status": status, "direction": direction,
               "at": now_iso()}
        self.sms_log.append(rec)
        return rec

    def recent_sms(self, limit=20):
        return list(reversed(self.sms_log[-limit:]))

    def get_pref(self, phone):
        from .util import normalize_phone
        return self._prefs.get(normalize_phone(phone))

    def set_pref(self, phone, lang):
        from .util import normalize_phone
        self._prefs[normalize_phone(phone)] = lang


def parse_date(value):
    """Accept YYYY-MM-DD or DDMM (USSD). Returns a date or None."""
    if isinstance(value, date):
        return value
    value = (value or "").strip()
    try:
        if len(value) == 10 and value[4] == "-":
            return datetime.strptime(value, "%Y-%m-%d").date()
        if len(value) == 4 and value.isdigit():
            today = date.today()
            d = date(today.year, int(value[2:]), int(value[:2]))
            if d < today:
                d = date(today.year + 1, d.month, d.day)
            return d
    except ValueError:
        return None
    return None


def overlaps(start_a, nights_a, start_b, nights_b):
    end_a = start_a + timedelta(days=max(1, nights_a))
    end_b = start_b + timedelta(days=max(1, nights_b))
    return start_a < end_b and start_b < end_a
