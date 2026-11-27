"""Intent-based tourism discovery.

Pipeline
1. Detect experience tags from the query in any of the six languages (lexicon).
2. If the query is not English and a translator is configured, translate it to
   English and detect tags again.
3. If an LLM is configured, ask it to map the request onto our tag list
   (handles phrasing the lexicon misses). The LLM never invents places: it can
   only pick tags, and ranking is done over OUR database.
4. Score every destination, explain why it matches, attach nearby stays.
5. Localise summaries (hand-written translations first, then machine
   translation, labelled as such).
"""
from . import i18n, lexicon, llm, translate
from .util import contains_term, haversine_km, normalize

KAMPALA = (0.3476, 32.5825)


def detect_tags(text):
    norm = normalize(text)
    found = []
    for tag, info in lexicon.TAGS.items():
        if any(contains_term(norm, term) for term in info["terms"]):
            found.append(tag)
    wants_stay = any(contains_term(norm, term) for term in lexicon.STAY_TERMS)
    return found, wants_stay


def llm_tags(query):
    if not llm.available():
        return [], False
    allowed = ", ".join(lexicon.TAGS.keys())
    data = llm.chat_json(
        "You map a traveller's request (any language) to experience tags for Uganda tourism search. "
        f"Allowed tags: {allowed}. Pick only tags that clearly apply. "
        'Return {"tags": [...], "wants_accommodation": true|false, "english": "<request in English>"}.',
        query)
    if not data:
        return [], False
    tags = [t for t in data.get("tags", []) if t in lexicon.TAGS]
    return tags, bool(data.get("wants_accommodation"))


def nearby_accommodations(repo, dest, radius_km=40, limit=4):
    out = []
    for acc in repo.accommodations():
        km = haversine_km(dest["lat"], dest["lng"], acc["lat"], acc["lng"])
        if km <= radius_km or acc.get("destination") == dest["slug"]:
            item = dict(acc)
            item["distance_km"] = round(km, 1)
            out.append(item)
    out.sort(key=lambda a: (not a.get("bookable"), a["distance_km"]))
    return out[:limit]


def localized_summary(dest, lang):
    """Returns (text, machine_translated: bool)."""
    if lang == "en":
        return dest["summary"], False
    hand = (dest.get("summary_i18n") or {}).get(lang)
    if hand:
        return hand, False
    text, provider = translate.translate(dest["summary"], lang)
    return text, provider not in (None, "none-needed")


def score_destination(dest, tags, norm_query):
    score = 0.0
    matched = []
    dtags = set(dest.get("tags", []))
    for tag in tags:
        if tag in dtags:
            # specific animals/features weigh more than generic tags
            weight = 2.0 if tag in ("wildlife", "nature", "photography", "family", "budget") else 4.0
            score += weight
            matched.append(tag)
    if "family" in tags and not dest.get("family_friendly"):
        score -= 3
    if "budget" in tags:
        score += {1: 1.5, 2: 0.5, 3: -1.5}.get(dest.get("budget_level", 2), 0)
    if "near-kampala" in tags:
        km = haversine_km(KAMPALA[0], KAMPALA[1], dest["lat"], dest["lng"])
        score += 2.0 if km < 120 else (-1.0 if km > 250 else 0)
    # direct name / description words
    name_norm = normalize(dest["name"])
    if norm_query and (name_norm in norm_query or any(w in norm_query.split() for w in name_norm.split() if len(w) > 4)):
        score += 6
    return score, matched


def search(repo, query, lang="en", limit=5):
    lang = i18n.lang_or_default(lang)
    query = (query or "").strip()
    tags, wants_stay = detect_tags(query)
    used = {"lexicon": bool(tags), "translation": False, "llm": False}

    english = None
    if query and lang != "en":
        english = translate.to_english(query, lang)
        if english:
            used["translation"] = True
            more, stay2 = detect_tags(english)
            tags = list(dict.fromkeys(tags + more))
            wants_stay = wants_stay or stay2

    if query:
        more, stay3 = llm_tags(query)
        if more:
            used["llm"] = True
            tags = list(dict.fromkeys(tags + more))
            wants_stay = wants_stay or stay3

    norm_query = normalize(english or query)
    scored = []
    for dest in repo.destinations():
        if dest.get("is_published") is False:
            continue
        s, matched = score_destination(dest, tags, norm_query)
        scored.append((s, matched, dest))
    scored.sort(key=lambda x: x[0], reverse=True)

    exact = [x for x in scored if x[0] > 0]
    fallback = not exact
    picks = exact[:limit] if exact else _popular(scored, limit)

    results = []
    any_mt = False
    for s, matched, dest in picks:
        summary, mt = localized_summary(dest, lang)
        any_mt = any_mt or mt
        stays = nearby_accommodations(repo, dest)
        results.append({
            "slug": dest["slug"], "name": dest["name"], "icon": dest.get("icon", "📍"),
            "region": dest["region"], "summary": summary, "machine_translated": mt,
            "why": [lexicon.label(t, lang) for t in matched],
            "score": round(s, 1), "budget_level": dest.get("budget_level"),
            "family_friendly": dest.get("family_friendly"),
            "best_time": dest.get("best_time"), "image_url": dest.get("image_url", ""),
            "lat": dest["lat"], "lng": dest["lng"],
            "stays": [{"id": a["id"], "name": a["name"], "kind": a["kind"], "distance_km": a["distance_km"],
                       "price_from_ugx": a.get("price_from_ugx"), "bookable": a.get("bookable"),
                       "is_demo": a.get("is_demo")} for a in stays],
        })

    return {
        "query": query, "lang": lang, "tags": tags, "tag_labels": [lexicon.label(t, lang) for t in tags],
        "wants_accommodation": wants_stay, "fallback": fallback, "results": results,
        "machine_translated": any_mt, "engines": used,
        "intro": _intro(query, lang, results, fallback),
    }


def _popular(scored, limit):
    order = ["murchison-falls-np", "queen-elizabeth-np", "bwindi-np", "jinja-source-of-the-nile",
             "lake-mburo-np", "kidepo-valley-np", "sipi-falls"]
    by_slug = {x[2]["slug"]: x for x in scored}
    picks = [by_slug[s] for s in order if s in by_slug]
    return [(0, [], p[2]) for p in picks[:limit]]


def _intro(query, lang, results, fallback):
    """Short friendly sentence from the LLM, grounded on the picked results only."""
    if not (llm.available() and query and results):
        return None
    names = "; ".join(f"{r['name']} ({', '.join(r['why']) or 'popular'})" for r in results[:3])
    # LLMs are weak in Luganda/Acholi: write in English, then let Sunbird translate.
    write_lang = "en" if lang in ("lg", "ach") else lang
    lname = i18n.LANGUAGES[write_lang]["name"]
    text = llm.chat(
        "You are a warm, concise Uganda travel assistant. Write ONE or TWO short sentences introducing the "
        f"recommendations, in {lname}. Mention only the places listed. Do not state prices, opening hours or "
        "safety guarantees.",
        [{"role": "user", "content": f"Traveller asked: {query}\nPlaces: {names}"}], max_tokens=120)
    if text and write_lang != lang:
        text, _ = translate.translate(text, lang)
    return text
