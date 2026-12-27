"""Eligibility. Fixed rules decide it, so an AI model never guesses who qualifies.

A profile is a dict with any of these keys:

    occupation  "farmer" | "vendor" | "artisan" | "student" | "other"
    state       two-letter code, such as "TS"
    land_acres  farm land in the person's own name
    age         years
    pays_tax    pays income tax
    bpl         family has a BPL ration card
    gender      "woman" | "man" | "transgender"
    marital     "married" | "widowed" | "single"
    disability  has a disability certificate of 40% or more
    lpg         the home has a cooking gas connection

Each check of a scheme passes, fails, or is unknown until the person says more.
"""

import math

FIELDS = ("occupation", "state", "land_acres", "age", "pays_tax", "bpl",
          "gender", "marital", "disability", "lpg")
OCCUPATIONS = ("farmer", "vendor", "artisan", "student", "other")
GENDERS = ("woman", "man", "transgender")
MARITAL = ("married", "widowed", "single")

TWO_HECTARES_IN_ACRES = 4.95
QUESTION_ORDER = FIELDS


def _first_missing(profile, *fields):
    return next((field for field in fields if profile.get(field) is None), None)


def _card_limits(profile):
    """A ration card holder is within the limits. Anyone else may still be, and can apply."""
    if profile.get("bpl") is True:
        return "pass", None
    return "unknown", "bpl" if profile.get("bpl") is None else None


def _office_checks(_profile):
    """A limit the app does not ask about, so only the office can say."""
    return "unknown", None


def _pension_ts(profile):
    """Cheyutha: from 57, with a disability, or a widow or single woman from 18."""
    age, gender, marital = (profile.get(field) for field in ("age", "gender", "marital"))
    if profile.get("disability") is True or (age is not None and age >= 57):
        return "pass", None
    alone = gender in (None, "woman") and marital in (None, "widowed", "single") and (age is None or age >= 18)
    if alone and None not in (age, gender, marital):
        return "pass", None
    missing = _first_missing(profile, "age", *(("gender", "marital") if alone else ()), "disability")
    # Weavers and toddy tappers qualify above 50: the office has to check the work.
    trade = age is not None and age > 50 and profile.get("occupation") in (None, "artisan", "other")
    return ("unknown", missing) if missing or trade else ("fail", None)


def _pension_ap(profile):
    """NTR Bharosa: from 60, with a disability, a widow, a single woman or transgender."""
    age, gender, marital = (profile.get(field) for field in ("age", "gender", "marital"))
    if profile.get("disability") is True or (age is not None and age >= 60):
        return "pass", None
    if gender == "transgender" and age is not None and age >= 18:
        return "pass", None
    woman = gender in (None, "woman")
    widow = woman and marital in (None, "widowed") and (age is None or age >= 18)
    single = woman and marital in (None, "single") and (age is None or age >= 30)
    if (widow or single) and None not in (age, gender, marital):
        return "pass", None
    missing = _first_missing(profile, "age", "gender", *(("marital",) if widow or single else ()), "disability")
    # Weavers, fishermen, tappers and cobblers have their own ages, all above 40.
    trade = age is not None and age > 40 and profile.get("occupation") in (None, "artisan", "other")
    return ("unknown", missing) if missing or trade else ("fail", None)


# rule id -> (the detail it needs, the test once that detail is known), or
# (None, a test of the whole profile that returns the state and the detail to ask for)
RULES = {
    "farmer": ("occupation", lambda p: p["occupation"] == "farmer"),
    "vendor": ("occupation", lambda p: p["occupation"] == "vendor"),
    "artisan": ("occupation", lambda p: p["occupation"] == "artisan"),
    "business": ("occupation", lambda p: p["occupation"] in ("vendor", "artisan")),
    "student": ("occupation", lambda p: p["occupation"] == "student"),
    "owns_land": ("land_acres", lambda p: p["land_acres"] > 0),
    "small_land": ("land_acres", lambda p: p["land_acres"] <= TWO_HECTARES_IN_ACRES),
    "state_ts": ("state", lambda p: p["state"] == "TS"),
    "state_ap": ("state", lambda p: p["state"] == "AP"),
    "age_18_plus": ("age", lambda p: p["age"] >= 18),
    "age_18_40": ("age", lambda p: 18 <= p["age"] <= 40),
    "age_18_50": ("age", lambda p: 18 <= p["age"] <= 50),
    "age_18_70": ("age", lambda p: 18 <= p["age"] <= 70),
    "age_60": ("age", lambda p: p["age"] >= 60),
    "age_up_to_34": ("age", lambda p: p["age"] <= 34),
    "no_tax": ("pays_tax", lambda p: p["pays_tax"] is False),
    "bpl": ("bpl", lambda p: p["bpl"] is True),
    "woman": ("gender", lambda p: p["gender"] in ("woman", "transgender")),
    "lpg": ("lpg", lambda p: p["lpg"] is True),
    "card_limits": (None, _card_limits),
    "pension_ts": (None, _pension_ts),
    "pension_ap": (None, _pension_ap),
    "confirm_pension": (None, _office_checks),
    "confirm_house": (None, _office_checks),
    "confirm_student": (None, _office_checks),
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
    if field == "gender" and value in GENDERS:
        return value
    if field == "marital" and value in MARITAL:
        return value
    if field in ("pays_tax", "bpl", "disability", "lpg") and isinstance(value, bool):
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
        if field is None:
            state, field = test(profile)
        elif profile.get(field) is None:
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
