"""Conversational trip planning (rule-based core, optional LLM polish).

Given days, interests and an optional budget, build a day-by-day itinerary from
OUR destinations, with indicative costs, stays, protocols and emergency info.
"""
from . import i18n, lexicon, llm, translate
from .recommender import detect_tags, nearby_accommodations
from .util import haversine_km

KAMPALA = (0.3476, 32.5825)


def plan(repo, days=3, interests="", budget_ugx=None, lang="en"):
    lang = i18n.lang_or_default(lang)
    days = max(1, min(int(days or 3), 14))
    tags, _ = detect_tags(interests or "")
    if lang != "en" and interests:
        en = translate.to_english(interests, lang)
        if en:
            more, _ = detect_tags(en)
            tags = list(dict.fromkeys(tags + more))
    if not tags:
        tags = ["wildlife", "culture", "nature"]
    if budget_ugx and budget_ugx / days < 200000 and "budget" not in tags:
        tags.append("budget")

    # Greedy route: each step picks the stop that adds the most *uncovered* interests,
    # minus a distance penalty from the previous stop (keeps the trip realistic).
    route, used_days, here, covered = [], 0, KAMPALA, set()
    pool = [d for d in repo.destinations() if d.get("is_published", True)]

    def value(d):
        dtags = set(d.get("tags", []))
        gain = sum((4.0 if t not in covered else 0.8) for t in tags if t in dtags)
        if gain <= 0:
            return None
        km = haversine_km(here[0], here[1], d["lat"], d["lng"])
        penalty = km / 90.0
        if "remote" in dtags and days < 6:
            penalty += 4
        if "budget" in tags:
            penalty += {1: 0, 2: 0.5, 3: 1.5}.get(d.get("budget_level", 2), 0)
        return gain - penalty

    while pool and used_days < days:
        scored = [(value(d), d) for d in pool]
        scored = [x for x in scored if x[0] is not None]
        if not scored:
            break
        scored.sort(key=lambda x: x[0], reverse=True)
        dest = scored[0][1]
        pool.remove(dest)
        stay_days = min(dest.get("min_days", 1), days - used_days)
        route.append((dest, stay_days))
        used_days += stay_days
        covered |= set(dest.get("tags", [])) & set(tags)
        here = (dest["lat"], dest["lng"])
    # visit the chosen stops in a sensible geographic order (nearest-next from Kampala)
    ordered, here = [], KAMPALA
    while route:
        nxt = min(route, key=lambda r: haversine_km(here[0], here[1], r[0]["lat"], r[0]["lng"]))
        route.remove(nxt)
        ordered.append(nxt)
        here = (nxt[0]["lat"], nxt[0]["lng"])
    route = ordered
    if route and used_days < days:  # extend the last stop to fill the trip
        dest, n = route[-1]
        route[-1] = (dest, n + days - used_days)

    itinerary, total, day_no = [], 0, 1
    protocols, prev = [], KAMPALA
    for dest, n in route:
        travel_km = round(haversine_km(prev[0], prev[1], dest["lat"], dest["lng"]))
        stays = [s for s in nearby_accommodations(repo, dest, limit=3)]
        for i in range(n):
            acts = dest.get("activities", [])
            itinerary.append({
                "day": day_no, "destination": dest["name"], "slug": dest["slug"], "icon": dest.get("icon"),
                "plan": (f"Travel ~{travel_km} km (straight-line) and settle in. " if i == 0 and travel_km > 30 else "")
                        + (acts[i % len(acts)] if acts else "Explore"),
                "stay": stays[0]["name"] if stays else None,
            })
            day_no += 1
        total += dest.get("est_daily_cost_ugx", 150000) * n
        protocols += dest.get("protocols", [])[:2]
        prev = (dest["lat"], dest["lng"])

    notes = []
    if budget_ugx:
        if total > budget_ugx:
            notes.append(f"The indicative estimate (UGX {total:,}) is above your budget (UGX {budget_ugx:,}). "
                         "Consider fewer remote parks, homestays, or shared transport.")
        else:
            notes.append(f"The indicative estimate (UGX {total:,}) fits within your budget (UGX {budget_ugx:,}).")
    notes.append("Costs are indicative per person and exclude international flights, gorilla/chimp permits and vehicle hire.")

    summary = None
    if llm.available():
        write_lang = "en" if lang in ("lg", "ach") else lang
        outline = "; ".join(f"Day {d['day']}: {d['destination']} — {d['plan']}" for d in itinerary)
        summary = llm.chat(
            f"You are a concise Uganda trip planner. In {i18n.LANGUAGES[write_lang]['name']}, write 2-3 sentences "
            "introducing this itinerary. Use only the places given; no prices or safety guarantees.",
            [{"role": "user", "content": f"Interests: {interests}. Itinerary: {outline}"}], max_tokens=180)
        if summary and write_lang != lang:
            summary, _ = translate.translate(summary, lang)

    return {
        "days": days, "tags": tags, "tag_labels": [lexicon.label(t, lang) for t in tags],
        "itinerary": itinerary, "estimated_total_ugx": total, "budget_ugx": budget_ugx,
        "notes": notes, "protocols": list(dict.fromkeys(protocols))[:6],
        "emergency_contacts": repo.emergency_contacts(), "summary": summary,
    }
