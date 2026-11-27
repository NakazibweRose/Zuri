"""Load the Uganda demo data:  python manage.py seed_demo [--reset]"""
from django.core.management.base import BaseCommand
from django.core.management.color import no_style
from django.db import connection, transaction

from engine import config
from engine.data import seed_data
from tourism.models import Accommodation, Booking, Destination, Guide, SafetyAlert


class Command(BaseCommand):
    help = "Load (or refresh) the Echo Trail Uganda demo data."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete existing catalogue and bookings first.")

    @transaction.atomic
    def handle(self, *args, **opts):
        if opts["reset"]:
            Booking.objects.all().delete()
            Accommodation.objects.all().delete()
            Guide.objects.all().delete()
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

        for g in seed_data.GUIDES:
            Guide.objects.update_or_create(id=g["id"], defaults={
                "destination": dests.get(g["destination"]), "name": g["name"], "languages": g["languages"],
                "price_per_day_ugx": g.get("price_per_day_ugx"), "phone": phone, "is_demo": True})

        for al in seed_data.ALERTS:
            SafetyAlert.objects.update_or_create(id=al["id"], defaults={
                "destination": dests.get(al["destination"]) if al.get("destination") else None,
                "level": al["level"], "title": al["title"], "message": al["message"], "source": al["source"],
                "verified": al["verified"], "is_demo": al["is_demo"]})

        # We inserted explicit ids: move PostgreSQL sequences past them.
        sql = connection.ops.sequence_reset_sql(no_style(), [Accommodation, Guide, SafetyAlert])
        if sql:
            with connection.cursor() as cur:
                for stmt in sql:
                    cur.execute(stmt)

        self.stdout.write(self.style.SUCCESS(
            f"Seeded {len(seed_data.DESTINATIONS)} destinations, {len(seed_data.ACCOMMODATIONS)} stays, "
            f"{len(seed_data.GUIDES)} guides. Demo provider phone: {phone}"))
