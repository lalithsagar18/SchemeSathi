"""Eligibility. Fixed rules decide it, so an AI model never guesses who qualifies.

A profile is a dict with any of these keys:

    occupation  "farmer" | "vendor" | "artisan" | "other"
    state       two-letter code, such as "TS"
    land_acres  farm land in the person's own name
    age         years
    pays_tax    pays income tax
    bpl         family has a BPL ration card

Each check of a scheme passes, fails, or is unknown until the person says more.
"""

import math

FIELDS = ("occupation", "state", "land_acres", "age", "pays_tax", "bpl")
OCCUPATIONS = ("farmer", "vendor", "artisan", "other")

TWO_HECTARES_IN_ACRES = 4.95
QUESTION_ORDER = FIELDS

# rule id -> (the detail it needs, the test once that detail is known)
RULES = {
    "farmer": ("occupation", lambda p: p["occupation"] == "farmer"),
    "vendor": ("occupation", lambda p: p["occupation"] == "vendor"),
    "artisan": ("occupation", lambda p: p["occupation"] == "artisan"),
    "business": ("occupation", lambda p: p["occupation"] in ("vendor", "artisan")),
    "owns_land": ("land_acres", lambda p: p["land_acres"] > 0),
    "small_land": ("land_acres", lambda p: p["land_acres"] <= TWO_HECTARES_IN_ACRES),
    "state_ts": ("state", lambda p: p["state"] == "TS"),
    "state_ap": ("state", lambda p: p["state"] == "AP"),
    "age_18_plus": ("age", lambda p: p["age"] >= 18),
    "age_18_40": ("age", lambda p: 18 <= p["age"] <= 40),
    "age_18_50": ("age", lambda p: 18 <= p["age"] <= 50),
    "age_18_70": ("age", lambda p: 18 <= p["age"] <= 70),
    "age_60": ("age", lambda p: p["age"] >= 60),
    "no_tax": ("pays_tax", lambda p: p["pays_tax"] is False),
    "bpl": ("bpl", lambda p: p["bpl"] is True),
}


def clean(field, value, states):
    """The value in its normal form, or ValueError if it is not a possible answer."""
    number = isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    if field == "occupation" and value in OCCUPATIONS:
        return value
    if field == "state" and isinstance(value, str) and value in states:
        return value
    if field == "land_acres" and number and 0 <= value <= 100_000:
        return value
    if field == "age" and number and value == int(value) and 1 <= value <= 120:
        return int(value)
    if field in ("pays_tax", "bpl") and isinstance(value, bool):
        return value
    raise ValueError(f"{field} has a value that cannot be used")


def _check(scheme, profile):
    checks = []
    for rule_id in scheme["rules"]:
        if rule_id == "age_70_or_listed":
            age = profile.get("age")
            if age is not None and age >= 70:
                checks.append({"id": "age_70", "state": "pass", "field": "age"})
            else:
                # Under 70 it depends on a government list that we cannot see.
                checks.append({"id": "secc", "state": "unknown", "field": "age" if age is None else None})
            continue
        field, test = RULES[rule_id]
        if profile.get(field) is None:
            state = "unknown"
        else:
            state = "pass" if test(profile) else "fail"
        checks.append({"id": rule_id, "state": state, "field": field})
    return checks


def _round_half_up(number):
    return math.floor(number + 0.5)


def _value(money, profile):
    """What the scheme is worth to this person: yearly cash, a loan limit or a cover."""
    amount = money.get("amount")
    if "per" in money:
        units = profile.get(money["per"])
        amount = None if units is None else _round_half_up(money["amount"] * units)
    if "byAge" in money:
        age = profile.get("age")
        amount = next((value for start, value in money["byAge"] if age is not None and age >= start), None)
    return {"kind": money["kind"], "amount": amount}


def evaluate(schemes, profile, skipped=()):
    """Every scheme with its status, and the detail worth asking about next."""
    results = []
    for scheme in schemes:
        checks = _check(scheme, profile)
        states = {check["state"] for check in checks}
        status = "not" if "fail" in states else "check" if "unknown" in states else "eligible"
        results.append({
            "id": scheme["id"],
            "status": status,
            "checks": checks,
            "value": _value(scheme["money"], profile),
        })
    order = {"eligible": 0, "check": 1, "not": 2}
    results.sort(key=lambda result: order[result["status"]])

    # A scheme that depends on a skipped answer cannot be confirmed, so do not
    # keep asking questions on its behalf.
    wanted = set()
    for result in results:
        unknown = [check for check in result["checks"] if check["state"] == "unknown"]
        if result["status"] == "check" and not any(check["field"] in skipped for check in unknown):
            wanted.update(check["field"] for check in unknown if check["field"])

    # Someone aged 60 or more is most likely asking about a pension, so ask that first.
    age = profile.get("age")
    priority = ("bpl", *QUESTION_ORDER) if age is not None and age >= 60 else QUESTION_ORDER
    question = next(
        (field for field in priority
         if field in wanted and profile.get(field) is None and field not in skipped),
        None,
    )
    return {"profile": profile, "results": results, "question": question}
