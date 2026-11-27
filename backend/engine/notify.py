"""Outgoing SMS through Africa's Talking.

Every message is also written to the repo's SMS log, so the dashboard shows an
"SMS outbox" even when AT credentials are missing (handy for rehearsals).
"""
import logging
import threading

from . import config
from .util import http_json, normalize_phone

log = logging.getLogger(__name__)


def at_base():
    return "https://api.sandbox.africastalking.com" if config.at_is_sandbox() else "https://api.africastalking.com"


def send_sms(repo, to, message):
    to = normalize_phone(to)
    if not to:
        return {"status": "skipped", "reason": "no number"}
    if not config.at_api_key():
        log.info("[SMS not sent — no AT_API_KEY] to=%s msg=%s", to, message)
        repo.log_sms(to, message, "logged-only")
        return {"status": "logged-only"}
    form = {"username": config.at_username(), "to": to, "message": message}
    if config.at_sender_id():
        form["from"] = config.at_sender_id()
    try:
        data = http_json("POST", at_base() + "/version1/messaging", form=form, timeout=20,
                         headers={"apiKey": config.at_api_key(), "Accept": "application/json"})
        recipients = (data.get("SMSMessageData") or {}).get("Recipients") or [{}]
        status = recipients[0].get("status", "unknown")
        repo.log_sms(to, message, status)
        return {"status": status, "response": data}
    except Exception as exc:
        log.warning("AT SMS failed: %s", exc)
        repo.log_sms(to, message, f"error: {exc}"[:200])
        return {"status": "error", "error": str(exc)}


def send_sms_async(repo, to, message):
    """Fire-and-forget, so USSD/voice responses are never delayed by SMS calls.
    Set SYNC_SMS=1 to send inline (used by tests)."""
    if config.flag("SYNC_SMS"):
        send_sms(repo, to, message)
        return None
    t = threading.Thread(target=send_sms, args=(repo, to, message), daemon=True)
    t.start()
    return t
