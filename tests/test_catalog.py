"""Every scheme must be complete: all six languages, an official source, somewhere to go and real ids."""

import copy
import re
import unittest
from datetime import date
from urllib.parse import urlsplit

from backend import catalog
from backend.rules import RULES

LANGUAGES = ("en", "hi", "te", "kn", "ta", "ml")
# Official portals that are not on a .gov.in or .nic.in address.
# mudra.org.in is the Government of India's MUDRA agency.
OFFICIAL_HOSTS = {"www.jansamarth.in", "www.udyamimitra.in", "www.mudra.org.in", "maandhan.in", "pfrda.org.in"}


def is_text(value):
    return isinstance(value, str) and bool(value.strip())


def is_day(value):
    try:
        return bool(re.fullmatch(r"20\d\d-\d\d-\d\d", value)) and bool(date.fromisoformat(value))
    except (TypeError, ValueError):
        return False


def is_link(value):
    return isinstance(value, str) and value.startswith("https://") and " " not in value


def is_official(value):
    """A government page, so no blog or news site can creep in as a source or a place to apply."""
    host = (urlsplit(value).hostname or "") if is_link(value) else ""
    return host.endswith((".gov.in", ".nic.in")) or host in OFFICIAL_HOSTS


def problems(data):
    """Everything wrong or missing in a catalog, as readable lines."""
    found = []
    if not is_text(data.get("checked_on")):
        found.append("checked_on is missing")

    documents = data.get("documents") or {}
    for key, names in [*documents.items(), *((s["id"], s) for s in data.get("states") or [])]:
        found += [f"{key}: no {lang} name" for lang in LANGUAGES if not is_text(names.get(lang))]

    # Where each paper is got: a named place, on an official page that was read.
    states = {state["id"] for state in data.get("states") or []}
    places = data.get("places") or {}
    for key, place in places.items():
        found += [f"{key}: no {lang} place name" for lang in LANGUAGES if not is_text((place.get("name") or {}).get(lang))]
        if place.get("url") and not is_official(place["url"]):
            found.append(f"{key}: not an official address: {place['url']}")
    for doc, entries in (data.get("getting") or {}).items():
        if doc not in documents:
            found.append(f"getting: unknown paper {doc}")
        for code, entry in entries.items():
            if code != "IN" and code not in states:
                found.append(f"getting {doc}: unknown state {code}")
            if entry.get("at") not in places:
                found.append(f"getting {doc} {code}: unknown place {entry.get('at')}")
            if not is_official(entry.get("source")):
                found.append(f"getting {doc} {code}: no official page")

    for scheme in data.get("schemes") or []:
        where = scheme.get("id", "a scheme with no id")
        for lang in LANGUAGES:
            found += [f"{where}: no {lang} {field}" for field in ("name", "line", "note")
                      if not is_text((scheme.get(field) or {}).get(lang))]
            for field in ("benefit", "steps"):
                items = (scheme.get(field) or {}).get(lang)
                if not items or not all(map(is_text, items)):
                    found.append(f"{where}: no {lang} {field}")
            stub = scheme.get("stub") or []
            if len(stub) != 2 or not all(is_text(part.get(lang)) for part in stub):
                found.append(f"{where}: no {lang} stub")
        if not is_link(scheme.get("sourceUrl")):
            found.append(f"{where}: no source link")
        # A real day, or None for a scheme whose source was not individually checked.
        if "lastChecked" not in scheme or (scheme["lastChecked"] is not None and not is_day(scheme["lastChecked"])):
            found.append(f"{where}: lastChecked is not a date like 2026-12-27")
        note = scheme.get("payment_note")
        if note is not None:
            found += [f"{where}: no {lang} payment note" for lang in LANGUAGES if not is_text(note.get(lang))]
        if not isinstance(scheme.get("priority"), int):
            found.append(f"{where}: no priority")
        if not (is_link(scheme.get("url")) or is_text(scheme.get("helpline"))):
            found.append(f"{where}: neither a website nor a helpline")
        apply = scheme.get("apply")
        forms = (apply or {}).get("forms") or {}
        if apply is not None and not (apply.get("url") or forms.get("en")):
            found.append(f"{where}: apply needs a url, or forms with an English one")
        if scheme.get("helpline") and not is_link(scheme.get("helplineSource")):
            found.append(f"{where}: no page the number was read on")
        links = [scheme.get("sourceUrl"), scheme.get("url"), scheme.get("helplineSource"), scheme.get("statusUrl"),
                 (apply or {}).get("url"), *forms.values()]
        found += [f"{where}: not an official address: {link}" for link in links if link and not is_official(link)]
        found += [f"{where}: apply names an unknown state {code}" for code in (apply or {}).get("not_in", [])
                  if code not in states]
        found += [f"{where}: unknown paper {doc}" for doc in scheme.get("docs") or [] if doc not in documents]
        if not scheme.get("docs"):
            found.append(f"{where}: no papers listed")
        found += [f"{where}: unknown rule {rule}" for rule in scheme.get("rules") or []
                  if rule not in RULES and rule != "age_70_or_listed"]
        if not scheme.get("rules"):
            found.append(f"{where}: no rules")
    return found


class Catalog(unittest.TestCase):
    def test_every_scheme_is_complete(self):
        self.assertEqual(problems(catalog.load()), [])

    def test_gaps_are_noticed(self):
        """The check above is only worth something if it fails on a broken catalog."""
        breakages = {
            "checked_on": lambda d: d.pop("checked_on"),
            "no hi name": lambda d: d["schemes"][0]["name"].pop("hi"),
            "no te steps": lambda d: d["schemes"][0]["steps"].update(te=[]),
            "no te benefit": lambda d: d["schemes"][0].pop("benefit"),
            "no hi note": lambda d: d["schemes"][0]["note"].update(hi=" "),
            "no te line": lambda d: d["schemes"][0]["line"].pop("te"),
            "no source link": lambda d: d["schemes"][0].update(sourceUrl=None),
            "lastChecked is not a date": lambda d: d["schemes"][0].update(lastChecked="2026-13-01"),
            "no kn payment note": lambda d: d["schemes"][0].update(payment_note={lang: "x" for lang in LANGUAGES if lang != "kn"}),
            "no priority": lambda d: d["schemes"][0].pop("priority"),
            "neither a website nor a helpline": lambda d: d["schemes"][0].update(url=None, helpline=None),
            "no page the number was read on": lambda d: d["schemes"][0].pop("helplineSource"),
            "unknown paper": lambda d: d["schemes"][0]["docs"].append("passport"),
            "unknown rule": lambda d: d["schemes"][0]["rules"].append("rich"),
            "not an official address": lambda d: d["schemes"][0].update(sourceUrl="https://blog.example.com/gov.in"),
            "apply needs a url": lambda d: d["schemes"][0].update(apply={"forms": {"hi": "https://x.gov.in"}}),
            "unknown state": lambda d: d["schemes"][0]["apply"].update(not_in=["ZZ"]),
            "unknown place": lambda d: d["getting"]["aadhaar"]["IN"].update(at="nowhere"),
            "no official page": lambda d: d["getting"]["aadhaar"]["IN"].update(source="https://blog.example.com/"),
            "no ta place name": lambda d: d["places"]["meeseva"]["name"].pop("ta"),
            "getting: unknown paper": lambda d: d["getting"].update(passport={}),
        }
        for expected, break_it in breakages.items():
            with self.subTest(expected):
                data = copy.deepcopy(catalog.load())
                break_it(data)
                self.assertIn(expected, " | ".join(problems(data)))


if __name__ == "__main__":
    unittest.main()
