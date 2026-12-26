"""What the pattern matching picks out of a sentence."""

import unittest

from backend import catalog
from backend.understand import understand

STATES = catalog.load()["states"]

# (sentence, question on screen, what should be found)
CASES = [
    ("I am a 35 year old farmer in Telangana with 2 acres", None,
     {"occupation": "farmer", "age": 35, "state": "TS", "land_acres": 2}),
    ("I sell vegetables on the street. Can I get a loan?", None, {"occupation": "vendor"}),
    ("मैं किसान हूँ, मेरी उम्र 45 साल है और मेरे पास दो एकड़ ज़मीन है", None,
     {"occupation": "farmer", "age": 45, "land_acres": 2}),
    ("నేను రైతును, తెలంగాణలో ఉంటాను, నాకు 3 ఎకరాల భూమి ఉంది", None,
     {"occupation": "farmer", "state": "TS", "land_acres": 3}),
    # traditional trades
    ("I am a carpenter from Warangal", None, {"occupation": "artisan", "state": "TS"}),
    ("मैं दर्ज़ी हूँ", None, {"occupation": "artisan"}),
    ("నేను కుమ్మరిని, గుంటూరులో ఉంటాను", None, {"occupation": "artisan", "state": "AP"}),
    ("I am not a farmer, I am a tailor", None, {"occupation": "artisan"}),
    ("I am not a farmer", None, {"occupation": "other"}),
    # how long is not how old
    ("I have been farming for 10 years", None, {"occupation": "farmer"}),
    ("मैं 10 साल से खेती कर रहा हूँ", None, {"occupation": "farmer"}),
    ("10 సంవత్సరాలుగా వ్యవసాయం చేస్తున్నాను", None, {"occupation": "farmer"}),
    ("I am 35 years old and have been farming for 10 years", None, {"occupation": "farmer", "age": 35}),
    ("मैं 45 साल का हूँ", None, {"age": 45}),
    ("నాకు 40 ఏళ్లు", None, {"age": 40}),
    # land in other units and words
    ("రెండెకరాలు పొలం ఉంది", None, {"occupation": "farmer", "land_acres": 2}),
    ("डेढ़ एकड़ ज़मीन है", None, {"land_acres": 1.5}),
    ("I have 2 acres and 20 guntas", None, {"land_acres": 2.5}),
    ("I have 50 cents of land", None, {"land_acres": 0.5}),
    ("half an acre", None, {"land_acres": 0.5}),
    ("two and a half acres", None, {"land_acres": 2.5}),
    ("I have 1.5 hectares", None, {"land_acres": 3.71}),
    # rented land is not land in your name
    ("I am a tenant farmer with 3 acres", None, {"occupation": "farmer"}),
    ("I am a tenant farmer", None, {"occupation": "farmer", "land_acres": 0}),
    ("I don't own land, I farm 2 acres on lease", None, {"occupation": "farmer", "land_acres": 0}),
    # states, towns and look-alike words
    ("I live in Vizag", None, {"state": "AP"}),
    ("मैं असमर्थ हूँ", None, {}),
    # tax and ration card
    ("मैं आयकर नहीं भरता", None, {"pays_tax": False}),
    ("I have a white ration card", None, {"bpl": True}),
    # short answers to the question on screen
    ("two acres", "land_acres", {"land_acres": 2}),
    ("35", "age", {"age": 35}),
    ("no", "pays_tax", {"pays_tax": False}),
    ("I don't", "pays_tax", {"pays_tax": False}),
    ("हाँ", "bpl", {"bpl": True}),
    ("లేదు", "bpl", {"bpl": False}),
    ("I don't know", "land_acres", {}),
    ("पता नहीं", "bpl", {}),
    ("nothing", "land_acres", {"land_acres": 0}),
    ("I drive an auto", "occupation", {"occupation": "other"}),
]


class Understanding(unittest.TestCase):
    def test_sentences(self):
        for sentence, pending, expected in CASES:
            with self.subTest(sentence=sentence, pending=pending):
                self.assertEqual(understand(sentence, STATES, pending), expected)

    def test_every_state_is_found_by_each_of_its_names(self):
        for state in STATES:
            for name in (state["en"], state["hi"], state["te"]):
                with self.subTest(name=name):
                    self.assertEqual(understand(name, STATES).get("state"), state["id"])


if __name__ == "__main__":
    unittest.main()
