"""Optional LLM layer. Every function returns None when no LLM is configured or
the call fails, and callers fall back to the rule-based engine. The demo never
breaks because an API is down.

Supported providers (LLM_PROVIDER):
  openai    — any OpenAI-compatible Chat Completions API. Set LLM_BASE_URL for
              Groq (https://api.groq.com/openai/v1), Gemini
              (https://generativelanguage.googleapis.com/v1beta/openai),
              OpenRouter, etc.
  anthropic — Anthropic Messages API.
"""
import json
import logging
import re

from . import config
from .util import http_json

log = logging.getLogger(__name__)

DEFAULT_MODELS = {"openai": "gpt-4o-mini", "anthropic": "claude-haiku-4-5"}


def available():
    return config.llm_provider() in ("openai", "anthropic") and bool(config.llm_api_key())


def chat(system, messages, max_tokens=500, temperature=0.3, timeout=25):
    """messages: [{"role": "user"|"assistant", "content": str}]. Returns text or None."""
    if not available():
        return None
    provider = config.llm_provider()
    model = config.llm_model() or DEFAULT_MODELS[provider]
    try:
        if provider == "anthropic":
            data = http_json("POST", "https://api.anthropic.com/v1/messages", timeout=timeout,
                             headers={"x-api-key": config.llm_api_key(), "anthropic-version": "2023-06-01"},
                             json_body={"model": model, "max_tokens": max_tokens, "temperature": temperature,
                                        "system": system, "messages": messages})
            return "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text").strip()
        data = http_json("POST", config.llm_base_url() + "/chat/completions", timeout=timeout,
                         headers={"Authorization": "Bearer " + config.llm_api_key()},
                         json_body={"model": model, "max_tokens": max_tokens, "temperature": temperature,
                                    "messages": [{"role": "system", "content": system}] + messages})
        return (data["choices"][0]["message"]["content"] or "").strip()
    except Exception as exc:  # network, auth, quota, bad JSON…
        log.warning("LLM call failed: %s", exc)
        return None


def chat_json(system, user, max_tokens=400):
    """Ask for a JSON object; tolerate code fences. Returns dict or None."""
    text = chat(system + "\nRespond with a single JSON object only.", [{"role": "user", "content": user}],
                max_tokens=max_tokens, temperature=0)
    if not text:
        return None
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        return None
    try:
        return json.loads(match.group(0))
    except ValueError:
        return None
