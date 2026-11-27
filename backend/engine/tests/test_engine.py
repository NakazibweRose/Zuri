"""Engine tests — run from backend/:  python -m unittest discover -s engine/tests -v

No network, no Django, no API keys needed (LLM/Sunbird/AT are disabled).
"""
import json
import os
import unittest
from datetime import date, timedelta

for var in ("LLM_PROVIDER", "LLM_API_KEY", "SUNBIRD_TOKEN", "AT_API_KEY", "PUBLIC_BASE_URL", "ADMIN_TOKEN"):
    os.environ.pop(var, None)
os.environ["DEMO_PROVIDER_PHONE"] = "+256700111222"

from engine import api, bookings, i18n, lexicon, planner, qa, recommender, services, sms_inbound, translate, ussd, voice  # noqa: E402
from engine.repo import MemoryRepo, parse_date  # noqa: E402

TRAVELLER = "+256772000001"
PROVIDER = "+256700111222"


def future_ddmm(days=10):
    d = date.today() + timedelta(days=days)
    return d.strftime("%d%m"), d


class SearchTests(unittest.TestCase):
    def setUp(self):
        self.repo = MemoryRepo()

    def names(self, q, lang="en"):
        return [r["slug"] for r in recommender.search(self.repo, q, lang)["results"]]

    def test_ostriches_english(self):
        res = recommender.search(self.repo, "Where can I see ostriches and stay overnight?")
        self.assertEqual(res["results"][0]["slug"], "kidepo-valley-np")
        self.assertTrue(res["wants_accommodation"])
        self.assertTrue(any(s["bookable"] for s in res["results"][0]["stays"]))

    def test_multilingual_keywords(self):
        self.assertIn("bwindi-np", self.names("Wo kann ich Gorillas sehen?", "de"))
        self.assertIn("sipi-falls", self.names("我想看瀑布", "zh"))
        self.assertIn("murchison-falls-np", self.names("nataka kuona tembo", "sw"))
        self.assertIn("ziwa-rhino-sanctuary", self.names("enkula", "lg"))

    def test_hand_translated_summary(self):
        res = recommender.search(self.repo, "mbuni", "sw")
        self.assertIn("mbuni", res["results"][0]["summary"])
        self.assertFalse(res["results"][0]["machine_translated"])

    def test_no_false_positive_from_english_see(self):
        res = recommender.search(self.repo, "I want to see ostriches")
        self.assertNotIn("lake", res["tags"])

    def test_fallback_when_nothing_matches(self):
        res = recommender.search(self.repo, "qwerty")
        self.assertTrue(res["fallback"])
        self.assertTrue(res["results"])

    def test_family_budget_near_kampala(self):
        top = self.names("cheap day trip with kids near kampala")[:3]
        self.assertNotIn("bwindi-np", top)


class QATests(unittest.TestCase):
    def setUp(self):
        self.repo = MemoryRepo()

    def test_children_bwindi_mentions_age(self):
        res = qa.answer(self.repo, "bwindi-np", "Is this place suitable for children?")
        self.assertIn("15", res["answer"])

    def test_safety_never_claims_safe_and_lists_numbers(self):
        res = qa.answer(self.repo, "kidepo-valley-np", "Is it safe to visit alone?")
        self.assertIn("999", res["answer"])
        self.assertNotIn("is safe", res["answer"].lower())
        self.assertTrue(any(s["kind"] == "safety" for s in res["sections"]))

    def test_accommodation_within_km(self):
        res = qa.answer(self.repo, "sipi-falls", "Is there accommodation within 5 km?")
        self.assertIn("stay", res["intents"])
        self.assertIn("Sipi", res["answer"])

    def test_money(self):
        res = qa.answer(self.repo, "kidepo-valley-np", "How much money should I carry?")
        self.assertIn("UGX", res["answer"])
        self.assertIn("indicative", res["answer"].lower())


class BookingTests(unittest.TestCase):
    def setUp(self):
        self.repo = MemoryRepo()

    def test_full_cycle_and_double_booking(self):
        d = (date.today() + timedelta(days=5)).isoformat()
        acc = self.repo.accommodation(109)  # 2 rooms
        b1 = bookings.create(self.repo, accommodation_id=109, traveler_phone="0772000001", check_in=d)
        bookings.create(self.repo, accommodation_id=109, traveler_phone="0772000002", check_in=d)
        with self.assertRaises(bookings.BookingError) as cm:
            bookings.create(self.repo, accommodation_id=109, traveler_phone="0772000003", check_in=d)
        self.assertEqual(cm.exception.code, "fully_booked")
        self.assertEqual(acc["rooms"], 2)
        # traveller + provider SMS logged
        self.assertTrue(any("Reply YES" in m["message"] for m in self.repo.sms_log))
        # a stranger cannot confirm
        with self.assertRaises(bookings.BookingError):
            bookings.respond(self.repo, ref=b1["ref"], from_phone="+256799999999", accept=True)
        confirmed = bookings.respond(self.repo, ref=b1["ref"], from_phone=PROVIDER, accept=True)
        self.assertEqual(confirmed["status"], "confirmed")
        self.assertTrue(any("CONFIRMED" in m["message"] for m in self.repo.sms_log))

    def test_real_lodges_not_bookable(self):
        with self.assertRaises(bookings.BookingError) as cm:
            bookings.create(self.repo, accommodation_id=1, traveler_phone=TRAVELLER,
                            check_in=(date.today() + timedelta(days=3)).isoformat())
        self.assertEqual(cm.exception.code, "not_bookable")

    def test_past_date_rejected(self):
        with self.assertRaises(bookings.BookingError):
            bookings.create(self.repo, accommodation_id=101, traveler_phone=TRAVELLER,
                            check_in=(date.today() - timedelta(days=1)).isoformat())


class UssdTests(unittest.TestCase):
    def setUp(self):
        self.repo = MemoryRepo()

    def u(self, text):
        return ussd.handle(self.repo, "s1", TRAVELLER, text)

    def test_menus(self):
        self.assertTrue(self.u("").startswith("CON Welcome"))
        self.assertIn("Wildlife", self.u("1"))
        self.assertIn("Kidepo", self.u("1*1"))
        for text in ("", "1", "1*1", "1*1*1", "1*1*1*1"):
            self.assertLessEqual(len(self.u(text)), 184, text)

    def test_back_navigation(self):
        self.assertEqual(self.u("1*1*0"), self.u("1"))
        self.assertEqual(self.u("1*1*00"), self.u(""))

    def test_book_via_ussd_then_provider_confirms_by_sms(self):
        ddmm, d = future_ddmm()
        stays_screen = self.u("1*1*1*1")
        self.assertIn("1.", stays_screen)
        self.assertIn("Check-in", self.u("1*1*1*1*1"))
        self.assertIn("Invalid date", self.u("1*1*1*1*1*99"))
        self.assertIn("guests", self.u(f"1*1*1*1*1*{ddmm}"))
        self.assertIn("Confirm", self.u(f"1*1*1*1*1*{ddmm}*2"))
        done = self.u(f"1*1*1*1*1*{ddmm}*2*1")
        self.assertTrue(done.startswith("END"), done)
        ref = done.split("#")[1].split()[0]
        b = self.repo.get_booking(ref)
        self.assertEqual(b["status"], "pending")
        self.assertEqual(b["check_in"], d.isoformat())
        out = sms_inbound.handle(self.repo, PROVIDER, f"YES {ref}", send=False)
        self.assertEqual(out["action"], "booking_response")
        self.assertEqual(self.repo.get_booking(ref)["status"], "confirmed")
        self.assertIn(ref, self.u("2"))

    def test_language_switch(self):
        self.assertTrue(self.u("4*3").startswith("END"))
        self.assertIn("Tukwaniriza", self.u(""))
        self.assertIn("Zuula", self.u(""))

    def test_emergency(self):
        res = self.u("3*1")
        self.assertIn("999", res)
        self.assertEqual(len(self.repo.sos_requests()), 1)


class SmsTests(unittest.TestCase):
    def setUp(self):
        self.repo = MemoryRepo()

    def test_suggestions(self):
        out = sms_inbound.handle(self.repo, TRAVELLER, "ostriches", send=False)
        self.assertEqual(out["action"], "suggestions")
        self.assertIn("Kidepo", out["reply"])
        self.assertLessEqual(len(out["reply"]), 459)

    def test_swahili_detected(self):
        out = sms_inbound.handle(self.repo, TRAVELLER, "nataka kuona tembo", send=False)
        self.assertEqual(out["lang"], "sw")
        self.assertIn("inapendekeza", out["reply"])

    def test_help(self):
        out = sms_inbound.handle(self.repo, TRAVELLER, "HELP", send=False)
        self.assertEqual(out["action"], "emergency")
        self.assertIn("112", out["reply"])

    def test_unknown_ref(self):
        out = sms_inbound.handle(self.repo, PROVIDER, "YES 0000", send=False)
        self.assertIn("not found", out["reply"])


class VoiceTests(unittest.TestCase):
    def setUp(self):
        self.repo = MemoryRepo()
        self.session = "v-" + self._testMethodName

    def call(self, **kw):
        params = {"sessionId": self.session, "callerNumber": TRAVELLER, "isActive": "1"}
        params.update(kw)
        return voice.handle(self.repo, params)

    def test_flow(self):
        first = self.call()
        self.assertIn("<GetDigits", first)
        self.assertIn("press 1", first.lower())
        menu = self.call(dtmfDigits="2")  # Kiswahili
        self.assertIn("Bonyeza", menu)
        res = self.call(dtmfDigits="1")  # wildlife
        self.assertIn("<Say>", res)
        self.assertTrue(res.startswith("<?xml"))

    def test_record_branch(self):
        self.call()
        self.call(dtmfDigits="1")
        rec = self.call(dtmfDigits="9")
        self.assertIn("<Record", rec)

    def test_luganda_without_tts_falls_back_to_english(self):
        self.call()
        menu = self.call(dtmfDigits="3")
        self.assertIn("Press 1", menu)


class PlannerTests(unittest.TestCase):
    def test_plan(self):
        p = planner.plan(MemoryRepo(), days=5, interests="wildlife and culture", budget_ugx=1500000)
        self.assertEqual(len(p["itinerary"]), 5)
        self.assertTrue(p["estimated_total_ugx"] > 0)
        self.assertTrue(p["notes"])


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.repo = MemoryRepo()

    def call(self, method, path, query=None, body=None, raw=None):
        b = raw if raw is not None else (json.dumps(body).encode() if body is not None else b"")
        status, ctype, text = api.handle(self.repo, method, path, query or {}, b, "application/json")
        return status, (json.loads(text) if "json" in ctype else text)

    def test_endpoints(self):
        s, cfg = self.call("GET", "/api/config")
        self.assertEqual(s, 200)
        self.assertEqual(len(cfg["languages"]), 6)
        s, d = self.call("GET", "/api/destinations/kidepo-valley-np", {"lang": "de"})
        self.assertEqual(s, 200)
        self.assertIn("Strauß", d["summary"])
        self.assertFalse(any("provider_phone" in st for st in d["stays"]))
        s, ans = self.call("POST", "/api/destinations/bwindi-np/ask", body={"question": "what should I pack?"})
        self.assertEqual(s, 200)
        s, bk = self.call("POST", "/api/bookings", body={
            "accommodation_id": 101, "phone": "0772000009", "name": "Amina",
            "check_in": (date.today() + timedelta(days=7)).isoformat(), "nights": 2, "guests": 2})
        self.assertEqual(s, 201, bk)
        s, st = self.call("GET", "/api/bookings/status", {"refs": bk["ref"], "phone": "+256772000009"})
        self.assertEqual(st["bookings"][0]["status"], "pending")
        s, st = self.call("GET", "/api/bookings/status", {"refs": bk["ref"], "phone": "+256700000999"})
        self.assertEqual(st["bookings"], [])
        s, _ = self.call("POST", "/api/plan", body={"days": 3, "interests": "birds"})
        self.assertEqual(s, 200)
        s, i = self.call("GET", "/api/i18n/lg")
        self.assertIn("search.button", i["strings"])
        s, _ = self.call("GET", "/api/nope")
        self.assertEqual(s, 404)

    def test_ussd_endpoint_form(self):
        s, text = self.call("POST", "/at/ussd", raw=b"sessionId=x&phoneNumber=%2B256772000001&text=&serviceCode=*384%23")
        self.assertTrue(text.startswith("CON"))

    def test_stats(self):
        s, st = self.call("GET", "/api/stats")
        self.assertEqual(s, 200)
        self.assertIn("community_earnings_ugx", st)


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.repo = MemoryRepo()
        self.day = (date.today() + timedelta(days=4)).isoformat()

    def test_every_destination_has_a_guide_and_transport_or_route(self):
        for d in self.repo.destinations():
            kinds = {p["kind"] for p in services.list_for(self.repo, d["slug"])}
            self.assertIn("guide", kinds, d["slug"])
            self.assertIn("transport", kinds, d["slug"])
            self.assertIn("security", kinds, d["slug"])

    def test_trust_view_hides_private_phone_but_shows_official(self):
        items = services.list_for(self.repo, "queen-elizabeth-np")
        police = next(p for p in items if p["id"] == 1)
        self.assertEqual(police["public_phone"], "999")
        guide = next(p for p in items if p["kind"] == "guide")
        self.assertIsNone(guide["public_phone"])
        self.assertNotIn("phone", guide)
        self.assertTrue(items[0]["verified"])  # verified first

    def test_request_confirm_review_flow(self):
        r = services.request(self.repo, provider_id=201, traveler_phone="0772000020", date_str=self.day,
                             pickup="Entebbe airport")
        self.assertEqual(len(r["ref"]), 5)
        with self.assertRaises(services.ServiceError) as cm:  # can't review before confirmation
            services.review(self.repo, ref=r["ref"], phone="0772000020", rating=5)
        self.assertEqual(cm.exception.code, "not_confirmed")
        out = sms_inbound.handle(self.repo, PROVIDER, f"YES {r['ref']}", send=False)
        self.assertIn("CONFIRMED", out["reply"])
        with self.assertRaises(services.ServiceError):  # a stranger can't review
            services.review(self.repo, ref=r["ref"], phone="0772999999", rating=1)
        services.review(self.repo, ref=r["ref"], phone="0772000020", rating=4, comment="On time")
        with self.assertRaises(services.ServiceError):  # only once
            services.review(self.repo, ref=r["ref"], phone="0772000020", rating=5)
        pearl = next(p for p in services.list_for(self.repo, kind="transport") if p["id"] == 201)
        self.assertEqual((pearl["rating_avg"], pearl["rating_count"]), (4.0, 1))

    def test_official_contacts_not_bookable(self):
        with self.assertRaises(services.ServiceError):
            services.request(self.repo, provider_id=1, traveler_phone=TRAVELLER, date_str=self.day)

    def test_booking_with_transport_via_api(self):
        body = json.dumps({"accommodation_id": 104, "phone": "0772000030", "name": "Ana", "check_in": self.day,
                           "transport": {"provider_id": 204, "pickup": "Kasese town"}}).encode()
        status, _, text = api.handle(self.repo, "POST", "/api/bookings", {}, body, "application/json")
        data = json.loads(text)
        self.assertEqual(status, 201, data)
        self.assertEqual(data["transport"]["related_booking"], data["ref"])


class QAHonestyTests(unittest.TestCase):
    def setUp(self):
        self.repo = MemoryRepo()

    def test_known_for(self):
        res = qa.answer(self.repo, "queen-elizabeth-np", "what is queen elizabeth known for")
        self.assertEqual(res["intents"][0], "overview")
        self.assertIn("Kazinga", res["answer"])

    def test_specific_question_not_hijacked_by_what_is(self):
        self.assertEqual(qa.answer(self.repo, "sipi-falls", "what is the best time to visit")["intents"], ["best_time"])

    def test_unknown_question_is_honest(self):
        res = qa.answer(self.repo, "sipi-falls", "who won the football yesterday")
        self.assertIn("couldn't find a specific answer", res["answer"])

    def test_no_live_weather_claims(self):
        self.assertIn("don't have live weather", qa.answer(self.repo, "sipi-falls", "weather tomorrow?")["answer"])

    def test_transport_and_guides_show_trust(self):
        ans = qa.answer(self.repo, "queen-elizabeth-np", "can I get a driver and a guide?")["answer"]
        self.assertIn("Rwenzori Special Hire", ans)
        self.assertIn("verified", ans)


class SavedTranslationTests(unittest.TestCase):
    def setUp(self):
        translate._load()
        self.snapshot = dict(translate._cache)

    def tearDown(self):
        translate._cache.clear()
        translate._cache.update(self.snapshot)

    def test_saved_translations_used_everywhere_without_any_api(self):
        translate._cache[(i18n.STRINGS["en"]["plan.title"], "ach", "en")] = ("Yub wot", "saved")
        translate._cache[("Waterfalls", "ach", "en")] = ("Pii ma lwer", "saved")
        kidepo = MemoryRepo().destination("kidepo-valley-np")
        translate._cache[(kidepo["summary"], "ach", "en")] = ("Kidepo (ach)", "saved")
        self.assertEqual(i18n.t("ach", "plan.title"), "Yub wot")
        b = i18n.bundle("ach")
        self.assertIn("plan.title", b["machine_keys"])
        self.assertEqual(lexicon.label("waterfall", "ach"), "Pii ma lwer")
        self.assertEqual(recommender.localized_summary(kidepo, "ach"), ("Kidepo (ach)", True))

    def test_placeholder_guard(self):
        self.assertTrue(translate.placeholders_ok("Hi {app} #{ref}", "Wajoli {app} #{ref}"))
        self.assertFalse(translate.placeholders_ok("Hi {app}", "Wajoli app"))


class MiscTests(unittest.TestCase):
    def test_parse_date(self):
        self.assertIsNone(parse_date("3113"))
        self.assertIsNotNone(parse_date("0101"))

    def test_i18n_fallback(self):
        self.assertEqual(i18n.t("ach", "plan.title"), "Plan a trip")
        self.assertEqual(i18n.lang_or_default("Luganda"), "lg")


if __name__ == "__main__":
    unittest.main()
