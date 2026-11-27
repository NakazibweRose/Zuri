"""USSD menu for feature phones (Africa's Talking).

AT posts sessionId, serviceCode, phoneNumber and `text`, the full input path
so far, e.g. "1*2*1". We answer with "CON ..." (continue) or "END ..." (close).
"0" goes back one step and "00" returns to the main menu.
"""
from . import bookings, config, i18n, notify
from .lexicon import CATEGORY_TAGS
from .recommender import localized_summary, nearby_accommodations, score_destination
from .repo import parse_date
from .util import truncate

LANG_CHOICES = {"1": "en", "2": "sw", "3": "lg", "4": "ach"}
MAX_LEN = 180


def short_name(name):
    return (name.replace("National Park", "NP").replace("Wildlife Reserve", "WR")
            .replace(" & the Source of the Nile", " (Nile source)"))


def _resolve(text):
    stack = []
    for part in (text or "").split("*") if text else []:
        part = part.strip()
        if part == "00":
            stack = []
        elif part == "0":
            if stack:
                stack.pop()
        elif part != "":
            stack.append(part)
    return stack


def _con(body, lang, back=True):
    if back:
        body = body + "\n" + i18n.t(lang, "ussd.back")
    return "CON " + truncate(body, MAX_LEN)


def _end(body):
    return "END " + truncate(body, MAX_LEN)


def category_destinations(repo, cat):
    tags = CATEGORY_TAGS.get(cat)
    if not tags:
        return []
    scored = [(score_destination(d, tags, "")[0], d) for d in repo.destinations() if d.get("is_published", True)]
    scored = [x for x in scored if x[0] > 0]
    # tie-break: where the category is a *primary* tag (listed early), then name (stable across databases)
    def primacy(d):
        positions = [d["tags"].index(t) for t in tags if t in d.get("tags", [])]
        return min(positions) if positions else 99
    scored.sort(key=lambda x: (-x[0], primacy(x[1]), x[1]["name"]))
    return [d for _, d in scored[:5]]


def dest_details_sms(repo, dest, lang):
    summary, _ = localized_summary(dest, lang)
    stays = nearby_accommodations(repo, dest, limit=3)
    stay_txt = ", ".join(s["name"] for s in stays) or "-"
    return i18n.t(lang, "sms.dest_details", name=dest["name"], summary=summary,
                  best_time=dest.get("best_time", "-"), stays=stay_txt)


def handle(repo, session_id, phone, text, service_code=""):
    lang = repo.get_pref(phone) or config.default_lang()
    lang = i18n.lang_or_default(lang)
    app = config.app_name()
    s = _resolve(text)

    if not s:
        return _con(i18n.t(lang, "ussd.welcome", app=app) + "\n" + i18n.t(lang, "ussd.menu"), lang, back=False)

    top = s[0]
    # ---------------------------------------------------------------- discover
    if top == "1":
        if len(s) == 1:
            return _con(i18n.t(lang, "ussd.categories"), lang)
        dests = category_destinations(repo, s[1])
        if not dests:
            return _con(i18n.t(lang, "ussd.invalid") + "\n" + i18n.t(lang, "ussd.categories"), lang)
        if len(s) == 2:
            lines = [f"{i + 1}. {short_name(d['name'])}" for i, d in enumerate(dests)]
            return _con("\n".join(lines), lang)
        try:
            dest = dests[int(s[2]) - 1]
        except (ValueError, IndexError):
            return _con(i18n.t(lang, "ussd.invalid"), lang)
        if len(s) == 3:
            summary, _ = localized_summary(dest, lang)
            return _con(short_name(dest["name"]) + ": " + truncate(summary, 70) + "\n" + i18n.t(lang, "ussd.dest_menu"), lang)
        action = s[3]
        if action == "2":
            notify.send_sms_async(repo, phone, dest_details_sms(repo, dest, lang))
            return _end(i18n.t(lang, "ussd.sms_sent"))
        if action != "1":
            return _con(i18n.t(lang, "ussd.invalid"), lang)
        stays = [a for a in nearby_accommodations(repo, dest, limit=8) if a.get("bookable")][:4]
        if not stays:
            notify.send_sms_async(repo, phone, dest_details_sms(repo, dest, lang))
            return _end(i18n.t(lang, "ussd.no_stays"))
        if len(s) == 4:
            lines = [f"{i + 1}. {truncate(a['name'].replace(' (Demo)', ''), 26)} {a['price_from_ugx'] // 1000}k"
                     for i, a in enumerate(stays)]
            return _con(i18n.t(lang, "ussd.choose_stay") + "\n" + "\n".join(lines), lang)
        try:
            stay = stays[int(s[4]) - 1]
        except (ValueError, IndexError):
            return _con(i18n.t(lang, "ussd.invalid"), lang)
        return _booking_steps(repo, phone, lang, stay, s[5:])

    # ---------------------------------------------------------------- my bookings
    if top == "2":
        mine = repo.bookings_for_phone(phone)[:3]
        if not mine:
            return _end(i18n.t(lang, "ussd.no_bookings"))
        status_words = {"pending": i18n.t(lang, "book.status.pending"),
                        "confirmed": i18n.t(lang, "book.status.confirmed"),
                        "rejected": i18n.t(lang, "book.status.rejected")}
        lines = [f"#{b['ref']} {truncate(b['accommodation_name'].replace(' (Demo)', ''), 22)} {b['check_in'][5:]}: "
                 f"{status_words.get(b['status'], b['status'])}" for b in mine]
        return _end("\n".join(lines))

    # ---------------------------------------------------------------- emergency
    if top == "3":
        if len(s) == 1:
            return _con(i18n.t(lang, "ussd.emergency"), lang)
        if s[1] == "1":
            repo.create_sos({"phone": phone, "channel": "ussd", "message": "USSD help request"})
            notify.send_sms_async(repo, phone, i18n.t(lang, "sms.emergency", app=app))
            if config.safety_admin_phone():
                notify.send_sms_async(repo, config.safety_admin_phone(),
                                      f"{app} SOS: help request from {phone} via USSD. Call them back.")
            return _end(i18n.t(lang, "ussd.sos_sent"))
        return _con(i18n.t(lang, "ussd.invalid"), lang)

    # ---------------------------------------------------------------- language
    if top == "4":
        if len(s) == 1:
            return _con(i18n.t(lang, "ussd.lang_menu"), lang)
        new = LANG_CHOICES.get(s[1])
        if not new:
            return _con(i18n.t(lang, "ussd.invalid"), lang)
        repo.set_pref(phone, new)
        return _end(i18n.t(new, "ussd.lang_set"))

    return _con(i18n.t(lang, "ussd.invalid") + "\n" + i18n.t(lang, "ussd.menu"), lang, back=False)


def _booking_steps(repo, phone, lang, stay, rest):
    """Inputs after choosing a stay: date (DDMM) -> guests -> confirm.
    Invalid entries are skipped, so the user can simply type again."""
    date_val = guests = choice = None
    last_invalid = False
    for x in rest:
        if date_val is None:
            d = parse_date(x)
            if d:
                date_val, last_invalid = d, False
            else:
                last_invalid = True
        elif guests is None:
            if x.isdigit() and 1 <= int(x) <= 20:
                guests, last_invalid = int(x), False
            else:
                last_invalid = True
        elif choice is None:
            choice = x
    if date_val is None:
        msg = (i18n.t(lang, "ussd.bad_date") + "\n" if last_invalid else "") + i18n.t(lang, "ussd.enter_date")
        return _con(msg, lang)
    if guests is None:
        msg = (i18n.t(lang, "ussd.invalid") + "\n" if last_invalid else "") + i18n.t(lang, "ussd.enter_guests")
        return _con(msg, lang)
    if choice is None:
        name = truncate(stay["name"].replace(" (Demo)", ""), 30)
        return _con(i18n.t(lang, "ussd.confirm", stay=name, date=date_val.strftime("%d/%m"), guests=guests), lang)
    if choice != "1":
        return _end(i18n.t(lang, "ussd.cancelled"))
    try:
        b = bookings.create(repo, accommodation_id=stay["id"], traveler_phone=phone, traveler_name="USSD guest",
                            check_in=date_val.isoformat(), nights=1, guests=guests, channel="ussd", lang=lang,
                            async_sms=True)
    except bookings.BookingError as e:
        if e.code == "fully_booked":
            return _end(i18n.t(lang, "ussd.full"))
        return _end(i18n.t(lang, "ussd.invalid"))
    return _end(i18n.t(lang, "ussd.booked", ref=b["ref"]))
