"""Who qualifies for what, and that the scheme data is complete."""

import re
import unittest
from pathlib import Path

from backend import catalog
from backend.rules import AGE_RULES, RULE_WORDS, RULES, clean, evaluate

DATA = catalog.load()
LANGUAGES = ("en", "hi", "te", "kn", "ta", "ml")
I18N = (Path(__file__).resolve().parent.parent / "frontend" / "js" / "i18n.js").read_text(encoding="utf-8")


def statuses(profile, skipped=()):
    response = evaluate(DATA["schemes"], profile, skipped)
    by_status = {"eligible": set(), "check": set(), "not": set()}
    for result in response["results"]:
        by_status[result["status"]].add(result["id"])
    return by_status, response


def value(response, scheme_id):
    return next(r["value"]["amount"] for r in response["results"] if r["id"] == scheme_id)


class Eligibility(unittest.TestCase):
    def test_telangana_farmer(self):
        profile = {"occupation": "farmer", "state": "TS", "land_owned": True, "land_acres": 2, "age": 35, "pays_tax": False}
        found, response = statuses(profile)
        self.assertLessEqual({"pm-kisan", "rythu-bharosa", "pmfby", "kcc", "pm-kmy", "apy"}, found["eligible"])
        self.assertIn("annadata-sukhibhava", found["not"])
        self.assertEqual(value(response, "rythu-bharosa"), 24000)
        # The Telangana schemes for poorer families need to know about a ration card.
        self.assertEqual(response["question"], "bpl")
        answered = {**profile, "bpl": False, "gender": "man", "disability": False, "girl_child": False}
        self.assertIsNone(statuses(answered)[1]["question"])

    def test_andhra_farmer(self):
        profile = {"occupation": "farmer", "state": "AP", "land_owned": True, "land_acres": 3, "pays_tax": False}
        found, response = statuses(profile)
        self.assertIn("annadata-sukhibhava", found["eligible"])
        self.assertIn("rythu-bharosa", found["not"])
        self.assertEqual(value(response, "annadata-sukhibhava"), 14000)

    def test_vendor(self):
        found, response = statuses({"occupation": "vendor", "age": 30})
        self.assertLessEqual({"pm-svanidhi", "mudra", "pmsby", "pmjjby"}, found["eligible"])
        self.assertIn("apy", found["check"])
        self.assertIn("pm-vishwakarma", found["not"])
        # The state comes first, as many schemes depend on it.
        self.assertEqual(response["question"], "state")
        self.assertEqual(statuses({"occupation": "vendor", "age": 30, "state": "KA"})[1]["question"], "pays_tax")

    def test_artisan(self):
        found, _ = statuses({"occupation": "artisan", "age": 25})
        self.assertLessEqual({"pm-vishwakarma", "mudra"}, found["eligible"])
        self.assertIn("pm-svanidhi", found["not"])

    def test_senior_is_asked_about_the_ration_card_first(self):
        _, response = statuses({"age": 65})
        self.assertEqual(response["question"], "bpl")

    def test_old_age_pension_grows_at_80(self):
        self.assertEqual(value(statuses({"age": 65, "bpl": True})[1], "old-age-pension"), 2400)
        self.assertEqual(value(statuses({"age": 85, "bpl": True})[1], "old-age-pension"), 6000)

    def test_age_limits(self):
        self.assertIn("pmjjby", statuses({"age": 50})[0]["eligible"])
        self.assertIn("pmjjby", statuses({"age": 51})[0]["not"])
        self.assertIn("apy", statuses({"age": 41})[0]["not"])
        self.assertIn("apy", statuses({"age": 39, "pays_tax": False})[0]["eligible"])
        self.assertIn("apy", statuses({"age": 40, "pays_tax": False})[0]["not"])  # joins until the 40th birthday
        self.assertIn("tn-magalir", statuses({"age": 20, "state": "TN", "gender": "woman"})[0]["not"])
        self.assertIn("tn-magalir", statuses({"age": 21, "state": "TN", "gender": "woman"})[0]["check"])
        self.assertIn("pm-jay", statuses({"age": 70})[0]["eligible"])
        self.assertIn("pm-jay", statuses({"age": 69})[0]["check"])

    def test_skipped_questions_are_not_asked_again(self):
        skipped = []
        for _ in range(20):
            question = statuses({"occupation": "farmer"}, skipped=skipped)[1]["question"]
            if question is None:
                break
            self.assertNotIn(question, skipped)
            skipped.append(question)
        self.assertIsNone(question)

    def test_values_that_cannot_be_used(self):
        states = catalog.state_ids()
        for field, bad in [("age", True), ("age", 0), ("age", 35.5), ("land_acres", -1),
                           ("land_acres", float("nan")), ("state", "XX"), ("occupation", "king"),
                           ("pays_tax", "no"), ("gender", "x"), ("marital", "divorced"),
                           ("disability", "yes"), ("lpg", 1)]:
            with self.subTest(field=field, value=bad), self.assertRaises(ValueError):
                clean(field, bad, states)
        self.assertEqual(clean("age", 35.0, states), 35)


class LandOwnership(unittest.TestCase):
    FARMER = {"occupation": "farmer", "state": "TS", "land_acres": 2, "age": 35, "pays_tax": False}

    def test_whose_land_it_is_is_asked_before_the_land_money_counts(self):
        found, response = statuses(self.FARMER)
        self.assertLessEqual({"pm-kisan", "rythu-bharosa", "pm-kmy"}, found["check"])
        self.assertEqual(response["question"], "land_owned")

    def test_owned_land_counts_as_before(self):
        found, response = statuses({**self.FARMER, "land_owned": True})
        self.assertLessEqual({"pm-kisan", "rythu-bharosa"}, found["eligible"])
        self.assertEqual(value(response, "rythu-bharosa"), 24000)

    def test_rented_land(self):
        found, response = statuses({**self.FARMER, "land_owned": False})
        self.assertLessEqual({"pm-kisan", "pm-kmy"}, found["not"])
        self.assertLessEqual({"pmfby", "kcc"}, found["eligible"])
        self.assertNotEqual(response["question"], "land_acres")

    def test_rented_land_leaves_rythu_bharosa_to_the_officer(self):
        for acres in (2, 0):
            found, response = statuses({**self.FARMER, "land_owned": False, "land_acres": acres})
            self.assertIn("rythu-bharosa", found["check"])
            rythu = next(r for r in response["results"] if r["id"] == "rythu-bharosa")
            land = next(c for c in rythu["checks"] if c["id"] == "land_or_officer")
            self.assertEqual((land["state"], land["field"], land["words"]), ("unknown", None, "owns_land"))
            self.assertNotEqual(response["question"], "land_owned")

    def test_andhra_tenants_are_told_to_check_annadata(self):
        found, response = statuses({**self.FARMER, "state": "AP", "land_owned": False})
        self.assertIn("annadata-sukhibhava", found["check"])
        self.assertIn("pm-kisan", found["not"])
        self.assertNotEqual(response["question"], "land_owned")

    def test_skipped(self):
        found, response = statuses(self.FARMER, skipped=["land_owned"])
        self.assertLessEqual({"pm-kisan", "rythu-bharosa"}, found["check"])
        self.assertNotEqual(response["question"], "land_owned")

    def test_a_per_acre_amount_asks_for_the_acres(self):
        profile = {"occupation": "farmer", "state": "TS", "land_owned": True, "age": 55, "pays_tax": False}
        found, response = statuses(profile)
        self.assertIn("rythu-bharosa", found["eligible"])
        self.assertEqual(response["question"], "land_acres")


class Order(unittest.TestCase):
    def ids(self, profile, status="eligible"):
        return [r["id"] for r in evaluate(DATA["schemes"], profile)["results"] if r["status"] == status]

    def test_what_fits_the_person_comes_first_and_general_insurance_last(self):
        student = {"occupation": "student", "age": 24, "gender": "woman", "state": "TS", "pays_tax": False}
        eligible = self.ids(student)
        self.assertLess(eligible.index("ts-free-bus"), eligible.index("pmsby"))
        self.assertEqual(eligible[-2:], ["pmsby", "pmjjby"])
        farmer = self.ids({"occupation": "farmer", "state": "TS", "land_owned": True, "land_acres": 2, "age": 30,
                           "pays_tax": False})
        self.assertEqual(farmer[:2], ["pm-kisan", "rythu-bharosa"])
        self.assertLess(farmer.index("pm-kmy"), farmer.index("apy"))

    def test_rule_words_come_from_the_rule_numbers(self):
        for rule, (low, high) in AGE_RULES.items():
            with self.subTest(rule=rule):
                self.assertEqual({k: v for k, v in RULE_WORDS[rule].items() if k != "words"},
                                 {k: v for k, v in (("min", low), ("max", high)) if v is not None})
                _, test = RULES[rule]
                for age, passes in ((low, True), (high, True), (low and low - 1, False), (high and high + 1, False)):
                    if age is not None:
                        self.assertEqual(test({"age": age}), passes, (rule, age))


class CentralSchemes(unittest.TestCase):
    def test_widow_and_disability_pensions(self):
        widow = {"gender": "woman", "marital": "widowed", "age": 45, "bpl": True}
        self.assertIn("widow-pension", statuses(widow)[0]["eligible"])
        self.assertIn("widow-pension", statuses({**widow, "age": 35})[0]["not"])
        self.assertEqual(value(statuses({**widow, "age": 82})[1], "widow-pension"), 6000)
        self.assertIn("disability-pension", statuses({"disability": True, "bpl": True, "age": 30})[0]["eligible"])
        self.assertIn("disability-pension", statuses({"disability": False})[0]["not"])

    def test_gas_connection_for_homes_without_one(self):
        woman = {"gender": "woman", "age": 30, "lpg": False, "bpl": True}
        self.assertIn("pmuy", statuses(woman)[0]["eligible"])
        self.assertIn("pmuy", statuses({**woman, "lpg": True})[0]["not"])

    def test_mothers(self):
        mother = {"gender": "woman", "pregnant": True, "age": 24, "state": "UP"}
        found, _ = statuses(mother)
        self.assertIn("jsy", found["eligible"])  # this state pays every woman
        self.assertIn("pmmvy", found["check"])  # first child or a second girl: the office checks
        self.assertIn("jsy", statuses({**mother, "state": "KA"})[0]["check"])
        self.assertIn("pmmvy", statuses({**mother, "age": 56})[0]["not"])

    def test_nobody_outside_child_bearing_age_or_a_student_is_asked_about_pregnancy(self):
        for profile in ({"gender": "woman", "age": 70}, {"gender": "woman", "age": 19, "occupation": "student"}):
            skipped = []
            for _ in range(20):
                question = statuses(profile, skipped=skipped)[1]["question"]
                self.assertNotEqual(question, "pregnant")
                if question is None:
                    break
                skipped.append(question)

    def test_savings_for_a_girl_and_family_benefit(self):
        self.assertIn("ssy", statuses({"girl_child": True})[0]["eligible"])
        self.assertIn("ssy", statuses({"girl_child": False})[0]["not"])
        self.assertIn("family-benefit", statuses({"lost_earner": True, "bpl": True})[0]["eligible"])
        # Only someone who has lost a husband or wife is asked about an earning member.
        married = {"marital": "married", "bpl": True}
        skipped = []
        for _ in range(20):
            question = statuses(married, skipped=skipped)[1]["question"]
            self.assertNotEqual(question, "lost_earner")
            if question is None:
                break
            skipped.append(question)


class StateSchemes(unittest.TestCase):
    def test_free_bus_travel_is_for_women_in_their_own_state(self):
        found, _ = statuses({"state": "TS", "gender": "woman"})
        self.assertIn("ts-free-bus", found["eligible"])
        self.assertIn("ap-free-bus", found["not"])
        self.assertIn("ts-free-bus", statuses({"state": "TS", "gender": "man"})[0]["not"])
        self.assertIn("ap-free-bus", statuses({"state": "AP", "gender": "transgender"})[0]["eligible"])

    def test_gas_schemes_need_a_connection(self):
        home = {"state": "AP", "bpl": True}
        self.assertIn("ap-free-gas", statuses(home)[0]["check"])
        self.assertIn("ap-free-gas", statuses({**home, "lpg": True})[0]["eligible"])
        self.assertIn("ap-free-gas", statuses({**home, "lpg": False})[0]["not"])

    def test_scholarships_are_only_for_students(self):
        student = {"occupation": "student", "state": "TS", "age": 20}
        self.assertIn("ts-scholarship", statuses(student)[0]["check"])
        self.assertIn("ts-scholarship", statuses({**student, "occupation": "other"})[0]["not"])
        self.assertIn("ts-scholarship", statuses({**student, "age": 35})[0]["not"])

    def test_who_can_get_a_state_pension(self):
        def status_of(scheme_id, **details):
            found, _ = statuses({"occupation": "farmer", "bpl": True, "disability": False, **details})
            return next(status for status, ids in found.items() if scheme_id in ids)

        ts = {"state": "TS"}
        self.assertEqual(status_of("ts-cheyutha", **ts, age=30, gender="woman", marital="widowed"), "check")
        self.assertEqual(status_of("ts-cheyutha", **ts, age=40, gender="man"), "not")
        self.assertEqual(status_of("ts-cheyutha", **ts, age=40, gender="man", disability=True), "check")
        # Never promised, even at 70: the office has limits the app does not ask about.
        self.assertEqual(status_of("ts-cheyutha", **ts, age=70), "check")
        ap = {"state": "AP"}
        self.assertEqual(status_of("ap-ntr-bharosa", **ap, age=59, gender="man"), "not")
        self.assertEqual(status_of("ap-ntr-bharosa", **ap, age=31, gender="woman", marital="single"), "check")
        self.assertEqual(status_of("ap-ntr-bharosa", **ap, age=29, gender="woman", marital="single"), "not")

    def test_new_state_schemes_stay_in_their_own_state(self):
        for code, ids in (("TN", ("tn-free-bus", "tn-ration")), ("KA", ("ka-free-bus", "ka-health")),
                          ("KL", ("kl-free-bus",))):
            found, _ = statuses({"state": code, "gender": "woman"})
            for scheme_id in ids:
                self.assertIn(scheme_id, found["eligible"])
            elsewhere, _ = statuses({"state": "TS", "gender": "woman"})
            for scheme_id in ids:
                self.assertIn(scheme_id, elsewhere["not"])
        # Free buses are for women and transgender persons only.
        for code, scheme_id in (("TN", "tn-free-bus"), ("KA", "ka-free-bus"), ("KL", "kl-free-bus")):
            self.assertIn(scheme_id, statuses({"state": code, "gender": "man"})[0]["not"])
            self.assertIn(scheme_id, statuses({"state": code, "gender": "transgender"})[0]["eligible"])

    def test_tamil_nadu_and_kerala_pensions(self):
        def status_of(scheme_id, **details):
            found, _ = statuses({"disability": False, "pays_tax": False, **details})
            return next(status for status, ids in found.items() if scheme_id in ids)

        tn = {"state": "TN"}
        # Never promised: the office checks means, so a card that fits says "one more check".
        self.assertEqual(status_of("tn-pension", **tn, age=60, gender="man", marital="married"), "check")
        self.assertEqual(status_of("tn-pension", **tn, age=59, gender="man", marital="married"), "not")
        self.assertEqual(status_of("tn-pension", **tn, age=18, gender="woman", marital="widowed"), "check")
        self.assertEqual(status_of("tn-pension", **tn, age=29, gender="woman", marital="single"), "not")
        self.assertEqual(status_of("tn-pension", **tn, age=30, gender="woman", marital="single"), "check")
        self.assertEqual(status_of("tn-pension", **tn, age=40, gender="man", marital="single", disability=True), "check")
        self.assertEqual(status_of("tn-pension", **tn, age=17, gender="woman", marital="single", disability=True), "not")
        kl = {"state": "KL"}
        self.assertEqual(status_of("kl-pension", **kl, age=49, gender="woman", marital="single"), "not")
        self.assertEqual(status_of("kl-pension", **kl, age=50, gender="woman", marital="single"), "check")
        self.assertEqual(status_of("kl-pension", **kl, age=25, gender="woman", marital="widowed"), "check")
        self.assertEqual(status_of("kl-pension", **kl, age=10, gender="man", marital="single", disability=True), "check")
        self.assertEqual(status_of("kl-pension", **kl, age=59, gender="man", marital="married"), "not")
        self.assertEqual(status_of("kl-pension", **kl, age=70, pays_tax=True), "not")

    def test_the_passing_pension_rule_is_shown_as_passing(self):
        def check(profile, scheme_id, rule):
            result = next(r for r in statuses(profile)[1]["results"] if r["id"] == scheme_id)
            return next(c["state"] for c in result["checks"] if c["id"] == rule)

        self.assertEqual(check({"state": "TN", "age": 70}, "tn-pension", "pension_tn"), "pass")
        single = {"state": "TN", "gender": "woman", "marital": "single", "disability": False}
        self.assertEqual(check({**single, "age": 50}, "tn-pension", "pension_tn"), "pass")
        self.assertEqual(check({**single, "age": 45}, "tn-pension", "pension_tn"), "unknown")
        self.assertEqual(check({"state": "KL", "gender": "woman", "marital": "widowed"}, "kl-pension", "pension_kl"), "pass")

    def test_yuva_nidhi_and_gruha_lakshmi_go_to_the_office(self):
        graduate = {"state": "KA", "occupation": "other", "age": 23, "gender": "woman", "pays_tax": False}
        found, _ = statuses(graduate)
        self.assertIn("ka-yuva-nidhi", found["check"])
        self.assertIn("ka-gruha-lakshmi", found["check"])
        self.assertIn("ka-yuva-nidhi", statuses({**graduate, "occupation": "student"})[0]["not"])
        self.assertIn("ka-gruha-lakshmi", statuses({**graduate, "pays_tax": True})[0]["not"])
        self.assertIn("tn-magalir", statuses({"state": "TN", "gender": "woman"})[0]["check"])
        self.assertIn("kl-health", statuses({"state": "KL"})[0]["check"])
        self.assertIn("tn-student", statuses({"state": "TN", "occupation": "student"})[0]["check"])

    def test_without_a_ration_card_the_office_decides_on_the_food_card(self):
        self.assertIn("ts-food-card", statuses({"state": "TS", "bpl": True})[0]["eligible"])
        found, response = statuses({"state": "TS", "bpl": False, "occupation": "other", "gender": "man"})
        self.assertIn("ts-food-card", found["check"])
        self.assertNotEqual(response["question"], "bpl")

    def test_no_bpl_card_is_not_a_no_for_the_national_pensions(self):
        widow = {"state": "TS", "occupation": "other", "gender": "woman", "marital": "widowed", "age": 65, "bpl": False}
        self.assertLessEqual({"old-age-pension", "widow-pension"}, statuses(widow)[0]["check"])

    def test_a_young_single_woman_is_not_told_she_meets_the_pension_age(self):
        def pension_rule(state, age, marital="single"):
            profile = {"state": state, "age": age, "gender": "woman", "marital": marital, "disability": False,
                       "bpl": True, "occupation": "student"}
            result = next(r for r in statuses(profile)[1]["results"]
                          if r["id"] == ("ts-cheyutha" if state == "TS" else "ap-ntr-bharosa"))
            return next(c["state"] for c in result["checks"] if c["id"] == "pension_" + state.lower())

        for state, age, expected in (("TS", 20, "unknown"), ("TS", 35, "unknown"), ("TS", 36, "pass"),
                                     ("AP", 29, "fail"), ("AP", 32, "unknown"), ("AP", 36, "pass")):
            with self.subTest(state=state, age=age):
                self.assertEqual(pension_rule(state, age), expected)
        self.assertEqual(pension_rule("TS", 20, "widowed"), "pass")

    def test_mudra_leaves_farmers_and_other_work_to_the_bank(self):
        for occupation in ("farmer", "other"):
            with self.subTest(occupation=occupation):
                self.assertIn("mudra", statuses({"occupation": occupation, "age": 35})[0]["check"])
        self.assertIn("mudra", statuses({"occupation": "student", "age": 20})[0]["not"])


class SchemeData(unittest.TestCase):
    def test_every_scheme_is_complete(self):
        self.assertEqual(len({s["id"] for s in DATA["schemes"]}), len(DATA["schemes"]))
        for scheme in DATA["schemes"]:
            with self.subTest(scheme=scheme["id"]):
                for key in ("name", "line", "note"):
                    self.assertTrue(all(scheme[key][lang] for lang in LANGUAGES))
                for key in ("benefit", "steps"):
                    self.assertEqual(len({len(scheme[key][lang]) for lang in LANGUAGES}), 1)
                for part in scheme["stub"]:
                    self.assertTrue(all(part[lang] for lang in LANGUAGES))
                self.assertTrue(set(scheme["docs"]) <= set(DATA["documents"]))
                self.assertTrue(all(r in RULES or r == "age_70_or_listed" for r in scheme["rules"]))
                self.assertTrue(scheme["sourceUrl"].startswith("https://"))
                self.assertIsInstance(scheme["official"], bool)

    def test_screens_have_words_for_every_rule_and_category(self):
        rules = {r for s in DATA["schemes"] for r in s["rules"] if r != "age_70_or_listed"} | {"age_70", "secc"}
        for rule_id in sorted(rules):
            with self.subTest(rule=rule_id):
                words = RULE_WORDS.get(rule_id, {}).get("words", rule_id)
                found = re.findall(rf"\brule_{words}: (.*)", I18N)
                self.assertEqual(len(found), len(LANGUAGES))
                # Every number the rule data holds must appear in the words, in every language.
                for name in set(RULE_WORDS.get(rule_id, {})) - {"words"}:
                    for text in found:
                        self.assertIn("{" + name + "}", text)


if __name__ == "__main__":
    unittest.main()
