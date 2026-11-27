"""Runtime configuration, read from environment variables at call time.

Nothing here is a secret default. Copy `.env.example` to `.env` and fill it in.
"""
import os
from pathlib import Path


def _load_dotenv():
    """Load a .env file if python-dotenv is installed (optional)."""
    try:
        from dotenv import load_dotenv  # type: ignore
    except ImportError:
        return
    for candidate in (Path.cwd() / ".env", Path(__file__).resolve().parents[2] / ".env",
                      Path(__file__).resolve().parents[1] / ".env"):
        if candidate.exists():
            load_dotenv(candidate)
            break


_load_dotenv()


def get(name, default=""):
    return os.environ.get(name, default)


def flag(name, default=False):
    v = os.environ.get(name)
    if v is None:
        return default
    return v.strip().lower() in ("1", "true", "yes", "on")


def app_name():
    # White-label: each Marketplace customer can rename their instance.
    return get("APP_NAME", "Echo Trail")


def at_username():
    return get("AT_USERNAME", "sandbox")


def at_api_key():
    return get("AT_API_KEY")


def at_sender_id():
    return get("AT_SENDER_ID")  # optional short code / alphanumeric sender


def at_is_sandbox():
    return at_username() == "sandbox"


def public_base_url():
    """Public URL of this server (ngrok or deployed). Used for voice callbacks."""
    return get("PUBLIC_BASE_URL", "").rstrip("/")


def sunbird_token():  # does not expire (docs.sunbird.ai/authentication)
    return get("SUNBIRD_TOKEN")


def llm_provider():
    # "openai" = any OpenAI-compatible API (OpenAI, Groq, Gemini's OpenAI endpoint, OpenRouter)
    # "anthropic" = Anthropic Messages API
    # "none" = rule-based only (works fully offline)
    return get("LLM_PROVIDER", "none").lower()


def llm_api_key():
    return get("LLM_API_KEY")


def llm_model():
    return get("LLM_MODEL")


def llm_base_url():
    return get("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")


def demo_provider_phone():
    return get("DEMO_PROVIDER_PHONE", "+256700000000")


def safety_admin_phone():
    return get("SAFETY_ADMIN_PHONE", "")


def helpline():
    """Fallback enquiries line when a destination has no confirmed site-manager number."""
    phone = get("HELPLINE_PHONE")
    return {"name": get("HELPLINE_NAME", f"{app_name()} helpline"), "phone": phone} if phone else None


def default_lang():
    return get("DEFAULT_LANG", "en")
