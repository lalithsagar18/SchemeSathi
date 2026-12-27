"""Tests the eligibility rules against the test personas.

    npm run eval            (the same as: python eval/run-eval.py)

Every persona in personas.json goes through the rules the site itself uses. The schemes the
site would show as likely (including "Also available") are compared with the persona's
expectedSchemes. Only personas marked "verified": true count in the final numbers; all of
them give draft numbers, which help find mistakes. Writes eval/REPORT.md.
"""

import json
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.dont_write_bytecode = True

from backend import catalog, rules  # noqa: E402

# The personas' names for two of the facts, and the rules' names for them.
NAMES = {"income_tax": "pays_tax", "bpl_card": "bpl"}


def profile_of(facts):
    """A persona's facts as the profile the rules read. The rules do not use rural or urban."""
    profile = {NAMES.get(key, key): value for key, value in facts.items()
               if value is not None and key not in ("area", "land_ownership")}
    ownership = facts.get("land_ownership")
    if ownership:
        profile["land_owned"] = ownership == "own"
        if ownership == "none":
            profile["land_acres"] = 0
    states = catalog.state_ids()
    return {field: rules.clean(field, value, states) for field, value in profile.items()}


def run(persona, schemes):
    expected = set(persona["expectedSchemes"])
    unknown = expected - {scheme["id"] for scheme in schemes}
    if unknown:
        raise SystemExit(f"{persona['id']}: there is no scheme called {', '.join(sorted(unknown))}")
    results = rules.evaluate(schemes, profile_of(persona["input"]))["results"]
    shown = {result["id"] for result in results if result["status"] == "eligible"}
    return {**persona, "expected": expected, "shown": shown, "results": {r["id"]: r for r in results}}


def percent(part, whole):
    return "n/a" if not whole else f"{100 * part / whole:.1f}%"


def counts(rows, scheme=None):
    """Right, wrongly shown and missed over these personas, for one scheme or for all."""
    only = (lambda ids: ids) if scheme is None else (lambda ids: ids & {scheme})
    return (sum(len(only(row["shown"] & row["expected"])) for row in rows),
            sum(len(only(row["shown"] - row["expected"])) for row in rows),
            sum(len(only(row["expected"] - row["shown"])) for row in rows))


def overall(rows):
    right, wrong, missed = counts(rows)
    exact = sum(row["shown"] == row["expected"] for row in rows)
    return [f"- Personas: {len(rows)}; with exactly the expected list: {exact}",
            f"- Precision: {percent(right, right + wrong)} ({right} of {right + wrong} schemes shown were expected)",
            f"- Recall: {percent(right, right + missed)} ({right} of {right + missed} expected schemes were shown)"]


def most_often_wrong(rows, schemes):
    """(scheme, wrongly shown, missed), worst first."""
    found = [(scheme["id"], *counts(rows, scheme["id"])[1:]) for scheme in schemes]
    return sorted((f for f in found if f[1] or f[2]), key=lambda f: (-(f[1] + f[2]), f[0]))


def per_scheme(rows, schemes):
    lines = ["| Scheme | Expected | Shown | Right | Wrongly shown | Missed | Precision | Recall |",
             "|---|--:|--:|--:|--:|--:|--:|--:|"]
    for scheme in schemes:
        right, wrong, missed = counts(rows, scheme["id"])
        lines.append(f"| {scheme['id']} | {right + missed} | {right + wrong} | {right} | {wrong} | {missed} "
                     f"| {percent(right, right + wrong)} | {percent(right, right + missed)} |")
    return lines


def why(result):
    """What kept a scheme out of the likely list."""
    state, words = ("fail", "ruled out by") if result["status"] == "not" else ("unknown", "needs one more check:")
    return f"{words} {', '.join(check['id'] for check in result['checks'] if check['state'] == state)}"


def mismatches(rows):
    lines = []
    for row in rows:
        if row["shown"] == row["expected"]:
            continue
        lines += ["", f"### {row['id']} ({'verified' if row['verified'] is True else 'not verified'})",
                  "", row["about"], ""]
        lines += [f"- Missed **{i}**: {why(row['results'][i])}" for i in sorted(row["expected"] - row["shown"])]
        lines += [f"- Shown but not expected: **{i}**" for i in sorted(row["shown"] - row["expected"])]
    return lines or ["", "None."]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    schemes = catalog.load()["schemes"]
    personas = json.loads((HERE / "personas.json").read_text(encoding="utf-8"))["personas"]
    rows = [run(persona, schemes) for persona in personas]
    verified = [row for row in rows if row["verified"] is True]
    basis = verified or rows
    label = "verified personas" if verified else "all personas, an unverified draft"
    wrong = most_often_wrong(basis, schemes)[:10]

    head = f"Verified: {len(verified)} of {len(rows)} personas."
    final = overall(verified) if verified else ["No persona is verified yet, so there are no final numbers."]
    report = [
        "# Eligibility test report",
        "",
        f"Made by `npm run eval` on {date.today():%d %B %Y}. It is overwritten each run.",
        "",
        f"**{head}** Only verified personas count in the final numbers.",
        "",
        "## Final numbers (verified personas)",
        "",
        *final,
        "",
        "## Draft numbers (all personas, verified or not)",
        "",
        "For finding mistakes. Do not quote them: unchecked expected lists may themselves be wrong.",
        "",
        *overall(rows),
        "",
        f"## Schemes most often wrong ({label})",
        "",
        "| Scheme | Wrongly shown | Missed |",
        "|---|--:|--:|",
        *[f"| {i} | {shown} | {missed} |" for i, shown, missed in wrong],
        "",
        f"## Every scheme ({label})",
        "",
        *per_scheme(basis, schemes),
        "",
        "## Mismatches",
        *mismatches(rows),
        "",
    ]
    (HERE / "REPORT.md").write_text("\n".join(report), encoding="utf-8", newline="\n")

    print(head)
    print("Final numbers (verified only):", "" if verified else "none yet")
    for line in final if verified else []:
        print(" ", line[2:])
    print("Draft, all personas (do not quote):")
    for line in overall(rows):
        print(" ", line[2:])
    print(f"Most often wrong ({label}):")
    for i, shown, missed in wrong:
        print(f"  {i}: wrongly shown {shown}, missed {missed}")
    print("Report written to eval/REPORT.md")


if __name__ == "__main__":
    main()
