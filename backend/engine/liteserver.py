"""Zero-dependency demo server (Python standard library only).

Plan B for demo day: if Django or pip ever fails, this serves the same API,
USSD/SMS/Voice callbacks and the PWA frontend, with data in memory.

    cd backend
    python -m engine.liteserver            # http://localhost:8000
    python -m engine.liteserver --port 9000

Data resets when the server restarts. Use Django for persistence and admin.
"""
import argparse
import logging
import mimetypes
import urllib.parse
from pathlib import Path
from socketserver import ThreadingMixIn
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer, make_server

from . import api, config
from .repo import MemoryRepo

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"
mimetypes.add_type("application/manifest+json", ".webmanifest")
mimetypes.add_type("application/javascript", ".js")


def serve_frontend(path):
    rel = path.lstrip("/") or "index.html"
    target = (FRONTEND / rel).resolve()
    if not str(target).startswith(str(FRONTEND.resolve())) or not target.is_file():
        target = FRONTEND / "index.html"  # SPA fallback
    ctype = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
    headers = [("Content-Type", ctype)]
    if target.name in ("sw.js", "index.html"):
        headers.append(("Cache-Control", "no-cache"))
    if target.name == "sw.js":
        headers.append(("Service-Worker-Allowed", "/"))
    return "200 OK", headers, target.read_bytes()


def make_app(repo):
    def app(environ, start_response):
        method = environ["REQUEST_METHOD"]
        path = environ.get("PATH_INFO", "/")
        query = {k: v[0] for k, v in urllib.parse.parse_qs(environ.get("QUERY_STRING", "")).items()}
        if path.startswith("/api/") or path.startswith("/at/"):
            length = int(environ.get("CONTENT_LENGTH") or 0)
            body = environ["wsgi.input"].read(length) if length else b""
            headers = {k[5:].replace("_", "-"): v for k, v in environ.items() if k.startswith("HTTP_")}
            status, ctype, text = api.handle(repo, method, path, query, body, environ.get("CONTENT_TYPE", ""), headers)
            data = text.encode("utf-8") if isinstance(text, str) else text
            start_response(f"{status} {'OK' if status < 400 else 'Error'}",
                           [("Content-Type", ctype), ("Content-Length", str(len(data)))])
            return [data]
        status, headers, data = serve_frontend(path)
        start_response(status, headers + [("Content-Length", str(len(data)))])
        return [data]
    return app


class ThreadingWSGIServer(ThreadingMixIn, WSGIServer):
    daemon_threads = True


class QuietHandler(WSGIRequestHandler):
    def log_message(self, fmt, *args):
        logging.getLogger("liteserver").info(fmt, *args)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    repo = MemoryRepo()
    httpd = make_server(args.host, args.port, make_app(repo), server_class=ThreadingWSGIServer,
                        handler_class=QuietHandler)
    print(f"{config.app_name()} lite server on http://localhost:{args.port}  (data in memory)")
    print(f"  USSD callback:  {config.public_base_url() or 'http://<public-url>'}/at/ussd")
    print(f"  SMS callback:   {config.public_base_url() or 'http://<public-url>'}/at/sms")
    print(f"  Voice callback: {config.public_base_url() or 'http://<public-url>'}/at/voice")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
