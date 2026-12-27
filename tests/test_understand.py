"""What the pattern matching picks out of a sentence."""

import unittest

from backend import catalog
from backend.understand import LANGUAGES, understand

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
    # a woman saying so by the word she uses for "student"
    ("నేను విద్యార్థినిని", None, {"occupation": "student", "gender": "woman"}),
    ("मैं छात्रा हूँ", None, {"occupation": "student", "gender": "woman"}),
    ("நான் ஒரு மாணவி", None, {"occupation": "student", "gender": "woman"}),
    ("ഞാൻ വിദ്യാർത്ഥിനിയാണ്", None, {"occupation": "student", "gender": "woman"}),
    ("ನಾನು ವಿದ್ಯಾರ್ಥಿನಿ", None, {"occupation": "student", "gender": "woman"}),
    ("నేను విద్యార్థిని", None, {"occupation": "student"}),  # could be a man
    # a land figure is not an age, when the age itself is said in words
    ("उम्र पैंतीस साल, दो एकड़ ज़मीन है", None, {"land_acres": 2}),
    ("My age is thirty five, 2 acres", None, {"land_acres": 2}),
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
    ("I am a tenant farmer with 3 acres", None, {"occupation": "farmer", "land_owned": False}),
    ("I am a tenant farmer", None, {"occupation": "farmer", "land_acres": 0, "land_owned": False}),
    ("I don't own land, I farm 2 acres on lease", None, {"occupation": "farmer", "land_acres": 0, "land_owned": False}),
    # states, towns and look-alike words
    ("I live in Vizag", None, {"state": "AP"}),
    ("मैं असमर्थ हूँ", None, {}),
    # tax and ration card
    ("मैं आयकर नहीं भरता", None, {"pays_tax": False}),
    ("I have a white ration card", None, {"bpl": True}),
    # short answers to the question on screen
    ("two acres", "land_acres", {"land_acres": 2, "land_owned": True}),
    ("35", "age", {"age": 35}),
    ("no", "pays_tax", {"pays_tax": False}),
    ("I don't", "pays_tax", {"pays_tax": False}),
    ("हाँ", "bpl", {"bpl": True}),
    ("లేదు", "bpl", {"bpl": False}),
    ("I don't know", "land_acres", {}),
    ("पता नहीं", "bpl", {}),
    ("nothing", "land_acres", {"land_acres": 0, "land_owned": False}),
    ("I drive an auto", "occupation", {"occupation": "other"}),
    # Tamil
    ("நான் ஒரு விவசாயி, ஆந்திராவில் இருக்கிறேன், ரெண்டு ஏக்கர் நிலம், வயசு 35", None,
     {"occupation": "farmer", "state": "AP", "land_acres": 2, "age": 35}),
    ("நான் விவசாயி இல்ல, தையல் வேலை செய்றேன்", None, {"occupation": "artisan"}),
    ("எனக்கு சொந்தமா நிலமே இல்ல", None, {"land_acres": 0, "land_owned": False}),
    ("10 வருஷமா விவசாயம் பண்றேன்", None, {"occupation": "farmer"}),
    ("ஒரு 35", "age", {"age": 35}),
    ("இல்லை", "pays_tax", {"pays_tax": False}),
    # Malayalam
    ("ഞാൻ തെലങ്കാനയിലെ ഒരു കർഷകനാണ്, എനിക്ക് 40 വയസ്സ്, രണ്ട് ഏക്കർ ഭൂമിയുണ്ട്", None,
     {"occupation": "farmer", "state": "TS", "age": 40, "land_acres": 2}),
    ("ഞാൻ ഗുണ്ടൂരിൽ നെൽകൃഷി ചെയ്യുന്നു", None, {"state": "AP", "occupation": "farmer"}),
    ("എനിക്ക് ഒരു സെന്റ് ഭൂമി പോലും ഇല്ല", None, {"land_acres": 0, "land_owned": False}),
    ("ഞാൻ കൃഷിക്കാരനല്ല, റോഡരികിൽ പച്ചക്കറി വിൽക്കുകയാണ്", None, {"occupation": "vendor"}),
    ("രണ്ടരയേക്കർ ഉണ്ട്", "land_acres", {"land_acres": 2.5, "land_owned": True}),
    # Whose land: said, not said, or someone else's
    ("I am a farmer with my own 2 acres", None, {"occupation": "farmer", "land_acres": 2, "land_owned": True}),
    ("I farm 2 acres of rented land", None, {"occupation": "farmer", "land_owned": False}),
    ("My land is not irrigated, 2 acres", None, {"land_acres": 2}),
    ("The land is in my father's name, I have 3 acres", None, {"land_acres": 3, "land_owned": False}),
    ("No, it is rented", "land_owned", {"land_owned": False}),
    ("rented", "land_owned", {"land_owned": False}),
    ("it belongs to my father", "land_owned", {"land_owned": False}),
    ("ಇಲ್ಲ, ಗೇಣಿಗೆ ತಗೊಂಡಿದ್ದು", "land_owned", {"land_acres": 0, "land_owned": False}),
    ("ஆமாம், என் பேர்ல தான்", "land_owned", {"land_owned": True}),
    ("Yes", "land_owned", {"land_owned": True}),
    ("అవును", "land_owned", {"land_owned": True}),
    ("लेकिन ज़मीन मेरे नाम पर नहीं है", None, {"land_owned": False}),
    ("నా పేరు రాము, నేను రైతును, 2 ఎకరాలు ఉంది", None, {"occupation": "farmer", "land_acres": 2}),
    ("నేను కౌలు రైతును", None, {"occupation": "farmer", "land_acres": 0, "land_owned": False}),
    # Kannada
    ("ನಾನು ರೈತ, ತೆಲಂಗಾಣದಲ್ಲಿ ಇದ್ದೇನೆ, ನನಗೆ ಎರಡು ಎಕರೆ ಜಮೀನಿದೆ, ವಯಸ್ಸು 35", None,
     {"occupation": "farmer", "state": "TS", "land_acres": 2, "age": 35}),
    ("ನಾನು ರೈತನಲ್ಲ, ಬಡಗಿ ಕೆಲಸ ಮಾಡುತ್ತೇನೆ", None, {"occupation": "artisan"}),
    ("ಇಲ್ಲ", "bpl", {"bpl": False}),
    ("ಹೌದು", "bpl", {"bpl": True}),
    # students, women, widows, disability and a gas connection
    ("I am a student in Hyderabad", None, {"occupation": "student", "state": "TS"}),
    ("I am a student and my father is a farmer", None, {"occupation": "student"}),
    ("I am a farmer and my son is a student", None, {"occupation": "farmer"}),
    ("My husband died last year", None, {"gender": "woman", "marital": "widowed"}),
    ("My mother is a widow", None, {}),
    ("I am unmarried and disabled", None, {"marital": "single", "disability": True}),
    ("I have no disability", None, {"disability": False}),
    ("Is there a free gas cylinder scheme?", None, {}),
    ("We have a white ration card and a gas connection.", None, {"bpl": True, "lpg": True}),
    ("I have land, a gas connection and I am 40", None, {"lpg": True, "age": 40}),
    ("I have 2 acres and I want a gas connection", None, {"land_acres": 2}),
    ("I have no house. Gas cylinder?", None, {}),
    ("मैं विधवा हूँ और मेरे पास गैस कनेक्शन है", None, {"gender": "woman", "marital": "widowed", "lpg": True}),
    ("నేను మహిళా రైతును", None, {"occupation": "farmer", "gender": "woman"}),
    ("என் கணவர் இறந்துவிட்டார்", None, {"gender": "woman", "marital": "widowed"}),
    ("എനിക്ക് ഗ്യാസ് കണക്ഷൻ ഇല്ല", None, {"lpg": False}),
    ("ನನಗೆ ಮದುವೆ ಆಗಿಲ್ಲ", None, {"marital": "single"}),
    ("ఆడ", "gender", {"gender": "woman"}),
    ("पुरुष", "gender", {"gender": "man"}),
    ("yes", "disability", {"disability": True}),
    ("no", "lpg", {"lpg": False}),
    ("married", "marital", {"marital": "married"}),
    # pregnancy, a girl child and a lost earner; a relative's age is not the speaker's
    ("I am pregnant", None, {"pregnant": True, "gender": "woman"}),
    ("I am not pregnant", None, {"pregnant": False}),
    ("నేను గర్భిణిని", None, {"pregnant": True, "gender": "woman"}),
    ("I have a daughter aged 5", None, {"girl_child": True}),
    ("मेरी 4 साल की बेटी है", None, {"girl_child": True}),
    ("నాకు 6 ఏళ్ల కూతురు ఉంది", None, {"girl_child": True}),
    ("I am 30 and my daughter is 4 years old", None, {"age": 30, "girl_child": True}),
    ("I am a 40 year old mother", None, {"age": 40}),
    ("My father is 65 years old", None, {}),
    ("My father died last month", None, {"lost_earner": True}),
    ("మా నాన్న చనిపోయారు", None, {"lost_earner": True}),
    ("இல்ல", "girl_child", {"girl_child": False}),
    ("हाँ", "lost_earner", {"lost_earner": True}),
]


class Understanding(unittest.TestCase):
    def test_sentences(self):
        for sentence, pending, expected in CASES:
            with self.subTest(sentence=sentence, pending=pending):
                self.assertEqual(understand(sentence, STATES, pending), expected)

    def test_every_state_is_found_by_each_of_its_names(self):
        for state in STATES:
            for name in (state[lang] for lang in LANGUAGES):
                with self.subTest(name=name):
                    self.assertEqual(understand(name, STATES).get("state"), state["id"])


if __name__ == "__main__":
    unittest.main()
