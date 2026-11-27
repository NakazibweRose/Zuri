"""Small helpers: text normalisation, phone numbers, distance, HTTP (stdlib only)."""
import json
import math
import re
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import uuid


# --------------------------------------------------------------------------- text
def normalize(text):
    """Lowercase, fold accents (ä->a, ß->ss), collapse whitespace. Keeps CJK."""
    if not text:
        return ""
    t = text.lower().replace("ß", "ss")
    t = unicodedata.normalize("NFKD", t)
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"[^\w\s一-鿿'-]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def has_cjk(text):
    return bool(re.search(r"[一-鿿]", text or ""))


def contains_term(norm_text, term):
    """Word-start match for Latin scripts, substring match for Chinese."""
    term = normalize(term)
    if not term:
        return False
    if has_cjk(term):
        return term in norm_text
    # allow simple plural/inflection endings (s, es, en, e, n) but not longer words
    pattern = r"(?<!\w)" + re.escape(term) + r"(?:s|es|en|e|n)?(?!\w)"
    return re.search(pattern, norm_text) is not None


def truncate(text, limit):
    text = text or ""
    return text if len(text) <= limit else text[: max(0, limit - 1)].rstrip() + "…"


# -------------------------------------------------------------------------- phone
def normalize_phone(phone):
    """Normalise Ugandan/East African numbers to +2567XXXXXXXX style."""
    if not phone:
        return ""
    p = re.sub(r"[^\d+]", "", str(phone))
    if p.startswith("00"):
        p = "+" + p[2:]
    if p.startswith("0") and len(p) == 10:
        p = "+256" + p[1:]
    if p.startswith("256"):
        p = "+" + p
    if not p.startswith("+") and len(p) == 9:
        p = "+256" + p
    return p


def same_phone(a, b):
    return bool(a) and normalize_phone(a) == normalize_phone(b)


# ---------------------------------------------------------------------------- geo
def haversine_km(lat1, lng1, lat2, lng2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


# --------------------------------------------------------------------------- http
class HttpError(Exception):
    def __init__(self, status, body):
        super().__init__(f"HTTP {status}: {body[:300]}")
        self.status = status
        self.body = body


def http_request(method, url, *, headers=None, json_body=None, form=None, data=None, timeout=25):
    """Tiny urllib wrapper so the engine has no third-party dependencies.

    Returns (status, body_bytes, response_headers). Raises HttpError on >= 400.
    """
    headers = dict(headers or {})
    body = data
    if json_body is not None:
        body = json.dumps(json_body).encode("utf-8")
        headers.setdefault("Content-Type", "application/json")
    elif form is not None:
        body = urllib.parse.urlencode(form).encode("utf-8")
        headers.setdefault("Content-Type", "application/x-www-form-urlencoded")
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read(), dict(resp.headers)
    except urllib.error.HTTPError as e:
        raise HttpError(e.code, e.read().decode("utf-8", "replace")) from None


def http_json(method, url, **kwargs):
    status, body, _ = http_request(method, url, **kwargs)
    return json.loads(body.decode("utf-8") or "null")


def encode_multipart(fields, files):
    """Build a multipart/form-data body.

    fields: {name: value}; files: {name: (filename, bytes, content_type)}
    Returns (body_bytes, content_type_header).
    """
    boundary = "----echotrail" + uuid.uuid4().hex
    lines = []
    for name, value in (fields or {}).items():
        lines.append(f"--{boundary}\r\n".encode())
        lines.append(f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode())
        lines.append(str(value).encode("utf-8") + b"\r\n")
    for name, (filename, content, ctype) in (files or {}).items():
        lines.append(f"--{boundary}\r\n".encode())
        lines.append(f'Content-Disposition: form-data; name="{name}"; filename="{filename}"\r\n'.encode())
        lines.append(f"Content-Type: {ctype or 'application/octet-stream'}\r\n\r\n".encode())
        lines.append(content + b"\r\n")
    lines.append(f"--{boundary}--\r\n".encode())
    return b"".join(lines), f"multipart/form-data; boundary={boundary}"
