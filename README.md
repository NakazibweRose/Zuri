# Echo Trail 🌍🎙️

**Discover More. Travel Freely. Experience Everything.**

Echo Trail is a multilingual, voice-first tourism discovery platform for Uganda. Travellers don't need to know a park's name: they say **what they want to experience** ("Where can I see ostriches and stay overnight?") in **English, Kiswahili, Luganda, Acholi, Chinese or German**, and Echo Trail recommends real destinations, nearby stays, local guides and verified safety information.

It works on **smartphones (installable, offline-capable web app)** and on **any phone through Africa's Talking USSD, SMS and Voice**, so rural guides and homestays can take bookings with a basic phone.

> Built for the Africa's Talking Hospitality & Tourism Hackathon. Problem areas covered: Community & Rural Tourism Enablement, Destination Discovery, Accessibility & Inclusive Travel, Booking & Reservations, Traveller Safety.

---

## The demo story (90 seconds)

1. A tourist asks in **Luganda/German/English**: *"Where can I see ostriches?"* (typed or spoken) → Echo Trail recommends **Kidepo Valley** and **Pian Upe**, explains *why*, and shows nearby stays.
2. They ask the destination assistant *"Is it safe to visit alone?"* → verified advisories + emergency numbers, **never** "it's completely safe".
3. They request a stay at a **community homestay**. The host's **basic phone** gets an SMS: `Reply YES 2219 to accept`.
4. The host replies **YES 2219** → the traveller receives a confirmation SMS → the **impact dashboard** shows UGX earned by the community, live.
5. A traveller with no internet dials the **USSD code**, or **calls the voice line** and speaks in Luganda → gets suggestions by SMS.

Full script: [`docs/demo-script.md`](docs/demo-script.md)

---

## Features

| Area | What works |
|---|---|
| AI discovery | Intent search in 6 languages (multilingual keyword engine works offline; optional LLM + Sunbird translation improve understanding). Explains *why* each place matches. |
| Destination pages | Overview, activities, wildlife, best time, hours, indicative fees, getting there, accessibility, protocols, sources, map, nearby stays (distance), guides, safety. |
| Ask about this destination | Grounded Q&A (children, money, stays within X km, safety, packing, guides, best time…). Answers only from our records; safety answers always attach verified info + 999/112. |
| Trip planner | Days + interests + budget → realistic day-by-day itinerary with indicative cost, protocols and emergency info. |
| Bookings | Web, USSD → pending → provider confirms by SMS (`YES/NO <ref>`) → traveller SMS. Server-side double-booking check. Never shown as confirmed until the host confirms. |
| USSD | Discover by category → destination → book a stay (date, guests) / SMS details · My bookings · Emergency help (SOS) · Language (EN/SW/LG/ACH). `0` back, `00` home. |
| SMS | Text what you want ("nataka kuona tembo") → suggestions. `HELP` → emergency numbers. `LANG lg` → language. Providers reply `YES 1234`. |
| Voice IVR | Language menu → category (spoken results + SMS) or **record your question** → Sunbird speech-to-text → answer by SMS. Luganda/Acholi/Kiswahili prompts via Sunbird TTS. |
| Multilingual | Central string table (`backend/engine/i18n.py`), English fallback, machine-translation clearly labelled "MT". |
| Voice in the web app | Mic button: browser speech for EN/SW/DE/ZH; Sunbird STT for Luganda/Acholi. "Listen" reads answers aloud. |
| Offline (PWA) | Installable. Previously viewed destinations, results, emergency numbers and saved places work offline (labelled "saved"). Booking requests are queued offline and auto-sent when back online. |
| Guides, transport & security | Every destination lists local guides, transport and security contacts with **verification** (who verified, licence no., date). Ratings come **only** from travellers with a confirmed request (one per request). Request any provider by web; they confirm by SMS `YES/NO <ref>`. Transport can be added while booking a stay. |
| Honest answers | Questions the assistant can't answer say so and give the site-manager number (`site_contact_phone` in admin) or the `HELPLINE_PHONE`. No live-weather or safety claims. |
| Safety | Admin-published advisories with **verified** flag, emergency numbers, SOS from web/USSD/SMS → SMS to safety admin. |
| Roles & dashboards | Django admin with roles: Tourism Admin, Accommodation Owner (sees only own stays/bookings), Tour Guide, Safety Admin, Community Vendor. Live impact dashboard at `/dashboard/`. |
| Marketplace-ready | Dockerfile, env-configurable, white-label `APP_NAME`, pricing plans in [`marketplace/listing.md`](marketplace/listing.md). |

Next phase (designed, not built yet): Local Market for vendors, real MTN MoMo / Airtel Money payments, advanced analytics.

---

## Architecture

```
 Smartphone (PWA)     Feature phone (USSD/SMS)     Any phone (Voice)
        │                       │                        │
        ▼                       ▼                        ▼
   /api/*  ───────────────  /at/ussd  /at/sms  ────  /at/voice
        └──────────────┬──────────────────────────────┘
                       ▼
           backend/engine  (pure Python, fully tested)
   recommender · qa · planner · bookings · ussd · sms · voice · i18n
        │                 │                     │
   repo interface    Sunbird AI            LLM (optional)
   ├─ DjangoRepo (PostgreSQL/SQLite + admin)
   └─ MemoryRepo (tests + zero-dependency lite server)
                       │
              Africa's Talking SMS API
```

* **`backend/engine/`** holds all business logic and has **no third-party dependencies**. Django and the lite server both call `engine.api.handle()`, so behaviour is identical.
* The AI never invents places, prices or safety facts: the LLM only interprets requests and phrases answers from our database records.

```
zuri/
├── backend/
│   ├── engine/              # core logic (search, Q&A, USSD, SMS, voice, i18n) + tests
│   │   ├── data/seed_data.py  # Uganda demo data (read the header!)
│   │   └── liteserver.py      # Plan B: stdlib-only server
│   ├── echotrail/           # Django project settings/urls
│   ├── tourism/             # Django app: models, admin roles, dashboard, seed command
│   └── requirements.txt
├── frontend/                # PWA (no build step): index.html, app.js, styles.css, sw.js
├── docs/                    # demo script, Africa's Talking setup
├── marketplace/             # AT Marketplace listing + logo
├── Dockerfile · docker-entrypoint.sh · docker-compose.yml
└── .env.example
```

---

## Quick start (local)

Requirements: Python 3.11+.

```bash
git clone https://github.com/NakazibweRose/Zuri.git
cd Zuri
cp .env.example .env            # Windows: copy .env.example .env

cd backend
python -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python manage.py makemigrations tourism
python manage.py migrate
python manage.py setup_roles
python manage.py seed_demo
python manage.py createsuperuser
python manage.py runserver 0.0.0.0:8000
```

* Traveller app: http://localhost:8000
* Admin: http://localhost:8000/admin
* Live impact dashboard: http://localhost:8000/dashboard/

> Commit the generated `backend/tourism/migrations/0001_initial.py` after the first `makemigrations`.

**Real photos:** run `python scripts/fetch_images.py` once (needs internet). It downloads a freely-licensed Wikimedia Commons photo per destination into `frontend/images/` with photographer credits. Check them, then commit.

**Plan B (no installs at all):** `cd backend && python -m engine.liteserver` serves the same app and callbacks from memory.

### Check your keys and pre-translate (run on your laptop)
```bash
python -m engine.check_services                       # ✓/✗ for Africa's Talking, Sunbird, LLM with fixes
python -m engine.translate_catalog --langs lg ach     # saves Luganda/Acholi translations (commit the JSON)
```

### Tests
```bash
cd backend
python -m unittest discover -s engine/tests -t . -v   # engine: 31 tests, no Django needed
python manage.py test tourism                          # Django integration
```
GitHub Actions runs both on every push (`.github/workflows/ci.yml`).

---

## Connect Africa's Talking (sandbox)

1. Expose your server: `ngrok http 8000` → put the HTTPS URL in `.env` as `PUBLIC_BASE_URL`.
2. In the AT sandbox dashboard (username `sandbox`) create an API key → `AT_API_KEY`.
3. **USSD** → Create channel → callback `https://<ngrok>/at/ussd`.
4. **SMS** → Incoming messages callback `https://<ngrok>/at/sms` (shortcode/keyword in sandbox).
5. **Voice** → set the phone number's callback to `https://<ngrok>/at/voice`.
6. Set `DEMO_PROVIDER_PHONE` to a teammate's phone (the "host"), and `SAFETY_ADMIN_PHONE`.
7. Open the AT **simulator**, dial the USSD code, send SMS, and watch `/dashboard/`.

Details and troubleshooting: [`docs/africastalking-setup.md`](docs/africastalking-setup.md).

## Languages, Sunbird AI and LLM

* `SUNBIRD_TOKEN` enables Luganda/Acholi/Kiswahili translation, speech-to-text and text-to-speech ([Sunbird AI](https://docs.sunbird.ai), built in Kampala). Sign up at https://api.sunbird.ai/register, verify your email, and copy the token from https://api.sunbird.ai/keys. Then run `python -m engine.check_services` and `python -m engine.translate_catalog --langs lg ach`.
* `LLM_PROVIDER` + `LLM_API_KEY` (optional) make answers more natural. Any OpenAI-compatible API works (Groq and Gemini have free tiers), as does Anthropic.
* Without either, everything still works with the rule-based engine (English answers for questions; interface in all 6 languages).

**Review status:** English, Kiswahili, German and Chinese interface strings are complete. **Luganda strings are a draft and Acholi is partial**. A fluent speaker must review them in `backend/engine/i18n.py` before any public launch.

## Data honesty

* Destinations are real; fees, hours and costs are **indicative** and labelled as such, with sources.
* Real lodges are listed **info-only** (no invented prices or availability).
* Every homestay and guide marked **Demo** is fictional, for demonstrating the booking flow.
* No security conditions are invented. Only 999/112 and admin-verified advisories are shown as verified.

## Deployment

* **Docker:** `docker build -t echotrail . && docker run -p 8000:8000 --env-file .env echotrail`
* **With PostgreSQL:** `docker compose up --build`
* **Render / Railway:** deploy the Dockerfile and set the env vars from `.env.example`.
* **Africa's Talking Marketplace:** see [`marketplace/listing.md`](marketplace/listing.md).

Keep `--workers 1` (already set): the voice IVR keeps call state in memory.

## Security notes

Secrets only live in environment variables, and `.env` is git-ignored. Provider phone numbers are never returned by public APIs. Booking status lookups require both the reference and the traveller's phone. Only the listing's provider phone can confirm a booking by SMS. Set `ADMIN_TOKEN` to protect `/api/stats`.
