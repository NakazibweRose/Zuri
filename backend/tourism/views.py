import mimetypes
import urllib.parse

from django.conf import settings
from django.contrib.admin.views.decorators import staff_member_required
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt

from engine import api, config

from .repo import REPO

mimetypes.add_type("application/manifest+json", ".webmanifest")
mimetypes.add_type("application/javascript", ".js")


@csrf_exempt
def engine_view(request):
    """All /api/* and /at/* (Africa's Talking) requests go to the shared engine."""
    ctype = request.content_type or ""
    if request.method == "POST" and ctype in ("multipart/form-data", "application/x-www-form-urlencoded"):
        # Normalise form posts (AT sends urlencoded; test clients may send multipart).
        raw = urllib.parse.urlencode(request.POST.dict()).encode("utf-8")
        ctype = "application/x-www-form-urlencoded"
    else:
        raw = request.body
    status, content_type, body = api.handle(
        REPO, request.method, request.path, request.GET.dict(), raw, ctype, dict(request.headers))
    return HttpResponse(body, status=status, content_type=content_type)


def frontend_view(request, path=""):
    """Serve the PWA. Unknown paths return index.html (single-page app)."""
    root = settings.FRONTEND_DIR.resolve()
    target = (root / (path or "index.html")).resolve()
    if not str(target).startswith(str(root)) or not target.is_file():
        target = root / "index.html"
    if not target.is_file():
        raise Http404("Frontend not found — check FRONTEND_DIR")
    ctype = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
    resp = FileResponse(open(target, "rb"), content_type=ctype)
    if target.name in ("sw.js", "index.html"):
        resp["Cache-Control"] = "no-cache"
    if target.name == "sw.js":
        resp["Service-Worker-Allowed"] = "/"
    return resp


@staff_member_required
def dashboard(request):
    s = api.stats(REPO)
    return render(request, "tourism/dashboard.html", {
        "app_name": config.app_name(), "stats": s, "features": api.features(),
        "public_url": config.public_base_url() or request.build_absolute_uri("/").rstrip("/"),
    })
