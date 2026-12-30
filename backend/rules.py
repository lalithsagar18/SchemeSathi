"""Eligibility. Fixed rules decide it, so an AI model never guesses who qualifies.

A profile is a dict with any of these keys:

    occupation  "farmer" | "vendor" | "artisan" | "student" | "other"
    state       two-letter code, such as "TS"
    land_owned  the farm land is in the person's own name (False: rented, leased or none)
    land_acres  how much farm land, in acres
    age         years
    pays_tax    pays income tax
    bpl         family has a BPL ration card
    gender      "woman" | "man" | "transgender"
    marital     "married" | "widowed" | "single"
    disability  has a disability certificate of 40% or more
    lpg         the home has a cooking gas connection
    pregnant    pregnant, or had a baby recently
    girl_child  there is a girl under 10 in the family
    lost_earner the family lost an earning member aged 18 to 59

Each check of a scheme passes, fails, or is unknown until the person says more.
"""

import math

FIELDS = ("occupation", "state", "land_owned", "land_acres", "age", "pays_tax", "bpl",
          "gender", "marital", "disability", "lpg", "pregnant", "girl_child", "lost_earner")
# Janani Suraksha pays every woman who delivers in a government hospital in these states.
JSY_ALL_WOMEN = ("UP", "UK", "BR", "JH", "MP", "CG", "AS", "RJ", "OD", "JK")
OCCUPATIONS = ("farmer", "vendor", "artisan", "student", "other")
GENDERS = ("woman", "man", "transgender")
MARITAL = ("married", "widowed", "single")

TWO_HECTARES_IN_ACRES = 4.95
QUESTION_ORDER = FIELDS

# The age rules as data: (youngest, oldest). The screens write their words from these
# numbers (RULE_WORDS), so a rule and what the page says about it cannot drift apart.
AGE_RULES = {
    "age_18_plus": (18, None),
    "age_21_plus": (21, None),
    "age_18_39": (18, 39),
    "age_18_40": (18, 40),
    "age_18_50": (18, 50),
    "age_18_70": (18, 70),
    "age_60": (60, None),
    "age_up_to_34": (None, 34),
    "age_40_up": (40, None),
}
PMMVY_AGES = (19, 54)
PENSION_TS_AGE, PENSION_AP_AGE, PM_JAY_AGE = 57, 60, 70
PENSION_TN_AGE, PENSION_KL_AGE = 60, 60
DESERTED_TN_AGE, UNMARRIED_AGE = 30, 50
# Telangana and Andhra Pradesh: up to this age a single woman may or may not qualify, by whether she
# was married (and, if never, by village or town). Above it every kind of single woman does.
SINGLE_SURE_AGE = 35


def _limits(low, high):
    return {key: value for key, value in (("min", low), ("max", high)) if value is not None}


# What the screens need to say a rule in words: which words (if not the rule's own) and the numbers in them.
RULE_WORDS = {
    **{rule: {"words": "age_range" if low and high else "age_min" if low else "age_max", **_limits(low, high)}
       for rule, (low, high) in AGE_RULES.items()},
    "age_70": {"words": "age_min", "min": PM_JAY_AGE},
    "pmmvy_age": {"words": "age_range", **_limits(*PMMVY_AGES)},
    "pension_ts": {"min": PENSION_TS_AGE},
    "pension_ap": {"min": PENSION_AP_AGE},
    "pension_tn": {"min": PENSION_TN_AGE, "wife": DESERTED_TN_AGE, "single": UNMARRIED_AGE},
    "pension_kl": {"min": PENSION_KL_AGE, "single": UNMARRIED_AGE},
    "small_land": {"acres": math.floor(TWO_HECTARES_IN_ACRES * 10) / 10},
    "land_or_officer": {"words": "owns_land"},
}


def _between(low, high):
    return lambda p: (low is None or p["age"] >= low) and (high is None or p["age"] <= high)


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


def _business(profile):
    """Mudra lends to any non-farm business and to farm-linked work such as dairy or poultry.
    A vendor or an artisan has one. A farmer or "other work" may, so the bank checks."""
    occupation = profile.get("occupation")
    if occupation in ("vendor", "artisan"):
        return "pass", None
    if occupation is None:
        return "unknown", "occupation"
    return ("unknown" if occupation in ("farmer", "other") else "fail"), None


def _pension_ts(profile):
    """Cheyutha: from 57, with a disability, a widow from 18, or a single woman: separated for a year
    from 18, never married above 30 in a village or 35 in a town. The app does not ask which."""
    age, gender, marital = (profile.get(field) for field in ("age", "gender", "marital"))
    if profile.get("disability") is True or (age is not None and age >= PENSION_TS_AGE):
        return "pass", None
    alone = gender in (None, "woman") and marital in (None, "widowed", "single") and (age is None or age >= 18)
    known = alone and None not in (age, gender, marital)
    if known and (marital == "widowed" or age > SINGLE_SURE_AGE):
        return "pass", None
    missing = _first_missing(profile, "age", *(("gender", "marital") if alone else ()), "disability")
    # Weavers and toddy tappers qualify above 50: the office has to check the work.
    trade = age is not None and age > 50 and profile.get("occupation") in (None, "artisan", "other")
    # A single woman of 18 to 35 may or may not: "known" here means she is one.
    return ("unknown", missing) if missing or trade or known else ("fail", None)


def _pension_ap(profile):
    """NTR Bharosa: from 60, with a disability, a widow, transgender, or a single woman: separated for
    a year and over 35, never married from 30 in a village or 35 in a town."""
    age, gender, marital = (profile.get(field) for field in ("age", "gender", "marital"))
    if profile.get("disability") is True or (age is not None and age >= PENSION_AP_AGE):
        return "pass", None
    if gender == "transgender" and age is not None and age >= 18:
        return "pass", None
    woman = gender in (None, "woman")
    widow = woman and marital in (None, "widowed") and (age is None or age >= 18)
    single = woman and marital in (None, "single") and (age is None or age >= 30)
    known = (widow or single) and None not in (age, gender, marital)
    if known and (widow or age > SINGLE_SURE_AGE):
        return "pass", None
    missing = _first_missing(profile, "age", "gender", *(("marital",) if widow or single else ()), "disability")
    # Weavers, fishermen, tappers and cobblers have their own ages, all above 40.
    trade = age is not None and age > 40 and profile.get("occupation") in (None, "artisan", "other")
    # A single woman of 30 to 35 may or may not.
    return ("unknown", missing) if missing or trade or known else ("fail", None)


def _pension_tn(profile):
    """Tamil Nadu: from 60, with a disability from 18, a widow from 18, a deserted wife from 30
    and an unmarried woman from 50. "Single" covers the last two, so 30 to 49 is for the office."""
    age, gender, marital = (profile.get(field) for field in ("age", "gender", "marital"))
    if age is not None and age < 18:
        return "fail", "age"
    if age is not None and (age >= PENSION_TN_AGE or profile.get("disability") is True):
        return "pass", None
    woman = gender in (None, "woman")
    widow = woman and marital in (None, "widowed")
    single = woman and marital in (None, "single") and (age is None or age >= DESERTED_TN_AGE)
    if age is not None and gender == "woman" and (marital == "widowed" or (marital == "single" and age >= UNMARRIED_AGE)):
        return "pass", None
    missing = _first_missing(profile, "age", *(("gender", "marital") if widow or single else ()), "disability")
    if missing:
        return "unknown", missing
    # A single woman of 30 to 49 qualifies if deserted or separated: only the office can check that.
    return ("unknown" if single else "fail"), None


def _pension_kl(profile):
    """Kerala: from 60, with a disability at any age, a widow, or a single woman from 50."""
    age, gender, marital = (profile.get(field) for field in ("age", "gender", "marital"))
    if profile.get("disability") is True or (age is not None and age >= PENSION_KL_AGE):
        return "pass", None
    woman = gender in (None, "woman")
    widow = woman and marital in (None, "widowed")
    single = woman and marital in (None, "single") and (age is None or age >= UNMARRIED_AGE)
    old_enough = age is not None and age >= UNMARRIED_AGE
    if gender == "woman" and (marital == "widowed" or (marital == "single" and old_enough)):
        return "pass", None
    missing = _first_missing(profile, "age", *(("gender", "marital") if widow or single else ()), "disability")
    return ("unknown", missing) if missing else ("fail", None)


def _pregnant(profile):
    pregnant, age = profile.get("pregnant"), profile.get("age")
    if pregnant is not None:
        return ("pass" if pregnant else "fail"), "pregnant"
    # Do not ask a child or an older woman whether she is expecting.
    if age is not None and not 15 <= age <= 55:
        return "fail", "age"
    # Nor a student, unprompted: someone who says it is still counted.
    return "unknown", None if profile.get("occupation") == "student" else "pregnant"


def _pmmvy_age(profile):
    """From 18 years 7 months to under 55, so 18 alone does not say."""
    age = profile.get("age")
    low, high = PMMVY_AGES
    if age is None:
        return "unknown", "age"
    if age == low - 1:
        return "unknown", None
    return ("pass" if low <= age <= high else "fail"), "age"


def _owns_land(profile):
    """Only land in the person's own name counts: rented land does not."""
    owned, acres = profile.get("land_owned"), profile.get("land_acres")
    if owned is False or acres == 0:
        return "fail", "land_owned"
    return ("pass" if owned else "unknown"), "land_owned"


def _land_or_office(profile):
    """Land that is not in the person's own name does not rule them out: the office has to check.

    Rythu Bharosa: some district pages also mention tenant farmers. Annadata Sukhibhava: the
    state's 2024-25 survey counts tenant farmers who hold a CCRC card, which the app does not ask."""
    state, field = _owns_land(profile)
    return ("unknown", None) if state == "fail" else (state, field)


def _jsy_group(profile):
    """Elsewhere only BPL, SC and ST women: the app does not ask the caste."""
    if profile.get("state") in JSY_ALL_WOMEN or profile.get("bpl") is True:
        return "pass", None
    return "unknown", _first_missing(profile, "state", "bpl")


def _lost_earner(profile):
    lost = profile.get("lost_earner")
    if lost is not None:
        return ("pass" if lost else "fail"), "lost_earner"
    # It is not a question to put to everyone: ask someone who has lost a husband or wife.
    return "unknown", "lost_earner" if profile.get("marital") == "widowed" else None


# rule id -> (the detail it needs, the test once that detail is known), or
# (None, a test of the whole profile that returns the state and the detail to ask for)
RULES = {
    "farmer": ("occupation", lambda p: p["occupation"] == "farmer"),
    "vendor": ("occupation", lambda p: p["occupation"] == "vendor"),
    "artisan": ("occupation", lambda p: p["occupation"] == "artisan"),
    "business": (None, _business),
    "student": ("occupation", lambda p: p["occupation"] == "student"),
    "owns_land": (None, _owns_land),
    "land_or_officer": (None, _land_or_office),
    "land_or_ccrc": (None, _land_or_office),
    "small_land": ("land_acres", lambda p: p["land_acres"] <= TWO_HECTARES_IN_ACRES),
    "state_ts": ("state", lambda p: p["state"] == "TS"),
    "state_ap": ("state", lambda p: p["state"] == "AP"),
    "state_tn": ("state", lambda p: p["state"] == "TN"),
    "state_ka": ("state", lambda p: p["state"] == "KA"),
    "state_kl": ("state", lambda p: p["state"] == "KL"),
    **{rule: ("age", _between(*limits)) for rule, limits in AGE_RULES.items()},
    "no_tax": ("pays_tax", lambda p: p["pays_tax"] is False),
    "bpl": ("bpl", lambda p: p["bpl"] is True),
    "woman": ("gender", lambda p: p["gender"] in ("woman", "transgender")),
    "lpg": ("lpg", lambda p: p["lpg"] is True),
    "card_limits": (None, _card_limits),
    "pension_ts": (None, _pension_ts),
    "pension_ap": (None, _pension_ap),
    "pension_tn": (None, _pension_tn),
    "pension_kl": (None, _pension_kl),
    # Not one of the trades the app asks about. Whether they are out of work is for the office.
    "no_trade": ("occupation", lambda p: p["occupation"] == "other"),
    "confirm_pension": (None, _office_checks),
    "confirm_house": (None, _office_checks),
    "confirm_student": (None, _office_checks),
    "widow": ("marital", lambda p: p["marital"] == "widowed"),
    "disability": ("disability", lambda p: p["disability"] is True),
    "no_lpg": ("lpg", lambda p: p["lpg"] is False),
    "poor_household": (None, _card_limits),
    "pregnant": (None, _pregnant),
    "pmmvy_age": (None, _pmmvy_age),
    "jsy_group": (None, _jsy_group),
    "girl_child": ("girl_child", lambda p: p["girl_child"] is True),
    "lost_earner": (None, _lost_earner),
    **{rule: (None, _office_checks) for rule in (
        "confirm_mother", "confirm_rural", "confirm_school_exam", "confirm_scst", "confirm_obc", "confirm_merit",
        "confirm_rural_house", "confirm_urban_house", "confirm_aid_income", "confirm_senior_aid",
        "confirm_magalir", "confirm_gruha", "confirm_kasp", "confirm_yuva", "confirm_tn_school")},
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
    yes_or_no = ("land_owned", "pays_tax", "bpl", "disability", "lpg", "pregnant", "girl_child", "lost_earner")
    if field in yes_or_no and isinstance(value, bool):
        return value
    raise ValueError(f"{field} has a value that cannot be used")


def _check(scheme, profile):
    checks = []
    for rule_id in scheme["rules"]:
        if rule_id == "age_70_or_listed":
            age = profile.get("age")
            if age is not None and age >= PM_JAY_AGE:
                checks.append({"id": "age_70", "state": "pass", "field": "age", **RULE_WORDS["age_70"]})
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
        checks.append({"id": rule_id, "state": state, "field": field, **RULE_WORDS.get(rule_id, {})})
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
    """Every scheme with its status, and the detail worth asking about next.

    Likely ones come first. Within a status, the scheme's "priority" orders them: under 300
    fits the person's life (their work, studies, age, a loss), 300 and up is other help, and
    900 and up is general insurance that the page lists apart.
    """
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
    by_id = {scheme["id"]: scheme for scheme in schemes}
    results.sort(key=lambda result: (order[result["status"]], by_id[result["id"]]["priority"]))

    # A scheme that depends on a skipped answer cannot be confirmed, so do not
    # keep asking questions on its behalf.
    wanted = set()
    for result in results:
        unknown = [check for check in result["checks"] if check["state"] == "unknown"]
        if result["status"] == "check" and not any(check["field"] in skipped for check in unknown):
            wanted.update(check["field"] for check in unknown if check["field"])
        money = by_id[result["id"]]["money"]
        if result["status"] == "eligible" and "per" in money:  # the amount needs the acres
            wanted.add(money["per"])

    # Someone aged 60 or more is most likely asking about a pension, so ask that first.
    age = profile.get("age")
    priority = ("bpl", *QUESTION_ORDER) if age is not None and age >= 60 else QUESTION_ORDER
    question = next(
        (field for field in priority
         if field in wanted and profile.get(field) is None and field not in skipped),
        None,
    )
    return {"profile": profile, "results": results, "question": question}
