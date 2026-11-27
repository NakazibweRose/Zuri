# Echo Trail — 3-minute demo script

**Roles:** Presenter · "Tourist" (laptop + phone) · "Host" (basic phone = `DEMO_PROVIDER_PHONE`)
**On screen:** laptop browser with the app, a second tab on `/dashboard/`, and the AT simulator.

## Before you go on stage (checklist)
- [ ] Server running and reachable through ngrok; the `PUBLIC_BASE_URL` in `.env` matches.
- [ ] `/api/health` returns `ok`; run `python manage.py seed_demo --reset` for clean data.
- [ ] `python -m engine.check_services` shows ✓ for Africa's Talking and Sunbird. Test one Luganda voice question.
- [ ] Do one full rehearsal: USSD booking → host replies YES → traveller SMS → dashboard updates.
- [ ] Browser zoom at 125%. Phone notifications on, other apps silenced.
- [ ] Backup: screen recording of the full flow, plus `python -m engine.liteserver` in case Django fails.

## 0:00 — Problem (30 s)
"Uganda welcomed 1.64 million international visitors in 2025, but leisure arrivals grew by only 0.4%. Tourists don't know *where* to find what they want, and the rural guides and homestays who could host them are invisible online. Many have only a basic phone."

## 0:30 — Discover by experience (40 s)
1. Home → click the mic → say: *"Where can I see ostriches and stay overnight?"*
2. Results: **Kidepo Valley** and **Pian Upe**, with "Why it matches: Ostriches" and nearby stays.
3. Switch the language to **Deutsch** and type *"Wo kann ich Gorillas sehen?"* → Bwindi. Optionally switch to **Luganda** to show the interface and voice.

## 1:10 — Trustworthy answers (30 s)
1. Open Kidepo → tap **"Is it safe to visit alone?"**
2. Point out: verified advisories, emergency numbers 999/112, and *"we never label a place completely safe"*.

## 1:40 — Community booking on a basic phone (50 s)
1. Click **Request booking** on *Karamoja Community Homestay*, fill in the form, and submit → `#ref`.
2. **The host's phone buzzes**: *"NEW booking #2219… Reply YES 2219"*. The host replies **YES 2219**.
3. **The tourist's phone buzzes**: *"Booking #2219 CONFIRMED"*.
4. Switch to the dashboard tab: **UGX earned by community providers** goes up.

## 2:30 — No internet? (20 s)
Dial the USSD code in the simulator: `1 Discover → 1 Wildlife → choose a park → 1 Book a stay`. Mention SMS ("nataka kuona tembo") and the voice line in Luganda.

## 2:50 — Business (10 s)
"A white-label plugin on the Africa's Talking Marketplace: lodges, tour operators and district tourism offices deploy their own Echo Trail. Pricing: a free community tier, a monthly plan, and a small commission per confirmed booking."

## Likely judge questions
* **Is the AI making things up?** No. It only interprets requests and phrases answers from our database. Prices are labelled indicative, and demo listings are labelled Demo.
* **Payments?** Mobile money is the next phase. Today, deposits are agreed with the host after confirmation.
* **Luganda/Acholi quality?** We use Sunbird AI's Ugandan models, and our interface strings are being reviewed by native speakers.
* **Scale?** It's one Docker image. Each Marketplace customer gets their own instance with their own listings and AT account.
