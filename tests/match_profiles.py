"""Sends sample profiles to /api/match and counts how many get the schemes they should.

    python tests/match_profiles.py profiles.json
    python tests/match_profiles.py profiles.json --url https://scheme-sathi-ashen-tau.vercel.app

Without --url it starts the app on this computer for the length of the run. The file is a list,
or {"profiles": [...]}, of entries like this; "id" and "about" are optional:

    {"id": "p001", "about": "Telangana farmer of 35 with 2 acres",
     "profile": {"occupation": "farmer", "state": "TS", "age": 35, "land_owned": true, "land_acres": 2},
     "expected": ["rythu-bharosa", "kcc"]}

A profile uses the API's field names; the names in eval/personas.json work too. "expected" is every
scheme the site should show as likely to qualify, including those under "Also available".

It is not part of `python -m unittest`: it measures, and does not pass or fail.
"""

import argparse
import json
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from socketserver import ThreadingMixIn
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer, make_server

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.dont_write_bytecode = True

# Names used in eval/personas.json for two of the API's fields.
NAMES = {"income_tax": "pays_tax", "bpl_card": "bpl"}
STATUS_WORDS = {"check": "shown as needs one more check", "not": "shown as not eligible",
                "eligible": "shown as likely"}


def read_profiles(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise SystemExit(f"There is no file called {path}") from None
    except ValueError as error:
        raise SystemExit(f"{path} is not JSON: {error}") from None
    if isinstance(data, dict):
        data = data.get("profiles") or data.get("personas")
    if not isinstance(data, list) or not data:
        raise SystemExit(f'{path} needs a list of entries, or {{"profiles": [...]}}')
    entries = []
    for number, entry in enumerate(data, 1):
        facts = entry.get("profile", entry.get("input")) if isinstance(entry, dict) else None
        expected = entry.get("expected", entry.get("expectedSchemes")) if isinstance(entry, dict) else None
        if not isinstance(facts, dict) or not isinstance(expected, list):
            raise SystemExit(f'Entry {number} needs "profile" (an object) and "expected" (a list of scheme ids)')
        entries.append({"id": str(entry.get("id", number)), "about": str(entry.get("about", "")),
                        "profile": profile_of(facts), "expected": set(expected)})
    return entries


def profile_of(facts):
    """The API's profile from a file's facts. Empty answers are left out, as are facts no rule reads."""
    profile = {NAMES.get(key, key): value for key, value in facts.items()
               if value is not None and key not in ("area", "land_ownership")}
    ownership = facts.get("land_ownership")  # "own", "rented" or "none"
    if ownership:
        profile["land_owned"] = ownership == "own"
        if ownership == "none":
            profile["land_acres"] = 0
    return profile


class Quiet(WSGIRequestHandler):
    def log_message(self, *args):
        pass


class Server(ThreadingMixIn, WSGIServer):
    daemon_threads = True


def start_here():
    """Runs the app on a free port of this computer and returns its address."""
    from backend.web import app

    server = make_server("127.0.0.1", 0, app, server_class=Server, handler_class=Quiet)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_port}"


def call(address, body=None, who=""):
    """One request. Waits and tries again when the server says there have been too many."""
    data = None if body is None else json.dumps(body).encode("utf-8")
    request = urllib.request.Request(address, data=data, headers={"Content-Type": "application/json"})
    while True:
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            if error.code != 429:
                said = error.read().decode("utf-8", "replace")[:200]
                raise SystemExit(f"{who}{address} answered {error.code}: {said}") from None
            wait = int(error.headers.get("Retry-After") or 60)
            print(f"Too many requests; waiting {wait} seconds", file=sys.stderr)
            time.sleep(wait)
        except urllib.error.URLError as error:
            raise SystemExit(f"Could not reach {address}: {error.reason}") from None


def compare(entry, answer):
    """The entry with what was missing and what was not expected."""
    statuses = {result["id"]: result["status"] for result in answer["results"]}
    shown = {scheme for scheme, status in statuses.items() if status == "eligible"}
    return {**entry, "shown": shown, "statuses": statuses,
            "missing": sorted(entry["expected"] - shown), "extra": sorted(shown - entry["expected"])}


def percent(part, whole):
    return "n/a" if not whole else f"{100 * part / whole:.1f}%"


def report(rows, source, address):
    exact = [row for row in rows if not row["missing"] and not row["extra"]]
    expected = sum(len(row["expected"]) for row in rows)
    shown = sum(len(row["shown"]) for row in rows)
    right = sum(len(row["expected"] & row["shown"]) for row in rows)
    lines = [f"{len(rows)} profiles from {source}, asked at {address}/api/match",
             f"Exactly the expected schemes: {len(exact)} of {len(rows)}",
             f"Expected schemes that were shown: {right} of {expected} ({percent(right, expected)})",
             f"Shown schemes that were expected: {right} of {shown} ({percent(right, shown)})"]
    misses = [row for row in rows if row not in exact]
    if not misses:
        return [*lines, "", "No misses."]
    lines += ["", f"Misses ({len(misses)}):"]
    for row in misses:
        lines.append(f"  {row['id']}  {row['about']}".rstrip())
        for scheme in row["missing"]:
            lines.append(f"      missing: {scheme} ({STATUS_WORDS[row['statuses'][scheme]]})")
        for scheme in row["extra"]:
            lines.append(f"      not expected: {scheme}")
    return lines


def main():
    parser = argparse.ArgumentParser(description="Count how many sample profiles get the schemes they should.")
    parser.add_argument("file", help="the JSON file of profiles")
    parser.add_argument("--url", help="a running site, such as https://scheme-sathi-ashen-tau.vercel.app")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    entries = read_profiles(args.file)
    address = args.url.rstrip("/") if args.url else start_here()
    known = {scheme["id"] for scheme in call(f"{address}/api/schemes")["schemes"]}
    for entry in entries:
        unknown = entry["expected"] - known
        if unknown:
            raise SystemExit(f"{entry['id']}: there is no scheme called {', '.join(sorted(unknown))}")

    rows = [compare(entry, call(f"{address}/api/match", {"profile": entry["profile"], "skipped": []}, f"{entry['id']}: "))
            for entry in entries]
    print("\n".join(report(rows, Path(args.file).name, address)))


if __name__ == "__main__":
    main()
