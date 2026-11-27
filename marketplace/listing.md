# Africa's Talking Marketplace listing — Echo Trail

Fill the submission form at marketplace.africastalking.dev with these values.

| Field | Value |
|---|---|
| **Name** | Echo Trail |
| **Slug** | `echo-trail` |
| **Logo** | `marketplace/logo.png` (512×512, required) |
| **Short description** | Multilingual, voice-first tourism discovery and community bookings over Web, USSD, SMS and Voice. |
| **Categories (AT products)** | USSD, Bulk SMS, Voice |
| **Industry** | Other (Tourism & Hospitality) |
| **Container image** | `<AT-Container registry>/echo-trail:latest` (built from the repo `Dockerfile`) |
| **Port** | 8000 |
| **Database** | Optional PostgreSQL (`DATABASE_URL`); defaults to SQLite |

## Long description
Echo Trail lets travellers describe what they want to experience ("where can I see ostriches?", "a quiet lake for a honeymoon") in English, Kiswahili, Luganda, Acholi, Chinese or German, by typing or speaking. It recommends real destinations, nearby stays, local guides and verified safety information. Community homestays and guides receive booking requests by SMS on any phone and confirm with a simple reply (YES 1234). A USSD menu and a voice line serve travellers without internet. Each deployment is white-label (`APP_NAME`), with its own listings managed in a role-based admin (owners, guides, safety admins) and a live community-impact dashboard.

## Environment variables customers set at deploy time
| Variable | Required | Purpose |
|---|---|---|
| `APP_NAME` | no | Brand name shown to travellers (white-label) |
| `SECRET_KEY` | recommended | Django secret (auto-generated if empty) |
| `AT_USERNAME` | yes | Africa's Talking username |
| `AT_API_KEY` | yes | Africa's Talking API key |
| `AT_SENDER_ID` | no | Sender ID / short code |
| `PUBLIC_BASE_URL` | yes for Voice | The instance URL, e.g. `https://echo-trail.africastalking.marketplace.dev` |
| `DEMO_PROVIDER_PHONE` | no | Default host phone for demo listings |
| `SAFETY_ADMIN_PHONE` | no | Receives SOS alerts |
| `SUNBIRD_TOKEN` | no | Luganda/Acholi/Kiswahili translation + speech |
| `LLM_PROVIDER`, `LLM_API_KEY`, `LLM_MODEL`, `LLM_BASE_URL` | no | Optional AI phrasing |
| `DATABASE_URL` | no | PostgreSQL connection string |
| `SEED_DEMO` | no | `1` loads Uganda demo data on first start |
| `DJANGO_SUPERUSER_USERNAME` / `_PASSWORD` / `_EMAIL` | yes (first run) | Creates the admin login |
| `ADMIN_TOKEN` | no | Protects `/api/stats` |

## Pricing plans (at least one required)
| Plan | Currency | Amount | Frequency | Description |
|---|---|---|---|---|
| Community | USD | 0 | monthly | Up to 5 listings, USSD + SMS booking, web app. For homestays and community groups. |
| Operator | USD | 25 | monthly | Up to 50 listings, voice IVR, multilingual AI assistant, role-based admin, impact dashboard. |
| Destination | USD | 99 | monthly | Unlimited listings, district/park-wide deployment, safety alert broadcasting, priority support. |

AT usage (SMS, USSD sessions, voice minutes) is billed to the customer's own Africa's Talking account.

## Before submitting
- [ ] `docker build -t echo-trail .` succeeds, and the container serves `/api/health`.
- [ ] Push to the AT-Container registry with the credentials from the submission form.
- [ ] Upload the logo, add the plans, and accept the Terms of Service and Privacy Policy.
