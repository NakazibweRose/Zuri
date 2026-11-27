"""'Ask about this destination' — grounded question answering.

Answers are built ONLY from the destination record, nearby accommodation,
guides and admin-published alerts. With an LLM configured the wording is more
natural, but the model receives the same context and is told not to go beyond
it. Without an LLM, intent rules compose the answer.

Safety rule: we never say a place is "safe". We show verified advisories (if
any), emergency numbers, and label everything else as general advice.
"""
import json
import re

from . import i18n, llm, translate
from .recommender import nearby_accommodations
from .util import contains_term, normalize

INTENTS = {
    "children": ["kid", "kids", "child", "children", "family", "baby", "watoto", "mtoto", "familia", "kinder",
                 "familie", "孩子", "儿童", "小孩", "家庭", "abaana", "omwana", "lutino", "age", "old"],
    "money": ["money", "cost", "costs", "price", "prices", "fee", "fees", "how much", "carry", "cash", "budget", "expensive",
              "pesa", "gharama", "bei", "kosten", "preis", "geld", "teuer", "钱", "费用", "价格", "多少", "ssente", "permit"],
    "stay": ["stay", "accommodation", "hotel", "lodge", "sleep", "overnight", "homestay", "km", "kilomet", "near",
             "nearby", "malazi", "kulala", "unterkunft", "ubernachten", "住宿", "酒店", "过夜", "okusula", "buto"],
    "safety": ["safe", "safety", "security", "secure", "alone", "danger", "dangerous", "police", "hospital", "emergency",
               "crime", "salama", "usalama", "hatari", "sicher", "sicherheit", "gefahr", "allein", "安全", "危险", "报警",
               "obukuumi", "kabi"],
    "packing": ["pack", "packing", "bring", "wear", "clothes", "clothing", "shoes", "beba", "vaa", "nguo",
                "einpacken", "mitnehmen", "anziehen", "kleidung", "带", "穿", "打包", "衣服"],
    "guide": ["guide", "guides", "ranger", "mwongozaji", "kiongozi", "fuhrer", "reiseleiter", "导游", "向导", "omulambuzi"],
    "best_time": ["when", "best time", "season", "weather", "rain", "month", "lini", "wakati", "msimu", "mvua",
                  "wann", "reisezeit", "wetter", "regen", "什么时候", "季节", "天气", "下雨"],
    "getting_there": ["get there", "how to get", "how do i get", "drive", "road", "flight", "fly", "far", "transport",
                      "kufika", "barabara", "anreise", "anfahrt", "flug", "怎么去", "交通", "多远", "开车"],
    "hours": ["open", "opening", "hours", "close", "closing", "saa", "kufungua", "offnungszeiten",
              "geoffnet", "开放", "几点", "营业"],
    "activities": ["activities", "activity", "what can", "things to", "shughuli", "aktivitaten",
                   "machen", "活动", "做什么", "玩"],
    "accessibility": ["wheelchair", "disability", "disabled", "accessible", "elderly", "mobility", "blind",
                      "ulemavu", "rollstuhl", "barrierefrei", "轮椅", "无障碍", "老人"],
    "protocols": ["rule", "rules", "protocol", "allowed", "requirement", "requirements", "need", "permit", "visa",
                  "sheria", "regeln", "erlaubt", "规定", "需要"],
}


def detect_intents(text):
    norm = normalize(text)
    return [name for name, terms in INTENTS.items() if any(contains_term(norm, t) for t in terms)]


def _radius_km(text):
    m = re.search(r"(\d{1,3})\s*(km|kilomet|公里)", normalize(text))
    return int(m.group(1)) if m else None


def _context(repo, dest, radius):
    stays = nearby_accommodations(repo, dest, radius_km=radius or 40, limit=6)
    if radius:
        stays = [s for s in stays if s["distance_km"] <= radius]
    guides = repo.guides(dest["slug"])
    alerts = repo.alerts(dest["slug"])
    return stays, guides, alerts


def _stay_line(s):
    price = f"from UGX {s['price_from_ugx']:,}/night" if s.get("price_from_ugx") else "contact directly for rates"
    demo = " [demo listing]" if s.get("is_demo") else ""
    book = " — can be requested in Echo Trail" if s.get("bookable") else ""
    return f"{s['name']} ({s['kind']}, ~{s['distance_km']} km, {price}){book}{demo}"


def rule_answer(dest, intents, question, stays, guides, alerts, contacts, radius):
    """Compose an English answer as sections. verified=True only for official/admin-verified facts."""
    sections = []

    def add(title, text, verified=False, kind="info"):
        sections.append({"title": title, "text": text, "verified": verified, "kind": kind})

    if not intents:
        intents = ["activities"]
    for intent in intents:
        if intent == "children":
            if dest.get("family_friendly"):
                text = f"{dest['name']} is generally suitable for families."
            else:
                text = f"{dest['name']} has age or fitness restrictions for some activities."
            kid_rules = [p for p in dest.get("protocols", []) if "age" in p.lower()]
            if kid_rules:
                text += " " + " ".join(kid_rules)
            add("Children & families", text)
        elif intent == "money":
            text = dest.get("fees", "")
            if dest.get("est_daily_cost_ugx"):
                text += f" A rough planning figure is about UGX {dest['est_daily_cost_ugx']:,} per person per day " \
                        "including simple accommodation, food and local transport (indicative only)."
            if "Karamoja" in dest.get("region", "") or dest.get("budget_level", 1) >= 2:
                text += " Carry some cash: card and mobile money coverage can be limited in remote areas."
            add("Costs & money", text.strip())
        elif intent == "stay":
            if stays:
                lines = "; ".join(_stay_line(s) for s in stays)
                prefix = f"Within {radius} km: " if radius else "Nearby: "
                add("Places to stay", prefix + lines)
            else:
                add("Places to stay", f"We have no listed accommodation within {radius or 40} km yet.")
        elif intent == "safety":
            verified = [a for a in alerts if a.get("verified")]
            if verified:
                add("Verified advisories", " ".join(f"{a['title']}: {a['message']}" for a in verified),
                    verified=True, kind="safety")
            else:
                add("Verified advisories", "There are no verified advisories published for this destination right now. "
                    "That does not mean there are no risks.", verified=True, kind="safety")
            nums = ", ".join(f"{c['label']} {c['number']}" for c in contacts)
            add("Emergency numbers", nums + f". Nearest main town: {dest.get('nearest_town', '-')}.",
                verified=True, kind="safety")
            general = "Travel with a registered guide or ranger where required, tell someone your " \
                      "plans, keep valuables out of sight and follow park rules."
            if "alone" in normalize(question):
                general += " Solo travellers should use registered guides and avoid travelling remote roads after dark."
            add("General advice", general, kind="safety")
        elif intent == "packing":
            add("What to pack", " ".join(p for p in dest.get("protocols", []) if any(
                w in p.lower() for w in ("pack", "wear", "bring", "clothes", "boots", "shoes", "jacket", "warm")))
                or "Light layers, a rain jacket, sunscreen, a hat, insect repellent, comfortable shoes and your ID/passport.")
        elif intent == "guide":
            if guides:
                add("Local guides", "; ".join(
                    f"{g['name']} — speaks {', '.join(g.get('languages', []))}, about UGX {g.get('price_per_day_ugx', 0):,}/day"
                    + (" [demo]" if g.get("is_demo") else "") for g in guides))
            else:
                add("Local guides", "We don't have a listed guide here yet. Rangers or registered local guides are usually "
                    "available on site — ask at the visitor centre.")
        elif intent == "best_time":
            add("Best time to visit", dest.get("best_time", ""))
        elif intent == "getting_there":
            add("Getting there", dest.get("how_to_get_there", ""))
        elif intent == "hours":
            add("Opening hours", dest.get("hours", ""))
        elif intent == "accessibility":
            add("Accessibility", dest.get("accessibility", "Ask the site in advance about accessibility."))
        elif intent == "protocols":
            add("Travel protocols", " ".join(dest.get("protocols", [])))
        elif intent == "activities":
            acts = ", ".join(dest.get("activities", []))
            wild = ", ".join(dest.get("wildlife", []))
            add("What you can do", f"Activities: {acts}." + (f" Wildlife: {wild}." if wild else ""))
    # remove duplicate titles while keeping order
    seen, unique = set(), []
    for s in sections:
        if s["title"] not in seen:
            unique.append(s)
            seen.add(s["title"])
    return unique


def answer(repo, slug, question, lang="en", history=None):
    lang = i18n.lang_or_default(lang)
    dest = repo.destination(slug)
    if not dest:
        return {"error": "destination_not_found"}
    question = (question or "").strip()
    q_en = translate.to_english(question, lang) if lang != "en" else None
    intents = detect_intents(question)
    if q_en:
        intents = list(dict.fromkeys(intents + detect_intents(q_en)))
    radius = _radius_km(question) or (_radius_km(q_en) if q_en else None)
    if radius and "stay" not in intents:
        intents.append("stay")
    stays, guides, alerts = _context(repo, dest, radius)
    contacts = repo.emergency_contacts()
    sections = rule_answer(dest, intents, q_en or question, stays, guides, alerts, contacts, radius)

    text = _llm_answer(dest, question, lang, history, stays, guides, alerts, contacts)
    llm_used = bool(text)
    mt = False
    if not text:
        text = "\n\n".join(f"{s['title']}: {s['text']}" for s in sections)
        if lang != "en":
            translated, provider = translate.translate(text, lang)
            if provider:
                text, mt = translated, True
    # Safety sections are always attached verbatim (never paraphrased by the model).
    safety_sections = [s for s in sections if s["kind"] == "safety"]
    return {
        "destination": dest["slug"], "question": question, "lang": lang, "intents": intents,
        "answer": text, "sections": sections if not llm_used else safety_sections,
        "llm_used": llm_used, "machine_translated": mt,
        "translation_available": translate.available_for(lang),
    }


def _llm_answer(dest, question, lang, history, stays, guides, alerts, contacts):
    if not llm.available():
        return None
    write_lang = "en" if lang in ("lg", "ach") else lang
    lname = i18n.LANGUAGES[write_lang]["name"]
    context = {
        "destination": {k: dest.get(k) for k in ("name", "region", "district", "nearest_town", "summary", "description",
                                                 "activities", "wildlife", "best_time", "hours", "fees",
                                                 "how_to_get_there", "accessibility", "protocols", "family_friendly",
                                                 "est_daily_cost_ugx")},
        "nearby_accommodation": [{k: s.get(k) for k in ("name", "kind", "distance_km", "price_from_ugx", "bookable", "is_demo")}
                                 for s in stays],
        "guides": [{k: g.get(k) for k in ("name", "languages", "price_per_day_ugx", "is_demo")} for g in guides],
        "verified_alerts": [a for a in alerts if a.get("verified")],
        "emergency_contacts": contacts,
    }
    system = (
        "You are Echo Trail, a multilingual Uganda travel assistant. Answer the traveller's question using ONLY the "
        "CONTEXT JSON. If the context does not contain the answer, say you don't have verified information and suggest "
        "who to ask (the site, UWA, the lodge). Never invent prices, phone numbers, availability or security facts. "
        "Never say a place is completely safe; for safety questions mention verified alerts (or that none are "
        "published) and the emergency numbers. Fees and costs in the context are indicative — say so. Mark demo "
        f"listings as demo. Reply in {lname}, in under 130 words, friendly and practical.\n\nCONTEXT:\n"
        + json.dumps(context, ensure_ascii=False))
    msgs = []
    for h in (history or [])[-6:]:
        if h.get("role") in ("user", "assistant") and h.get("content"):
            msgs.append({"role": h["role"], "content": str(h["content"])[:1000]})
    msgs.append({"role": "user", "content": question})
    text = llm.chat(system, msgs, max_tokens=400)
    if text and write_lang != lang:
        text, _ = translate.translate(text, lang)
    return text
