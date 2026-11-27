# Africa's Talking setup

All callbacks are plain HTTP POSTs to this server. Every one is handled by `backend/engine/api.py`.

| Product | Callback URL | Handler |
|---|---|---|
| USSD | `https://<public-url>/at/ussd` | `engine/ussd.py` (replies `CON …` / `END …`) |
| SMS (incoming) | `https://<public-url>/at/sms` | `engine/sms_inbound.py` |
| SMS (delivery reports, optional) | `https://<public-url>/at/sms/delivery` | acknowledges |
| Voice | `https://<public-url>/at/voice` | `engine/voice.py` (returns XML) |

## 1. Public URL
```bash
ngrok http 8000
```
Copy the `https://…ngrok-free.app` URL into `.env` → `PUBLIC_BASE_URL=` and restart the server. Voice callbacks use it for `callbackUrl`.

## 2. Sandbox credentials
`AT_USERNAME=sandbox`. Generate an API key under Settings → API Key and put it in `AT_API_KEY`. SMS sent in sandbox mode appear in the **simulator**. With no key, SMS are only written to the SMS log and the dashboard, which is useful for rehearsing.

## 3. USSD
Sandbox → USSD → Create channel → choose a code → callback `/at/ussd`. Test it in the simulator.

USSD tree:
```
Welcome
1 Discover experiences
  1 Wildlife | 2 Waterfalls & hiking | 3 Culture | 4 Birds | 5 Adventure | 6 Lakes
    → top 5 destinations → 1 Book a stay (stay → date DDMM → guests → confirm) | 2 SMS details
2 My bookings
3 Emergency help → 1 Send help request (SMS to SAFETY_ADMIN_PHONE)
4 Language → 1 English 2 Kiswahili 3 Luganda 4 Acholi
0 = back, 00 = main menu
```

## 4. Two-way SMS
Sandbox → SMS → Shortcodes / Keywords → create one and set the incoming callback to `/at/sms`.
* Traveller: `ostriches`, `nataka kuona tembo`, `HELP`, `LANG lg`
* Host: `YES 1234` / `NO 1234` (also NDIYO/HAPANA, JA/NEIN)

## 5. Voice
Voice needs a virtual number (live account). Set its callback to `/at/voice`. The flow:
1. The caller presses 1–4 for a language.
2. They press 1–4 for a category (spoken answer + SMS), or 9 to record a question (answer by SMS).

Luganda, Acholi and Kiswahili prompts use Sunbird text-to-speech (`<Play>`). Otherwise prompts are read in English (`<Say>`). The first call in each language generates the audio, then it's cached for about 25 minutes, so **make one test call just before the demo**.

## Troubleshooting
* **USSD says "connection problem":** your server took longer than ~10 s or ngrok changed. Run locally with ngrok; don't use a free host that sleeps.
* **No SMS:** check the SMS log in `/admin` or `/dashboard/`. A status of `logged-only` means `AT_API_KEY` isn't set.
* **Voice question never answered:** the Sunbird token expired, or the recording URL isn't reachable. Check the server logs.
