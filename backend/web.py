"""The web app: a small JSON API, plus the frontend's files when run on your own computer.

    GET  /api/health    is the server up, and how does it read sentences
    GET  /api/schemes   schemes, documents and states, in all three languages
    POST /api/ask       {text, profile, pending, skipped} -> {profile, results, question}
    POST /api/match     {profile, skipped}                -> {profile, results, question}

It is a plain WSGI app with no framework. Nothing a person says is stored or logged.
"""

import json
import logging
from pathlib import Path

from . import ai, catalog
from .rules import FIELDS, clean, evaluate
from .understand import understand

MAX_BODY = 8 * 1024
MAX_TEXT = 1000

FRONTEND = Path(__file__).resolve().parent.parent / "frontend"
TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".json": "application/json",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
}
STATUS = {
    200: "200 OK",
    400: "400 Bad Request",
    404: "404 Not Found",
    405: "405 Method Not Allowed",
    413: "413 Content Too Large",
    500: "500 Internal Server Error",
}

log = logging.getLogger(__name__)


class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def _read_json(environ):
    try:
        length = int(environ.get("CONTENT_LENGTH") or 0)
    except ValueError:
        raise ApiError(400, "Content-Length is not a number") from None
    if length > MAX_BODY:
        raise ApiError(413, "The request is too large")
    try:
        body = json.loads(environ["wsgi.input"].read(max(length, 0)).decode("utf-8"))
    except (ValueError, RecursionError):
        raise ApiError(400, "The request body must be JSON") from None
    if not isinstance(body, dict):
        raise ApiError(400, "The request body must be a JSON object")
    return body


def _profile(body):
    given = body.get("profile") or {}
    if not isinstance(given, dict):
        raise ApiError(400, "profile must be an object")
    states = catalog.state_ids()
    try:
        return {f: clean(f, given[f], states) for f in FIELDS if given.get(f) is not None}
    except ValueError as error:
        raise ApiError(400, str(error)) from None


def _skipped(body):
    skipped = body.get("skipped") or []
    if not isinstance(skipped, list) or any(field not in FIELDS for field in skipped):
        raise ApiError(400, "skipped must be a list of profile fields")
    return skipped


def _ask(body):
    text = body.get("text")
    pending = body.get("pending")
    if not isinstance(text, str) or not text.strip() or len(text) > MAX_TEXT:
        raise ApiError(400, f"text must be 1 to {MAX_TEXT} characters")
    if pending is not None and pending not in FIELDS:
        raise ApiError(400, "pending must be a profile field or null")
    profile, skipped = _profile(body), _skipped(body)
    data = catalog.load()
    states = data["states"]

    found = understand(text, states, pending)
    source = "rules"
    # A short answer the patterns already understood is not worth a model call.
    settled = pending in found and len(text.split()) <= 4
    if ai.enabled() and not settled:
        answer = ai.understand(text, states, pending)
        if answer is not None:
            found, source = answer, "claude"

    response = evaluate(data["schemes"], {**profile, **found}, skipped)
    response["understood_by"] = source
    return response


def _match(body):
    return evaluate(catalog.load()["schemes"], _profile(body), _skipped(body))


def _health(_):
    data = catalog.load()
    return {
        "ok": True,
        "understanding": "claude" if ai.enabled() else "rules",
        "schemes": len(data["schemes"]),
        "checked_on": data["checked_on"],
    }


ROUTES = {
    "/api/health": ("GET", _health),
    "/api/schemes": ("GET", lambda _: catalog.load()),
    "/api/ask": ("POST", _ask),
    "/api/match": ("POST", _match),
}


def _api(method, path, environ):
    route = ROUTES.get(path.rstrip("/"))
    if not route:
        raise ApiError(404, "There is no such endpoint")
    allowed, handler = route
    if method != allowed and not (method == "HEAD" and allowed == "GET"):
        raise ApiError(405, f"Use {allowed}")
    return handler(_read_json(environ) if allowed == "POST" else None)


def _file(method, path):
    if method not in ("GET", "HEAD"):
        raise ApiError(405, "Use GET")
    try:
        target = (FRONTEND / (path.lstrip("/") or "index.html")).resolve()
        found = target.is_relative_to(FRONTEND) and target.is_file() and target.suffix in TYPES
    except (OSError, ValueError):
        found = False
    if not found:
        raise ApiError(404, "Not found")
    return TYPES[target.suffix], target.read_bytes()


def app(environ, start_response):
    method = environ.get("REQUEST_METHOD", "GET")
    path = environ.get("PATH_INFO") or "/"
    is_api = path == "/api" or path.startswith("/api/")
    status = 200
    try:
        if is_api:
            kind = "application/json"
            body = json.dumps(_api(method, path, environ), ensure_ascii=False).encode("utf-8")
        else:
            kind, body = _file(method, path)
    except ApiError as error:
        status, kind = error.status, "application/json"
        body = json.dumps({"error": str(error)}).encode("utf-8")
    except Exception:
        log.exception("Could not answer %s %s", method, path)
        status, kind = 500, "application/json"
        body = b'{"error": "Something went wrong on the server"}'

    if path.rstrip("/") == "/api/schemes" and status == 200:
        cache = "public, max-age=300"
    else:
        cache = "no-store" if is_api else "no-cache"
    start_response(STATUS[status], [
        ("Content-Type", kind),
        ("Content-Length", str(len(body))),
        ("Cache-Control", cache),
        ("X-Content-Type-Options", "nosniff"),
        ("Referrer-Policy", "strict-origin-when-cross-origin"),
    ])
    return [b""] if method == "HEAD" else [body]
