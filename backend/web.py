"""The web app: a small JSON API, plus the frontend's files when run on your own computer.

    GET  /api/health    is the server up, and how does it read sentences
    GET  /api/schemes   schemes, documents and states, in all six languages, and each scheme's conditions
    POST /api/ask       {text, profile, pending, skipped} -> {profile, results, question, need?, unlisted?}
    POST /api/match     {profile, skipped}                -> {profile, results, question}

One address may call /api/ask and /api/match 120 times a minute in all, then gets 429.

It is a plain WSGI app with no framework. Nothing a person says is stored or logged.
"""

import json
import logging
import threading
import time
import traceback
from collections import deque
from functools import lru_cache
from pathlib import Path

from . import ai, catalog
from .rules import FIELDS, clean, evaluate
from .understand import need, understand, unlisted_work

MAX_BODY = 8 * 1024
MAX_TEXT = 1000
LIMITED = ("/api/ask", "/api/match")
LIMIT, WINDOW = 120, 60.0  # requests, seconds

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"
TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".json": "application/json",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
    ".woff2": "font/woff2",
    ".mp3": "audio/mpeg",
    ".txt": "text/plain; charset=utf-8",
    ".xml": "application/xml",
    ".webmanifest": "application/manifest+json",
}
STATUS = {
    200: "200 OK",
    400: "400 Bad Request",
    404: "404 Not Found",
    405: "405 Method Not Allowed",
    413: "413 Content Too Large",
    429: "429 Too Many Requests",
    500: "500 Internal Server Error",
}

log = logging.getLogger(__name__)

# Address -> times of its requests in the last minute. Held in memory only: never written or logged.
# On the live site each running copy of the function keeps its own count.
_recent = {}
_lock = threading.Lock()
_swept = 0.0


def _client(environ):
    """The caller's address. The live site's host puts it in x-real-ip, which a visitor cannot fake there."""
    forwarded = environ.get("HTTP_X_REAL_IP") or environ.get("HTTP_X_FORWARDED_FOR", "").split(",")[0]
    return forwarded.strip() or environ.get("REMOTE_ADDR", "")


def _over_limit(address):
    """True if this address has already made its requests for this minute. Refused ones do not count."""
    global _swept
    now = time.monotonic()
    with _lock:
        if now - _swept >= WINDOW:  # once a minute, forget the addresses that have gone quiet
            for quiet in [key for key, times in _recent.items() if now - times[-1] >= WINDOW]:
                del _recent[quiet]
            _swept = now
        times = _recent.setdefault(address, deque())
        while times and now - times[0] >= WINDOW:
            times.popleft()
        if len(times) >= LIMIT:
            return True
        times.append(now)
        return False


class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


@lru_cache(maxsize=None)
def security_headers():
    """The headers vercel.json adds on the live site, so a run on your computer behaves the same."""
    try:
        with (ROOT / "vercel.json").open(encoding="utf-8") as file:
            rules = json.load(file)["headers"]
    except FileNotFoundError:  # not shipped with the live function, where Vercel adds the headers
        return {}
    return {h["key"]: h["value"] for rule in rules if rule["source"] == "/(.*)" for h in rule["headers"]}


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
    wanted = need(text)
    if wanted:  # "I need a loan": the page shows those schemes first
        response["need"] = wanted
    response["understood"] = bool(found) or bool(wanted)  # so the page can say when the words told it nothing
    if "occupation" not in found and unlisted_work(text):
        response["unlisted"] = "occupation"  # heard, but none of the options fits it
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


@lru_cache(maxsize=None)
def _conditions():
    """{scheme id: what it asks for}, as the rules put it to someone who has said nothing. The scheme
    pages show these as "Who can get this", without a second request."""
    return {r["id"]: r["checks"] for r in evaluate(catalog.load()["schemes"], {})["results"]}


def _schemes(_):
    data = catalog.load()
    # The page needs each state's name. The town lists are only for reading sentences.
    states = [{key: value for key, value in state.items() if key != "cities"} for state in data["states"]]
    return {**data, "states": states, "conditions": _conditions()}


ROUTES = {
    "/api/health": ("GET", _health),
    "/api/schemes": ("GET", _schemes),
    "/api/ask": ("POST", _ask),
    "/api/match": ("POST", _match),
}


def _api(method, path, environ):
    path = path.rstrip("/")
    route = ROUTES.get(path)
    if not route:
        raise ApiError(404, "There is no such endpoint")
    if path in LIMITED and _over_limit(_client(environ)):
        raise ApiError(429, "Too many requests. Please wait a minute.")
    allowed, handler = route
    if method != allowed and not (method == "HEAD" and allowed == "GET"):
        raise ApiError(405, f"Use {allowed}")
    return handler(_read_json(environ) if allowed == "POST" else None)


def _file(method, path):
    if method not in ("GET", "HEAD"):
        raise ApiError(405, "Use GET")
    try:
        target = (FRONTEND / (path.lstrip("/") or "index.html")).resolve()
        if target.is_dir():  # "/schemes/" is its index page, as on the live site
            target = target / "index.html"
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
        status = error.status
        if status == 404 and not is_api:  # the site's own page, as Vercel serves it on the live site
            kind, body = TYPES[".html"], (FRONTEND / "404.html").read_bytes()
        else:
            kind, body = "application/json", json.dumps({"error": str(error)}).encode("utf-8")
    except Exception as error:
        # Where it failed and what kind of error, never its message: that could quote the request.
        where = " ".join(f"{Path(f.filename).name}:{f.lineno}" for f in traceback.extract_tb(error.__traceback__))
        log.error("Could not answer %s %s: %s at %s", method, path, type(error).__name__, where)
        status, kind = 500, "application/json"
        body = b'{"error": "Something went wrong on the server"}'

    if path.rstrip("/") == "/api/schemes" and status == 200:
        cache = "public, max-age=300"
    else:
        cache = "no-store" if is_api else "no-cache"
    headers = {
        "Content-Type": kind,
        "Content-Length": str(len(body)),
        "Cache-Control": cache,
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        **security_headers(),
    }
    if status == 429:
        headers["Retry-After"] = str(int(WINDOW))
    start_response(STATUS[status], list(headers.items()))
    return [b""] if method == "HEAD" else [body]
