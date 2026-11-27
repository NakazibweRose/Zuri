"""Load the Uganda demo data:  python manage.py seed_demo [--reset]"""
from django.core.management.base import BaseCommand
from django.core.management.color import no_style
from django.db import connection, transaction

from engine import config
from engine.data import seed_data
from tourism.models import Accommodation, Booking, Destination, SafetyAlert, ServiceProvider, ServiceRequest


class Command(BaseCommand):
    help = "Load (or refresh) the Echo Trail Uganda demo data."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete existing catalogue and bookings first.")

    @transaction.atomic
    def handle(self, *args, **opts):
        if opts["reset"]:
            Booking.objects.all().delete()
            ServiceRequest.objects.all().delete()
            Accommodation.objects.all().delete()
            ServiceProvider.objects.all().delete()
            SafetyAlert.objects.all().delete()
            Destination.objects.all().delete()

        dests = {}
        for d in seed_data.DESTINATIONS:
            fields = {k: v for k, v in d.items() if k in Destination.FIELDS and k != "slug"}
            obj, _ = Destination.objects.update_or_create(slug=d["slug"], defaults=fields)
            dests[d["slug"]] = obj

        phone = config.demo_provider_phone()
        for a in seed_data.ACCOMMODATIONS:
            Accommodation.objects.update_or_create(id=a["id"], defaults={
                "destination": dests.get(a["destination"]), "name": a["name"], "kind": a["kind"],
                "lat": a["lat"], "lng": a["lng"], "price_from_ugx": a.get("price_from_ugx"),
                "rooms": a.get("rooms", 0), "bookable": a.get("bookable", False),
                "amenities": a.get("amenities", []), "description": a.get("description", ""),
                "provider_phone": phone if a.get("bookable") else "", "is_demo": a.get("is_demo", False)})

        for p in seed_data.PROVIDERS:
            obj, _ = ServiceProvider.objects.update_or_create(id=p["id"], defaults={
                "kind": p["kind"], "name": p["name"], "languages": p.get("languages", []),
                "description": p.get("description", ""), "vehicle": p.get("vehicle", ""), "capacity": p.get("capacity"),
                "price_from_ugx": p.get("price_from_ugx"), "price_unit": p.get("price_unit", ""),
                "phone": p.get("phone") or (phone if p.get("bookable") else ""), "bookable": p.get("bookable", False),
                "verified": p.get("verified", False), "verified_by": p.get("verified_by", ""),
                "licence_no": p.get("licence_no", ""), "verified_on": p.get("verified_on"),
                "is_demo": p.get("is_demo", False)})
            obj.destinations.set([dests[s] for s in p.get("destinations", []) if s in dests])

        for al in seed_data.ALERTS:
            SafetyAlert.objects.update_or_create(id=al["id"], defaults={
                "destination": dests.get(al["destination"]) if al.get("destination") else None,
                "level": al["level"], "title": al["title"], "message": al["message"], "source": al["source"],
                "verified": al["verified"], "is_demo": al["is_demo"]})

        # We inserted explicit ids: move PostgreSQL sequences past them.
        sql = connection.ops.sequence_reset_sql(no_style(), [Accommodation, ServiceProvider, SafetyAlert])
        if sql:
            with connection.cursor() as cur:
                for stmt in sql:
                    cur.execute(stmt)

        self.stdout.write(self.style.SUCCESS(
            f"Seeded {len(seed_data.DESTINATIONS)} destinations, {len(seed_data.ACCOMMODATIONS)} stays, "
            f"{len(seed_data.PROVIDERS)} guides/transport/security providers. Demo provider phone: {phone}"))
