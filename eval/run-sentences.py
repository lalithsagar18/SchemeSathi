"""Tests what the site picks up from a sentence, against sentences.json.

    npm run eval:sentences        (the same as: python eval/run-sentences.py)

Each sentence goes through the built-in patterns (backend/understand.py); the optional Claude
step is not tested. A field is right when it matches what is expected, which includes picking
up nothing when the sentence does not say. Only sentences marked "verified": true count in the
final numbers. Writes eval/SENTENCES.md.
"""

import json
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.dont_write_bytecode = True

from backend import catalog  # noqa: E402
from backend.understand import understand  # noqa: E402

FIELDS = ("occupation", "age", "state", "gender")
LANGUAGES = {"en": "English", "hi": "Hindi", "te": "Telugu"}


def run(sentence, states):
    found = understand(sentence["text"], states)
    return {**sentence, "found": {field: found.get(field) for field in FIELDS}}


def cell(rows, field):
    right = sum(row["found"][field] == row["expected"][field] for row in rows)
    return f"{right}/{len(rows)} ({100 * right / len(rows):.0f}%)" if rows else "n/a"


def table(rows, stated_only=False):
    """Right answers for each field and language; stated_only skips sentences that do not say it."""
    lines = ["| Field | " + " | ".join(LANGUAGES.values()) + " | All |", "|---|" + "--:|" * (len(LANGUAGES) + 1)]
    for field in FIELDS:
        asked = [row for row in rows if not stated_only or row["expected"][field] is not None]
        groups = [[row for row in asked if row["lang"] == code] for code in LANGUAGES] + [asked]
        lines.append(f"| {field} | " + " | ".join(cell(group, field) for group in groups) + " |")
    return lines


def shown(value):
    return "nothing" if value is None else value


def mistakes(rows):
    lines = []
    for row in rows:
        wrong = [f"{field}: expected {shown(row['expected'][field])}, got {shown(row['found'][field])}"
                 for field in FIELDS if row["found"][field] != row["expected"][field]]
        if wrong:
            lines.append(f"- {row['id']} ({LANGUAGES[row['lang']]}) “{row['text']}”: {'; '.join(wrong)}")
    return lines or ["None."]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    states = catalog.load()["states"]
    sentences = json.loads((HERE / "sentences.json").read_text(encoding="utf-8"))["sentences"]
    rows = [run(sentence, states) for sentence in sentences]
    verified = [row for row in rows if row["verified"] is True]

    head = f"Verified: {len(verified)} of {len(rows)} sentences."
    final = table(verified) if verified else ["No sentence is verified yet, so there are no final numbers."]
    report = [
        "# Sentence reading test",
        "",
        f"Made by `npm run eval:sentences` on {date.today():%d %B %Y}. It is overwritten each run.",
        "",
        f"**{head}** Only verified sentences count in the final numbers.",
        "",
        "## Final numbers (verified sentences)",
        "",
        *final,
        "",
        "## Draft numbers (all sentences, verified or not)",
        "",
        "For finding mistakes. Do not quote them. The patterns have been adjusted to these sentences'",
        "earlier misses, so new sentences will be read less well than this.",
        "",
        *table(rows),
        "",
        "Only the sentences that state the field:",
        "",
        *table(rows, stated_only=True),
        "",
        "## Mistakes",
        "",
        *mistakes(rows),
        "",
    ]
    (HERE / "SENTENCES.md").write_text("\n".join(report), encoding="utf-8", newline="\n")

    print(head)
    if verified:
        print("Final numbers (verified only):", *table(verified), sep="\n")
    else:
        print("Final numbers (verified only): none yet")
    print("Draft, all sentences (do not quote):", *table(rows), sep="\n")
    print("Report written to eval/SENTENCES.md")


if __name__ == "__main__":
    main()
