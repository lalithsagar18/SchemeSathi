"""Writes docs/fact-check.csv: every amount and rule the site shows, beside its official source,
for a person to check. Run again after catalog.json changes: python tools/fact_check.py"""

import csv
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend import catalog  # noqa: E402
from backend.rules import evaluate  # noqa: E402

OUT = ROOT / "docs" / "fact-check.csv"


def english():
    """The page's own English texts, so the list says what the site says."""
    script = ("global.window={};require(process.argv[1]);"
              "process.stdout.write(JSON.stringify(window.SS.strings.en))")
    return json.loads(subprocess.run(["node", "-e", script, str(ROOT / "frontend" / "js" / "i18n.js")],
                                     capture_output=True, check=True, encoding="utf-8").stdout)


def in_words(check, text):
    line = text.get("rule_" + (check.get("words") or check["id"]), check["id"])
    for name in ("min", "max", "acres", "wife", "single"):
        line = line.replace("{%s}" % name, str(check.get(name, "")))
    return line


def main():
    text = english()
    data = catalog.load()
    rules = {r["id"]: r["checks"] for r in evaluate(data["schemes"], {})["results"]}
    with OUT.open("w", encoding="utf-8-sig", newline="") as sheet:  # the mark makes Excel read ₹ rightly
        rows = csv.writer(sheet)
        rows.writerow(["Scheme", "Amount on the card", "What the site says you get", "Rules the site applies",
                       "Note on the card", "Official source", "Read on", "Correct? (yes/no)", "What is wrong",
                       "Checked by", "Checked on"])
        for scheme in data["schemes"]:
            rows.writerow([
                scheme["name"]["en"],
                " ".join(part["en"] for part in scheme["stub"]),
                "\n".join(scheme["benefit"]["en"]),
                "\n".join(in_words(check, text) for check in rules[scheme["id"]]),
                scheme["note"]["en"],
                scheme["sourceUrl"],
                scheme.get("lastChecked") or "not individually checked",
                "", "", "", "",
            ])
    print(f"{len(data['schemes'])} schemes written to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
