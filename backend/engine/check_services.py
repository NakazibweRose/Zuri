"""Check every external service and say exactly what's wrong.

    cd backend
    python -m engine.check_services

Tests: Africa's Talking credentials, Sunbird translation + text-to-speech +
speech-to-text (round trip: it speaks a Luganda sentence, then transcribes it),
and the optional LLM.
"""
import json

from . import config, llm, sunbird
from .notify import at_base
from .util import HttpError, http_request


def ok(msg):
    print("  ✓ " + msg)


def bad(msg, fix=""):
    print("  ✗ " + msg + (f"\n      → {fix}" if fix else ""))


def check_at():
    print("Africa's Talking")
    if not config.at_api_key():
        return bad("AT_API_KEY is empty", "Put your key in .env, save, restart the server.")
    print(f"    username={config.at_username()}  environment={'sandbox' if config.at_is_sandbox() else 'live'}")
    try:
        _, body, _ = http_request("GET", f"{at_base()}/version1/user?username={config.at_username()}",
                                  headers={"apiKey": config.at_api_key(), "Accept": "application/json"}, timeout=20)
        data = json.loads(body.decode())
        ok(f"credentials accepted (balance: {(data.get('UserData') or {}).get('balance', '?')})")
    except HttpError as e:
        if e.status == 401:
            bad("401 — username and API key don't match",
                "AT_USERNAME=sandbox needs a key generated INSIDE the Sandbox app (Sandbox → Settings → API Key). "
                "A live app's key needs that app's username. Generating a new key cancels the old one.")
        else:
            bad(f"HTTP {e.status}: {e.body[:120]}")
    except Exception as e:
        bad(f"cannot reach Africa's Talking: {e}", "Check your internet connection.")


def check_sunbird():
    print("Sunbird AI (Luganda / Acholi / Kiswahili)")
    if not sunbird.available():
        return bad("SUNBIRD_TOKEN is empty — Luganda/Acholi voice and translation are OFF",
                   "Sign up at https://api.sunbird.ai/register, verify your email, copy the token from https://api.sunbird.ai/keys into .env as SUNBIRD_TOKEN, restart.")
    for lang in ("lg", "ach"):
        t = sunbird.translate("Where can I see elephants?", lang, "en")
        ok(f"translate en→{lang}: {t}") if t else bad(f"translate en→{lang} failed",
                                                     "Check the token was copied fully (no spaces). If you used /auth/refresh-token, the old one stopped working. Sunbird may also be busy — retry.")
    url = sunbird.speak_url("Njagala okulaba enjovu.", "lg")
    if not url:
        return bad("text-to-speech failed", "Check SUNBIRD_TOKEN and retry in a minute (the model may be loading).")
    ok("text-to-speech (Luganda) returned audio")
    try:
        _, audio, headers = http_request("GET", url, timeout=30)
        text = sunbird.transcribe(audio, "lg", filename="test.wav", content_type=headers.get("Content-Type", "audio/wav"))
        ok(f"speech-to-text (Luganda) heard: {text!r}") if text else bad("speech-to-text returned nothing")
    except Exception as e:
        bad(f"speech-to-text round trip failed: {e}")


def check_llm():
    print("LLM (optional — makes answers more natural)")
    if not llm.available():
        return print("  – not configured (LLM_PROVIDER=none). The app uses its rule-based answers.")
    reply = llm.chat("Reply with the single word OK.", [{"role": "user", "content": "ping"}], max_tokens=5)
    ok(f"{config.llm_provider()} answered: {reply!r}") if reply else bad(
        "LLM call failed", "Check LLM_API_KEY, LLM_MODEL and LLM_BASE_URL in .env.")


def main():
    print(f"Checking services for {config.app_name()} …\n")
    check_at()
    print()
    check_sunbird()
    print()
    check_llm()
    print(f"\nPUBLIC_BASE_URL={config.public_base_url() or '(empty — needed for Voice callbacks)'}")


if __name__ == "__main__":
    main()
