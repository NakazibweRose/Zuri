"""Database models. `to_dict()` converts each row into the plain dict the engine expects."""
from django.conf import settings
from django.db import models


def _iso(value):
    if not value:
        return None
    return value.isoformat() if hasattr(value, "isoformat") else str(value)


class Destination(models.Model):
    BUDGET = [(1, "Budget"), (2, "Mid-range"), (3, "Premium")]

    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=200)
    icon = models.CharField(max_length=8, blank=True, default="📍")
    region = models.CharField(max_length=200, blank=True)
    district = models.CharField(max_length=200, blank=True)
    nearest_town = models.CharField(max_length=200, blank=True)
    lat = models.FloatField()
    lng = models.FloatField()
    tags = models.JSONField(default=list, blank=True, help_text='Experience tags, e.g. ["ostrich", "wildlife"]. See engine/lexicon.py.')
    summary = models.TextField(help_text="One or two sentences in English.")
    summary_i18n = models.JSONField(default=dict, blank=True, help_text='Reviewed translations, e.g. {"sw": "...", "lg": "..."}')
    description = models.TextField(blank=True)
    activities = models.JSONField(default=list, blank=True)
    wildlife = models.JSONField(default=list, blank=True)
    best_time = models.TextField(blank=True)
    hours = models.TextField(blank=True)
    fees = models.TextField(blank=True, help_text="Indicative only — cite the source.")
    how_to_get_there = models.TextField(blank=True)
    accessibility = models.TextField(blank=True)
    protocols = models.JSONField(default=list, blank=True)
    budget_level = models.PositiveSmallIntegerField(default=2, choices=BUDGET)
    family_friendly = models.BooleanField(default=True)
    min_days = models.PositiveSmallIntegerField(default=1)
    est_daily_cost_ugx = models.PositiveIntegerField(null=True, blank=True)
    sources = models.JSONField(default=list, blank=True)
    image_url = models.URLField(blank=True)
    site_contact_name = models.CharField(max_length=120, blank=True,
                                         help_text="Site manager / visitor centre for enquiries the assistant can't answer.")
    site_contact_phone = models.CharField(max_length=20, blank=True, help_text="Only a number confirmed by the site.")
    is_demo = models.BooleanField(default=False)
    is_published = models.BooleanField(default=True)

    FIELDS = ["slug", "name", "icon", "region", "district", "nearest_town", "lat", "lng", "tags", "summary",
              "summary_i18n", "description", "activities", "wildlife", "best_time", "hours", "fees",
              "how_to_get_there", "accessibility", "protocols", "budget_level", "family_friendly", "min_days",
              "est_daily_cost_ugx", "sources", "image_url", "site_contact_name", "site_contact_phone", "is_demo",
              "is_published"]

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def to_dict(self):
        return {f: getattr(self, f) for f in self.FIELDS}


class Accommodation(models.Model):
    KINDS = [("hotel", "Hotel"), ("lodge", "Lodge"), ("guesthouse", "Guesthouse"), ("homestay", "Homestay"),
             ("resort", "Resort"), ("apartment", "Airbnb-style")]

    destination = models.ForeignKey(Destination, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="accommodations")
    name = models.CharField(max_length=200)
    kind = models.CharField(max_length=20, choices=KINDS, default="homestay")
    lat = models.FloatField()
    lng = models.FloatField()
    price_from_ugx = models.PositiveIntegerField(null=True, blank=True, help_text="Leave empty if not confirmed.")
    rooms = models.PositiveSmallIntegerField(default=0, help_text="Rooms bookable through Echo Trail.")
    bookable = models.BooleanField(default=False, help_text="Only providers who confirm by SMS should be bookable.")
    amenities = models.JSONField(default=list, blank=True)
    description = models.TextField(blank=True)
    contact_phone = models.CharField(max_length=20, blank=True)
    provider_phone = models.CharField(max_length=20, blank=True, help_text="Receives booking SMS and replies YES/NO.")
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                              related_name="accommodations")
    is_demo = models.BooleanField(default=False)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def to_dict(self):
        return {"id": self.id, "destination": self.destination.slug if self.destination_id else None,
                "name": self.name, "kind": self.kind, "lat": self.lat, "lng": self.lng,
                "price_from_ugx": self.price_from_ugx, "rooms": self.rooms, "bookable": self.bookable,
                "amenities": self.amenities, "description": self.description, "contact_phone": self.contact_phone,
                "provider_phone": self.provider_phone, "is_demo": self.is_demo}


class ServiceProvider(models.Model):
    """Local guides, transport and security/health contacts, with verification details."""
    KINDS = [("guide", "Local guide"), ("transport", "Transport"), ("security", "Security / escort"), ("health", "Health facility")]

    kind = models.CharField(max_length=12, choices=KINDS, default="guide")
    name = models.CharField(max_length=160)
    destinations = models.ManyToManyField(Destination, blank=True, related_name="providers",
                                          help_text="Leave empty for nationwide coverage.")
    languages = models.JSONField(default=list, blank=True)
    description = models.TextField(blank=True)
    vehicle = models.CharField(max_length=120, blank=True, help_text="Transport only")
    capacity = models.PositiveSmallIntegerField(null=True, blank=True)
    price_from_ugx = models.PositiveIntegerField(null=True, blank=True)
    price_unit = models.CharField(max_length=40, blank=True, help_text='e.g. "per day", "per trip"')
    phone = models.CharField(max_length=20, blank=True,
                             help_text="Receives request SMS (bookable) or is shown publicly (official numbers).")
    bookable = models.BooleanField(default=True, help_text="Travellers can request this provider by SMS.")
    verified = models.BooleanField(default=False)
    verified_by = models.CharField(max_length=200, blank=True, help_text="Body that issued/confirmed the licence, e.g. UWA, UTB, USAGA.")
    licence_no = models.CharField(max_length=80, blank=True)
    verified_on = models.DateField(null=True, blank=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="service_profiles")
    is_demo = models.BooleanField(default=False)

    class Meta:
        ordering = ["kind", "name"]

    def __str__(self):
        return f"{self.get_kind_display()}: {self.name}"

    def to_dict(self):
        return {"id": self.id, "kind": self.kind, "name": self.name,
                "destinations": [d.slug for d in self.destinations.all()], "languages": self.languages,
                "description": self.description, "vehicle": self.vehicle, "capacity": self.capacity,
                "price_from_ugx": self.price_from_ugx, "price_unit": self.price_unit, "phone": self.phone,
                "bookable": self.bookable, "verified": self.verified, "verified_by": self.verified_by,
                "licence_no": self.licence_no, "verified_on": _iso(self.verified_on), "is_demo": self.is_demo}


class ServiceRequest(models.Model):
    STATUS = [("pending", "Pending"), ("confirmed", "Confirmed"), ("rejected", "Rejected"), ("cancelled", "Cancelled")]

    ref = models.CharField(max_length=10, unique=True)
    provider = models.ForeignKey(ServiceProvider, on_delete=models.CASCADE, related_name="requests")
    provider_name = models.CharField(max_length=160)
    kind = models.CharField(max_length=12)
    provider_phone = models.CharField(max_length=20, blank=True)
    traveler_name = models.CharField(max_length=80, blank=True)
    traveler_phone = models.CharField(max_length=20)
    date = models.DateField()
    pickup = models.CharField(max_length=120, blank=True)
    notes = models.TextField(blank=True)
    people = models.PositiveSmallIntegerField(default=1)
    destination = models.CharField(max_length=80, blank=True)
    related_booking = models.CharField(max_length=10, blank=True)
    status = models.CharField(max_length=10, choices=STATUS, default="pending")
    channel = models.CharField(max_length=10, default="web")
    lang = models.CharField(max_length=5, default="en")
    price_from_ugx = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"#{self.ref} {self.provider_name}"

    def to_dict(self):
        return {"ref": self.ref, "provider_id": self.provider_id, "provider_name": self.provider_name, "kind": self.kind,
                "provider_phone": self.provider_phone, "traveler_name": self.traveler_name,
                "traveler_phone": self.traveler_phone, "date": _iso(self.date), "pickup": self.pickup,
                "notes": self.notes, "people": self.people, "destination": self.destination,
                "related_booking": self.related_booking, "status": self.status, "channel": self.channel,
                "lang": self.lang, "price_from_ugx": self.price_from_ugx, "created_at": _iso(self.created_at)}


class Review(models.Model):
    """Only travellers with a CONFIRMED request can leave one (enforced in engine/services.py)."""
    provider = models.ForeignKey(ServiceProvider, on_delete=models.CASCADE, related_name="reviews")
    request_ref = models.CharField(max_length=10, unique=True)
    rating = models.PositiveSmallIntegerField()
    comment = models.TextField(blank=True)
    traveler_phone = models.CharField(max_length=20)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def to_dict(self):
        return {"provider_id": self.provider_id, "request_ref": self.request_ref, "rating": self.rating,
                "comment": self.comment, "traveler_phone": self.traveler_phone, "created_at": _iso(self.created_at)}


class SafetyAlert(models.Model):
    LEVELS = [("info", "Info"), ("warning", "Warning"), ("critical", "Critical")]

    destination = models.ForeignKey(Destination, null=True, blank=True, on_delete=models.CASCADE,
                                    related_name="alerts", help_text="Empty = applies everywhere.")
    level = models.CharField(max_length=10, choices=LEVELS, default="info")
    title = models.CharField(max_length=200)
    message = models.TextField()
    source = models.CharField(max_length=200, blank=True, help_text="Who verified this? e.g. UWA, Uganda Police.")
    verified = models.BooleanField(default=False, help_text="Tick only when confirmed by an official source.")
    active = models.BooleanField(default=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    is_demo = models.BooleanField(default=False)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    def to_dict(self):
        return {"id": self.id, "destination": self.destination.slug if self.destination_id else None,
                "level": self.level, "title": self.title, "message": self.message, "source": self.source,
                "verified": self.verified, "is_demo": self.is_demo, "created_at": _iso(self.created_at)}


class Booking(models.Model):
    STATUS = [("pending", "Pending"), ("confirmed", "Confirmed"), ("rejected", "Rejected"), ("cancelled", "Cancelled")]

    ref = models.CharField(max_length=10, unique=True)
    accommodation = models.ForeignKey(Accommodation, on_delete=models.CASCADE, related_name="bookings")
    accommodation_name = models.CharField(max_length=200)
    traveler_name = models.CharField(max_length=80, blank=True)
    traveler_phone = models.CharField(max_length=20)
    provider_phone = models.CharField(max_length=20, blank=True)
    check_in = models.DateField()
    nights = models.PositiveSmallIntegerField(default=1)
    guests = models.PositiveSmallIntegerField(default=1)
    status = models.CharField(max_length=10, choices=STATUS, default="pending")
    channel = models.CharField(max_length=10, default="web")
    lang = models.CharField(max_length=5, default="en")
    price_per_night_ugx = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"#{self.ref} {self.accommodation_name}"

    def to_dict(self):
        return {"ref": self.ref, "accommodation_id": self.accommodation_id, "accommodation_name": self.accommodation_name,
                "traveler_name": self.traveler_name, "traveler_phone": self.traveler_phone,
                "provider_phone": self.provider_phone, "check_in": _iso(self.check_in), "nights": self.nights,
                "guests": self.guests, "status": self.status, "channel": self.channel, "lang": self.lang,
                "price_per_night_ugx": self.price_per_night_ugx, "created_at": _iso(self.created_at)}


class SosRequest(models.Model):
    phone = models.CharField(max_length=20, blank=True)
    channel = models.CharField(max_length=10, default="web")
    message = models.TextField(blank=True)
    lat = models.FloatField(null=True, blank=True)
    lng = models.FloatField(null=True, blank=True)
    status = models.CharField(max_length=10, default="open", choices=[("open", "Open"), ("handled", "Handled")])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "SOS request"

    def to_dict(self):
        return {"id": self.id, "phone": self.phone, "channel": self.channel, "message": self.message,
                "lat": self.lat, "lng": self.lng, "status": self.status, "created_at": _iso(self.created_at)}


class SmsLog(models.Model):
    to = models.CharField(max_length=20)
    message = models.TextField()
    status = models.CharField(max_length=200, blank=True)
    direction = models.CharField(max_length=3, default="out")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "SMS log"

    def to_dict(self):
        return {"to": self.to, "message": self.message, "status": self.status, "direction": self.direction,
                "at": _iso(self.created_at)}


class PhonePreference(models.Model):
    phone = models.CharField(max_length=20, unique=True)
    lang = models.CharField(max_length=5, default="en")

    def __str__(self):
        return f"{self.phone}: {self.lang}"
