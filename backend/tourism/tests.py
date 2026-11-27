"""Django integration tests:  python manage.py test tourism"""
import json
import os
from datetime import date, timedelta

os.environ["SYNC_SMS"] = "1"
os.environ.pop("AT_API_KEY", None)
os.environ.pop("LLM_API_KEY", None)
os.environ.pop("SUNBIRD_TOKEN", None)

from django.core.management import call_command  # noqa: E402
from django.test import TestCase, override_settings  # noqa: E402

from engine import sms_inbound  # noqa: E402

from .models import Booking, SmsLog  # noqa: E402
from .repo import REPO  # noqa: E402


@override_settings(ALLOWED_HOSTS=["testserver"])
class EchoTrailDjangoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo")

    def test_search_api(self):
        r = self.client.get("/api/search", {"q": "ostriches", "lang": "en"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["results"][0]["slug"], "kidepo-valley-np")

    def test_frontend_served(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)

    def test_ussd_booking_and_sms_confirm(self):
        ddmm = (date.today() + timedelta(days=9)).strftime("%d%m")
        r = self.client.post("/at/ussd", {"sessionId": "t", "phoneNumber": "+256772000001",
                                          "text": f"1*1*1*1*1*{ddmm}*2*1", "serviceCode": "*384#"})
        self.assertEqual(r.status_code, 200)
        body = r.content.decode()
        self.assertTrue(body.startswith("END"), body)
        b = Booking.objects.get()
        sms_inbound.handle(REPO, b.provider_phone, f"YES {b.ref}")
        b.refresh_from_db()
        self.assertEqual(b.status, "confirmed")
        self.assertTrue(SmsLog.objects.filter(message__contains="CONFIRMED").exists())

    def test_web_booking(self):
        r = self.client.post("/api/bookings", data=json.dumps({
            "accommodation_id": 101, "phone": "0772000009", "name": "Amina",
            "check_in": (date.today() + timedelta(days=7)).isoformat(), "nights": 2, "guests": 2}),
            content_type="application/json")
        self.assertEqual(r.status_code, 201, r.content)

    def test_transport_request_and_review(self):
        from datetime import date as _d
        r = self.client.post("/api/services/request", data=json.dumps({
            "provider_id": 201, "phone": "0772000010", "name": "Kato",
            "date": (_d.today() + timedelta(days=3)).isoformat(), "pickup": "Entebbe airport"}),
            content_type="application/json")
        self.assertEqual(r.status_code, 201, r.content)
        ref = r.json()["ref"]
        from .models import ServiceRequest
        req = ServiceRequest.objects.get(ref=ref)
        sms_inbound.handle(REPO, req.provider_phone, f"YES {ref}")
        r = self.client.post("/api/reviews", data=json.dumps({"ref": ref, "phone": "0772000010", "rating": 5}),
                             content_type="application/json")
        self.assertEqual(r.status_code, 201, r.content)
        d = self.client.get("/api/destinations/kidepo-valley-np").json()
        pearl = next(p for p in d["transport"] if p["id"] == 201)
        self.assertEqual(pearl["rating_count"], 1)

    def test_admin_requires_login(self):
        self.assertEqual(self.client.get("/dashboard/").status_code, 302)
