"""What the pattern matching picks out of a sentence."""

import unittest
from collections import Counter

from backend import catalog
from backend.understand import (LANGUAGES, PLACES, SPOKEN, _number_words, find_state, fold, need, understand,
                                unlisted_work)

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
    ("उम्र पैंतीस साल, दो एकड़ ज़मीन है", None, {"age": 35, "land_acres": 2}),
    ("My age is thirty five, 2 acres", None, {"age": 35, "land_acres": 2}),
    ("उम्र नहीं पता, बीस एकड़ ज़मीन है", None, {"land_acres": 20}),
    ("I have twenty five acres", None, {"land_acres": 25}),
    ("నేను ఇరవై ఐదెకరాలు ఉన్న రైతుని", None, {"occupation": "farmer", "land_acres": 25}),
    ("मैं बीस बीघा में खेती करता हूँ", None, {"occupation": "farmer", "gender": "man"}),
    ("मैं 20 बीघा में खेती करता हूँ", None, {"occupation": "farmer", "gender": "man"}),
    ("बीस बीघा", "land_acres", {}),
    ("पच्चीस एकड़", "land_acres", {"land_acres": 25, "land_owned": True}),
    ("I have twenty five acres", "age", {"land_acres": 25}),
    ("I am seventy two years old", "land_acres", {"age": 72}),
    # nor is a sum of money
    ("मैं पचास हज़ार कमाता हूँ", None, {"gender": "man"}),
    ("I am fifty thousand rupees in debt", None, {}),
    ("నేను ఇరవై వేలు సంపాదిస్తాను", None, {}),
    # ages said in words
    ("I'm a widow, sixty five years old", None, {"gender": "woman", "marital": "widowed", "age": 65}),
    ("My age is forty two", None, {"age": 42}),
    ("I'm twenty-five", None, {"age": 25}),
    ("I am a hundred years old", None, {"age": 100}),
    ("उम्र अट्ठाईस", None, {"age": 28}),
    ("मेरी उमर बासठ साल है", None, {"age": 62}),
    ("నాకు డెబ్బై రెండేళ్లు", None, {"age": 72}),
    ("సుమారు నలభై ఐదేళ్లు ఉంటాయి", None, {"age": 45}),
    ("నా వయసు అరవై ఒకటి", None, {"age": 61}),
    ("ఇరవయ్యేళ్లు", None, {"age": 20}),
    ("ನನ್ನ ವಯಸ್ಸು ಅರವತ್ತೈದು", None, {"age": 65}),
    ("எனக்கு அறுபத்தஞ்சு வயசு", None, {"age": 65}),
    ("வயது நாற்பத்தி இரண்டு", None, {"age": 42}),
    ("എനിക്ക് അറുപത്തഞ്ചു വയസ്സ്", None, {"age": 65}),
    ("पैंसठ", "age", {"age": 65}),
    ("అరవై ఐదు", "age", {"age": 65}),
    ("one hundred", "age", {"age": 100}),
    # how long, in words
    ("मैं बीस साल से खेती कर रहा हूँ", None, {"occupation": "farmer", "gender": "man"}),
    ("खेती करते बीस साल हो गए", None, {"occupation": "farmer"}),
    ("వ్యవసాయం మొదలుపెట్టి ఇరవై ఏళ్లయింది", None, {"occupation": "farmer"}),
    ("I started farming twenty years back", None, {"occupation": "farmer"}),
    # someone else's age, in words
    ("my parents are seventy years old", None, {}),
    ("मेरा बच्चा बारह साल का है", None, {}),
    ("మా పాపకు పదిహేనేళ్లు", None, {}),
    ("పాపం, నాకు డెబ్బై ఏళ్లు", None, {"age": 70}),
    ("my daughter is five", None, {"girl_child": True}),
    ("I am twenty five with a daughter", None, {"age": 25, "girl_child": True}),
    # cities outside Telangana and Andhra Pradesh
    ("We're from Patna", None, {"state": "BR"}),
    ("selling chai near Nagpur station", None, {"occupation": "vendor", "state": "MH"}),
    ("लखनऊ में ठेले पर सब्ज़ी बेचती हूँ", None, {"occupation": "vendor", "state": "UP", "gender": "woman"}),
    ("నేను నాగ్‌పూర్‌లో ఉంటాను", None, {"state": "MH"}),
    ("ನಾನು ಬೆಂಗಳೂರಿನಲ್ಲಿದ್ದೇನೆ", None, {"state": "KA"}),
    ("நான் ஈரோட்டில் இருக்கேன்", None, {"state": "TN"}),
    ("திருப்பத்தூர்", None, {"state": "TN"}),  # not Tirupati, in Andhra Pradesh
    ("நான் திருப்பதியில் இருக்கேன்", None, {"state": "AP"}),
    ("ഞാൻ കോഴിക്കോട്ട് താമസിക്കുന്നു", None, {"state": "KL"}),
    ("I live with my son in Pune", None, {"state": "MH"}),
    ("Pune", "state", {"state": "MH"}),
    # a city never outranks a state or a Telugu-state town, and cities in two states settle nothing
    ("My son works in Pune, we live in Warangal", None, {"state": "TS"}),
    ("I'm from Kerala, studying in Pune", None, {"state": "KL"}),
    ("I'm from Patna, now in Nagpur", None, {}),
    ("मेरा बेटा पुणे में काम करता है", None, {}),
    # words that only look like a city, names two states share, and things named after a city
    ("मेरा बेटा चला गया", None, {}),
    ("मुझे कोटा चाहिए", None, {}),
    ("किसी भी सूरत में", None, {}),
    ("ಚೆನ್ನಾಗಿದೆ", None, {}),
    ("ఆగ్రహం", None, {}),
    ("എനിക്ക് ആഗ്രഹം ഉണ്ട്", None, {}),
    ("I live in Aurangabad", None, {}),
    ("I live in Udaipur", None, {}),
    ("I sell Mysore pak", None, {}),
    ("मैं शिमला मिर्च बेचता हूँ", None, {"gender": "man"}),
    ("I have an account in Bank of Mysore", None, {}),
    ("నాకు జైపూర్ ఫుట్ ఉంది", None, {}),
    ("నేను నాగ్‌పూర్‌లో రోడ్డు పక్కన కూరగాయలు అమ్ముతాను", None, {"occupation": "vendor", "state": "MH"}),
    ("मैं मुंबई फुटपाथ पर रहता हूँ", None, {"state": "MH", "gender": "man"}),
    # a mother's own age beside her baby, and how old a house is
    ("I am pregnant with my first baby at age twenty five", None, {"pregnant": True, "gender": "woman", "age": 25}),
    ("my baby is 1 year old", None, {}),
    ("मेरा घर बीस साल पुराना है", None, {}),
    # how long is not how old
    ("I have been farming for 10 years", None, {"occupation": "farmer"}),
    ("मैं 10 साल से खेती कर रहा हूँ", None, {"occupation": "farmer", "gender": "man"}),
    ("10 సంవత్సరాలుగా వ్యవసాయం చేస్తున్నాను", None, {"occupation": "farmer"}),
    ("I am 35 years old and have been farming for 10 years", None, {"occupation": "farmer", "age": 35}),
    ("मैं 45 साल का हूँ", None, {"age": 45, "gender": "man"}),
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
    # two ages joined by "and" are both the children's
    ("my kids are twelve and fifteen years old", None, {}),
    ("I am forty and my kids are twelve and fifteen years old", None, {"age": 40}),
    ("मेरे बच्चे बारह और पंद्रह साल के हैं", None, {}),
    # Guntur begins like "gunta" and Hazaribagh like "thousand"
    ("నా వయసు ముప్పై ఐదు గుంటూరు", None, {"age": 35, "state": "AP"}),
    ("उम्र पैंतीस हज़ारीबाग", None, {"age": 35, "state": "JH"}),
    ("రెండు గుంటలు", None, {"land_acres": 0.05}),
    # a sum of money or a unit that is not converted is no answer to "how many acres?"
    ("20 bighas", "land_acres", {}),
    # gender from a Hindi verb or a role, and nouns that only look like one
    ("मैं खेतों में मज़दूरी करती हूँ।", None, {"occupation": "other", "gender": "woman"}),
    ("मैं अन्नदाता हूँ", None, {}),
    ("मैं अस्पताल में भर्ती हूँ", None, {}),
    ("I'm her dad, a carpenter in Jaipur", None, {"occupation": "artisan", "state": "RJ", "gender": "man"}),
    ("Man, forty eight.", None, {"age": 48, "gender": "man"}),
    # what is said of a child or a wife is not said of the speaker
    ("My kid is a student and I drive an auto", None, {"occupation": "other"}),
    ("మా ఆవిడ గర్భిణి", None, {}),
    ("నేను రైతును కాదండీ, ఆటో నడుపుతాను", None, {"occupation": "other"}),
    ("2 lakh", "land_acres", {}),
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

    def test_every_city_is_found_as_its_state(self):
        for state in STATES:
            for name in state.get("cities", []):
                with self.subTest(city=name):
                    self.assertEqual(find_state(fold(name), STATES), state["id"])

    def test_a_place_after_a_number_is_not_taken_for_land_or_money(self):
        names = [name for state in STATES
                 for name in (*(state[lang] for lang in LANGUAGES), *state["also"], *state.get("cities", []))]
        for name in names + [name for places in PLACES.values() for name in places]:
            with self.subTest(place=name):
                said = understand(f"35 {name}", STATES, "age")
                self.assertEqual((said.get("age"), said.get("land_acres")), (35, None))

    def test_no_city_is_listed_for_two_states(self):
        listed = [fold(name) for state in STATES for name in state.get("cities", [])]
        self.assertEqual([name for name, count in Counter(listed).items() if count > 1], [])


class FarmLabour(unittest.TestCase):
    """Working on other people's land is not farming, so no crop insurance or farm loan comes with it."""

    def test_labourers_and_maids(self):
        for sentence in ("I am a farm labourer", "I am an agricultural labourer", "నేను వ్యవసాయ కూలీని",
                         "நான் விவசாயக் கூலி", "naan vivasaya kooli", "I clean houses"):
            with self.subTest(sentence=sentence):
                self.assertEqual(understand(sentence, STATES).get("occupation"), "other")

    def test_a_farmer_who_also_labours_is_still_a_farmer(self):
        said = understand("I am a farmer and also work as a farm labourer", STATES)
        self.assertEqual(said.get("occupation"), "farmer")


class NumbersInWords(unittest.TestCase):
    """Every number from 11 to 99, however it is said, becomes that number in figures."""

    def check(self, said, number):
        with self.subTest(said=said):
            self.assertEqual(_number_words(fold(said), False), str(number))

    def test_one_word_numbers(self):
        for word, number in SPOKEN.items():
            self.check(word, number)

    def test_hindi_has_every_number(self):
        hindi = {number for word, number in SPOKEN.items() if "\u0900" <= word[0] <= "\u097f"}
        self.assertEqual(hindi, set(range(11, 100)))

    def test_two_word_numbers(self):
        for tens, ones, expected in (("eighty", "nine", 89), ("forty", "one", 41), ("ఇరవై", "ఒకటి", 21),
                                     ("తొంభై", "తొమ్మిది", 99), ("அறுபத்தி", "ஐந்து", 65), ("അറുപത്തി", "അഞ്ച്", 65)):
            self.check(f"{tens} {ones}", expected)

    def test_everyday_spoken_forms(self):
        for said, number in (("ఇరవై ఒక్కటి", 21), ("இருவத்தி ஒண்ணு", 21), ("இருவத்தஞ்சு", 25), ("முப்பத்தொண்ணு", 31)):
            self.check(said, number)


class TypedInEnglishLetters(unittest.TestCase):
    """Hindi, Telugu, Tamil, Kannada and Malayalam as people type them on an English keyboard."""

    def test_common_words(self):
        for sentence, expected in (
            ("mere pati guzar gaye, meri umar 50 saal hai", {"age": 50, "gender": "woman", "marital": "widowed"}),
            ("mere pati guzar gaye main 50 saal ki hoon", {"age": 50, "gender": "woman", "marital": "widowed"}),
            ("mai ek vidhwa hu, umar 55 saal, bihar se", {"age": 55, "state": "BR", "gender": "woman", "marital": "widowed"}),
            ("meri beti 6 saal ki hai", {"girl_child": True}),
            ("hum majdoor hai, zameen nahi hai", {"occupation": "other", "land_acres": 0, "land_owned": False}),
            ("main kisan nahi hoon, main darzi hoon", {"occupation": "artisan"}),
            ("naan oru vivasayi, Tamil Nadu", {"occupation": "farmer", "state": "TN"}),
            ("nanu raitha, karnataka", {"occupation": "farmer", "state": "KA"}),
            ("njan oru karshakan aanu, Kerala", {"occupation": "farmer", "state": "KL"}),
            ("naaku 3 ekarala polam undi, nenu rythu ni, Andhra lo untaanu",
             {"occupation": "farmer", "land_acres": 3, "state": "AP"}),
            ("nenu vidyarthini ni, naaku 19 years", {"occupation": "student", "age": 19, "gender": "woman"}),
            ("I work on other people fields", {"occupation": "other"}),
            ("farmer, 1 hectare, UP", {"occupation": "farmer", "land_acres": 2.47, "state": "UP"}),
            ("62, TS", {"state": "TS"}),
        ):
            with self.subTest(sentence=sentence):
                self.assertEqual(understand(sentence, STATES), expected)

    def test_look_alikes_are_left_alone(self):
        for sentence, field in (
            ("mera pati gujarat mein kaam karta hai", "marital"),  # her husband is in Gujarat
            ("en kanavar irandu velai seyraar", "marital"),  # irandu is "two"
            ("en kanavar Sethuraman", "marital"),
            ("I want to meet my MP", "state"),
            ("please sign up for me", "state"),
            ("mujhe 10 saal ka loan chahiye", "age"),
            ("main 5 saal se kisan hoon", "age"),
            ("mera beta 15 saal ka hai", "age"),
            ("mera beta padh raha hai", "occupation"),
            ("my kid is a student near main road", "occupation"),
            ("I like raita", "occupation"),
            ("meri bahu garbhvati hai", "pregnant"),
            ("hello how are you", "state"),
        ):
            with self.subTest(sentence=sentence):
                self.assertNotIn(field, understand(sentence, STATES))


class Work(unittest.TestCase):
    def check(self, occupation, *sentences, pending=None):
        for sentence in sentences:
            with self.subTest(sentence=sentence):
                self.assertEqual(understand(sentence, STATES, pending).get("occupation"), occupation)

    def test_running_the_home_answers_the_work_question(self):
        self.check("other", "housewife", "house wife", "I am a homemaker", "गृहिणी", "मैं घर संभालती हूँ",
                   "నేను గృహిణిని", "இல்லத்தரசி", "ಗೃಹಿಣಿ", "വീട്ടമ്മ", pending="occupation")
        self.check("farmer", "I am a housewife but I also do farming")
        self.check(None, "My wife is a housewife", "I am not a housewife", "నేను గృహిణిని కాదు")

    def test_a_relatives_job_is_not_the_speakers(self):
        self.check("artisan", "My husband is a farmer, I am a tailor", "my husband is a farmer I am a tailor",
                   "मेरे पति किसान हैं, मैं सिलाई करती हूँ", "నా భర్త రైతు, నేను టైలర్ పని చేస్తాను",
                   "என் கணவர் விவசாயி, நான் தையல் வேலை செய்கிறேன்", "ನನ್ನ ಗಂಡ ರೈತ, ನಾನು ಟೈಲರ್",
                   "എന്റെ ഭർത്താവ് കർഷകനാണ്, ഞാൻ തയ്യൽ ചെയ്യുന്നു", "mere pati kisan hai main darzi hoon")
        self.check("other", "My husband is a farmer and I am a housewife")
        self.check(None, "My husband is a farmer", "My husband is a tailor", "I am a farmer's wife",
                   "मेरे माता पिता खेती करते हैं", "నా భర్త రైతు", "my brothers are farmers")

    def test_work_shared_with_a_relative_stays_the_speakers(self):
        self.check("farmer", "Me and my wife farm on leased land", "My husband and I are farmers",
                   "I work on my husband's farm", "I help my husband with farming", "I farm my father's land",
                   "मैं और मेरी पत्नी खेती करते हैं", "मेरे पति के साथ खेती करती हूँ", "నా భర్తతో వ్యవసాయం చేస్తాను",
                   "நானும் என் மனைவியும் விவசாயம் செய்கிறோம்", "ഞാനും ഭാര്യയും കൃഷി ചെയ്യുന്നു",
                   "అక్కడ వ్యవసాయం చేస్తాను")
        self.check("artisan", "I am a single mother doing tailoring",
                   "my husband sells tea. I am a tailor near the main road")

    def test_work_that_is_not_guessed(self):
        # Either answer could cost a loan they qualify for, so the app asks.
        self.check(None, "I am a weaver", "I am a fisherman", "I am a milkman", "I run a small kirana shop")
        self.check("artisan", "I am a coir weaver")
        self.check("student", "I am a college girl")


class ChildrenAndRelatives(unittest.TestCase):
    """A child's age, job or condition is not the speaker's, and naming a child takes nothing from them."""

    def test_a_childs_age_is_not_the_speakers(self):
        for sentence in (
            "I am a widow with a 4 year old daughter I live in Kerala",
            "My husband died last year, I have two daughters aged 4 and 7, I live in Karnataka",
            "I have two sons aged 5 and 8", "I have two daughters who are 4 and 7 years old",
            "I am a farmer with a 5 year old son", "I am a tailor with a 10 year old daughter",
            "My daughter, 4 years old, needs a scheme", "I have a 3 year old", "I have two children, 12 and 15 years old",
            "I am looking after my 70 year old mother", "I am a widow with a 30 year old son",
            "என் மகளுக்கு 4 வயது", "என் மகனுக்கு 5 வயது", "என் மகளுக்கு 10 வயது, நான் விதவை",
            "నేను 5 ఏళ్ల బాబు తల్లిని", "నాకు 30 ఏళ్ల కొడుకు ఉన్నాడు", "എനിക്ക് 4 വയസ്സുള്ള ഒരു മകളുണ്ട്",
            "मेरी दो बेटियों की उम्र 4 और 7 साल है",
        ):
            with self.subTest(sentence=sentence):
                self.assertNotIn("age", understand(sentence, STATES))

    def test_the_speakers_own_age_is_still_read(self):
        for sentence, age in (
            ("I am 30 and my daughter is 4 years old", 30),
            ("I am a 30 year old mother of two", 30),
            ("I am a widow with a small son, age 30", 30),
            ("I am pregnant, 24, from Hyderabad", 24),
            ("farmer, 45, Guntur", 45),
            ("நான் ஒரு விதவை என் மகளுக்கு 6 வயது என் வயது 32", 32),
            ("ನಾನು ವಿಧವೆ ನನಗೆ 4 ವರ್ಷದ ಮಗಳಿದ್ದಾಳೆ ನನ್ನ ವಯಸ್ಸು 30", 30),
            ("ഞാൻ വിധവയാണ് എനിക്ക് 4 വയസ്സുള്ള മകളുണ്ട് എനിക്ക് 30 വയസ്സ്", 30),
            ("I am 10 years old", 10),
        ):
            with self.subTest(sentence=sentence):
                self.assertEqual(understand(sentence, STATES).get("age"), age)

    def test_a_widow_with_children_is_still_a_widow(self):
        for sentence in (
            "I am a widow with a daughter", "I am a widow with a 4 year old daughter I live in Kerala",
            "widow with a small son, age 30", "I am a widowed mother", "I'm a widow having two kids",
            "நான் ஒரு விதவை என் மகளுக்கு 6 வயது என் வயது 32",
            "ನಾನು ವಿಧವೆ ನನಗೆ 4 ವರ್ಷದ ಮಗಳಿದ್ದಾಳೆ ನನ್ನ ವಯಸ್ಸು 30",
            "ഞാൻ വിധവയാണ് എനിക്ക് 4 വയസ്സുള്ള മകളുണ്ട് എനിക്ക് 30 വയസ്സ്",
        ):
            with self.subTest(sentence=sentence):
                said = understand(sentence, STATES)
                self.assertEqual((said.get("gender"), said.get("marital")), ("woman", "widowed"))

    def test_someone_elses_widowhood_disability_or_denial_is_not_taken(self):
        for sentence, field in (
            ("My mother is a widow with a daughter", "marital"), ("I live with my widowed mother", "marital"),
            ("मैं विधवा बहन के साथ रहता हूं", "marital"), ("I am a widow's son", "marital"),
            ("I am not a widow", "marital"), ("నేను వితంతువును కాదు", "marital"), ("ഞാൻ വിധവയല്ല", "marital"),
            ("my child is disabled", "disability"), ("I have a disabled child", "disability"),
            ("I have a son who is disabled", "disability"), ("நான் பெண் குழந்தைக்கு தந்தை", "gender"),
        ):
            with self.subTest(sentence=sentence):
                self.assertNotIn(field, understand(sentence, STATES))

    def test_a_child_is_still_noticed(self):
        for sentence in ("I have two daughters aged 4 and 7", "என் மகளுக்கு 4 வயது", "എനിക്ക് 4 വയസ്സുള്ള ഒരു മകളുണ്ട്",
                         "मेरी दो बेटियों की उम्र 4 और 7 साल है", "నా కూతురికి 4 ఏళ్ళు"):
            with self.subTest(sentence=sentence):
                self.assertIs(understand(sentence, STATES).get("girl_child"), True)

    def test_a_married_daughter_is_not_a_girl_under_ten(self):
        for sentence in ("Age 62, daughter married", "my daughter is getting married", "मेरी बेटी की शादी है",
                         "నా కూతురి పెళ్లి", "என் மகளுக்கு திருமணம்"):
            with self.subTest(sentence=sentence):
                self.assertNotIn("girl_child", understand(sentence, STATES))
        self.assertIs(understand("I am married with a daughter", STATES).get("girl_child"), True)

    def test_not_pregnant_is_not_asking_about_maternity(self):
        for sentence in ("I am not pregnant", "నేను గర్భిణిని కాదు"):
            with self.subTest(sentence=sentence):
                self.assertIs(understand(sentence, STATES).get("pregnant"), False)
                self.assertIsNone(need(sentence))


class UnlistedWork(unittest.TestCase):
    """Work the app has no option for is heard, so the page can ask which option is closest."""

    def test_unlisted_work_is_noticed_and_not_guessed(self):
        for sentence in ("I am a weaver", "I am a handloom weaver from Dharmavaram", "I am a milkman",
                         "I run a small kirana shop", "I am a fisherman", "मैं बुनकर हूं", "నేను చేనేత పని చేస్తాను"):
            with self.subTest(sentence=sentence):
                self.assertTrue(unlisted_work(sentence))
                self.assertNotIn("occupation", understand(sentence, STATES))

    def test_listed_work_and_other_peoples_work_are_not_unlisted(self):
        for sentence in ("I am a farmer", "I am a tailor", "I am a coir weaver", "my father is a weaver",
                         "I want a loan"):
            with self.subTest(sentence=sentence):
                self.assertFalse(unlisted_work(sentence) and "occupation" not in understand(sentence, STATES))

    def test_growing_crops_is_farming(self):
        self.assertEqual(understand("I grow rice", STATES).get("occupation"), "farmer")


class EverydayWords(unittest.TestCase):
    def test_woman_or_man_answered_in_everyday_words(self):
        for reply, gender in (("aadmi", "man"), ("mard", "man"), ("मर्द", "man"), ("అబ్బాయిని", "man"),
                              ("ladki", "woman"), ("aurat", "woman"), ("అమ్మాయిని", "woman")):
            with self.subTest(reply=reply):
                self.assertEqual(understand(reply, STATES, "gender"), {"gender": gender})


class Needs(unittest.TestCase):
    """What someone asks for, when they say that in place of who they are."""

    def test_asking_in_six_languages(self):
        for wanted, sentences in (
            ("loan", ("I need a loan", "नया धंधा शुरू करने के लिए मदद", "నాకు లోన్ కావాలి", "எனக்கு கடன் வேண்டும்",
                      "ನನಗೆ ಸಾಲ ಬೇಕು", "എനിക്ക് വായ്പ വേണം")),
            ("pension", ("पेंशन चाहिए", "old age pension", "I am a senior citizen", "పెన్షన్ ఎలా వస్తుంది")),
            ("house", ("पक्का घर चाहिए", "ఇల్లు కావాలి", "வீடு வேண்டும்")),
            ("food", ("How do I get a ration card?", "ration card")),
            ("gas", ("free gas connection",)),
            ("study", ("scholarship for my son", "कल्याण छात्रवृत्ति")),
            ("health", ("I need help for an operation", "आयुष्मान कार्ड", "health insurance")),
            ("farm", ("crop insurance",)),
            ("maternity", ("I am pregnant",)),
            ("bus", ("free bus",)),
        ):
            for sentence in sentences:
                with self.subTest(sentence=sentence):
                    self.assertEqual(need(sentence), wanted)

    def test_saying_who_you_are_is_not_asking(self):
        for sentence in ("I am a farmer in Telangana", "मैं घर संभालती हूँ", "I drive a bus", "I have a white ration card",
                         "I do not need a loan", "लोन नहीं चाहिए", "అప్పుడు నేను రైతును",
                         "I am 35 years old and I live in my own house in Warangal",
                         "I am a health worker", "I work in a hospital", "I am sick of waiting"):
            with self.subTest(sentence=sentence):
                self.assertIsNone(need(sentence))

    def test_illness_at_home_asks_for_health_schemes(self):
        for sentence in ("My father needs heart surgery and we cannot pay", "my mother is sick",
                         "my wife needs an operation", "I need dialysis", "we can't afford the hospital",
                         "मेरी माँ बीमार है", "मेरे पिताजी के दिल का ऑपरेशन होना है", "అస్పత్రికి డబ్బులు లేవు, ఆపరేషన్ చేయాలి",
                         "మా నాన్నకు గుండె ఆపరేషన్ చేయాలి", "அப்பாவுக்கு இதய அறுவை சிகிச்சை செய்யணும்",
                         "ನನ್ನ ತಂದೆಗೆ ಹೃದಯ ಆಪರೇಷನ್ ಮಾಡಬೇಕು", "അച്ഛന് ഹൃദയ ശസ്ത്രക്രിയ വേണം"):
            with self.subTest(sentence=sentence):
                self.assertEqual(need(sentence), "health")


class SayingYouStudy(unittest.TestCase):
    """The ways people say they are studying, without using the word "student"."""

    def test_the_speaker_is_studying(self):
        for sentence in ("I'm a 19 year old girl studying in college in Kerala", "I go to college",
                         "I am in 12th class", "I am in 12th", "I'm in class 10", "I am in college",
                         "I am in twelfth standard", "I am 17 and studying in school",
                         "im studying in 10th standard in Telangana"):
            with self.subTest(sentence=sentence):
                self.assertEqual(understand(sentence, STATES).get("occupation"), "student")

    def test_somebody_else_is_studying_or_it_is_over(self):
        for sentence in ("My son is studying in college", "I am a widow with a daughter studying in college",
                         "I am a farmer and my daughter is in 12th class", "my son is 19 and studying in college",
                         "I go to school to drop my child", "I am in 2nd floor", "I am not studying in college",
                         "I stopped studying in class 8", "I am a mother of two studying in school",
                         "I am in College Road", "I teach children studying in school",
                         "I am in class 4 government job", "I am in grade 2 pay scale",
                         "I go to school every day to drop my son", "I am in school waiting to pick up my kid",
                         "I am happy she is studying in college", "I am a parent of a boy studying in class 5",
                         "I am doing college canteen work"):
            with self.subTest(sentence=sentence):
                self.assertNotEqual(understand(sentence, STATES).get("occupation"), "student")


class EverydayTroubles(unittest.TestCase):
    """The indirect ways people say what has happened to them."""

    def test_what_is_read(self):
        for field, value, sentences in (
            ("pregnant", True, ("I am expecting my first baby", "I'm expecting", "I am going to have a baby",
                                "मैं माँ बनने वाली हूँ", "నేను కడుపుతో ఉన్నాను", "நான் மாசமா இருக்கேன்",
                                "ನಾನು ಬಸುರಿ", "ഞാൻ അമ്മയാകാൻ പോകുന്നു")),
            ("lpg", False, ("we cook on firewood, no gas at home", "there is no gas in our house",
                            "हमारे घर में गैस नहीं है", "మా ఇంట్లో గ్యాస్ లేదు", "எங்க வீட்டுல கேஸ் இல்ல",
                            "ನಮ್ಮ ಮನೆಯಲ್ಲಿ ಗ್ಯಾಸ್ ಇಲ್ಲ", "വീട്ടിൽ ഗ്യാസ് ഇല്ല")),
            ("occupation", "other", ("I lost my job", "I have just lost my job", "I don't have any work",
                                     "मेरी नौकरी चली गई", "मेरे पास काम नहीं है", "నా ఉద్యోగం పోయింది",
                                     "எனக்கு வேலை இல்லை", "ನನಗೆ ಕೆಲಸ ಇಲ್ಲ", "എനിക്ക് ജോലി ഇല്ല")),
            ("disability", True, ("one of my legs does not work", "my right hand is paralysed", "I cannot see at all",
                                  "I lost my leg in an accident", "मेरा एक पैर काम नहीं करता",
                                  "నా కాలు పని చేయదు", "என் ஒரு கால் வேலை செய்யாது",
                                  "ನನ್ನ ಕಾಲು ಕೆಲಸ ಮಾಡಲ್ಲ", "എന്റെ ഒരു കാൽ പ്രവർത്തിക്കുന്നില്ല")),
            ("marital", "widowed", ("मेरे पति अब नहीं रहे", "मेरे पति को गुज़रे दो साल हो गए", "my husband is not alive",
                                    "my late husband was a driver", "என் வீட்டுக்காரர் இப்போ இல்ல")),
        ):
            for sentence in sentences:
                with self.subTest(sentence=sentence):
                    self.assertEqual(understand(sentence, STATES).get(field), value)

    def test_what_is_asked_for(self):
        for wanted, sentences in (
            ("house", ("our house fell down in the rain", "my roof collapsed", "a tree fell on our house",
                       "बारिश में हमारा घर गिर गया", "వర్షంలో మా ఇల్లు కూలిపోయింది",
                       "மழையில எங்க வீடு இடிஞ்சு விழுந்துடுச்சு", "ಮಳೆಗೆ ನಮ್ಮ ಮನೆ ಕುಸಿದಿದೆ",
                       "മഴയിൽ ഞങ്ങളുടെ വീട് തകർന്നു")),
            ("gas", ("we cook on firewood, no gas at home", "we cook with wood")),
            ("study", ("I finished 10th and want to study further", "मैं आगे पढ़ना चाहती हूँ",
                       "నాకు ఇంకా చదవాలని ఉంది", "நான் மேல படிக்கணும்")),
            ("loan", ("I want money to start a tailoring shop", "दुकान खोलने के लिए पैसे चाहिए")),
        ):
            for sentence in sentences:
                with self.subTest(sentence=sentence):
                    self.assertEqual(need(sentence), wanted)

    def test_look_alikes(self):
        for field, sentences in (
            ("pregnant", ("I am expecting some help", "my wife is expecting a baby", "ఆకలి కడుపుతో ఉన్నాము",
                          "நான் இங்க ஒரு மாசமா இருக்கேன்", "மாசமா இருக்கு, கரண்ட் இல்ல")),
            ("lpg", ("I have gas trouble", "पेट में गैस बनती है", "there is no gas left in the cylinder")),
            ("occupation", ("my son lost his job", "I don't have a job card", "my husband has no work")),
            ("disability", ("I cannot see the schemes", "I cannot hear you", "I cannot hear.", "my father cannot walk",
                            "my leg is paining after work", "polio drops for my baby", "our centre has polio drops",
                            "the hand pump in our village does not work", "हाथ पंप काम नहीं कर रहा",
                            "என் கை பம்ப் வேலை செய்யல", "ನನ್ನ ಕೈ ಪಂಪ್ ಕೆಲಸ ಮಾಡಲ್ಲ",
                            "എന്റെ കൈ പമ്പ് പ്രവർത്തിക്കുന്നില്ല")),
            ("marital", ("my husband is not at home", "पति घर पर नहीं रहते", "मेरे पति गुजरात में काम करते हैं")),
        ):
            for sentence in sentences:
                with self.subTest(sentence=sentence):
                    self.assertNotIn(field, understand(sentence, STATES))
        for sentence in ("I fell down at home", "I don't want to study further", "मैं घर पर गिर गया",
                         "at home my father fell down", "घर जाते समय मैं गिर गया", "मैं छत पर से गिर गया",
                         "ನಾನು ಮನೆ ಹತ್ತಿರ ಬಿದ್ದೆ", "வீடு பக்கம் விழுந்துட்டேன்", "I would like to study the schemes"):
            with self.subTest(sentence=sentence):
                self.assertNotIn(need(sentence), ("house", "study"))

    def test_the_way_people_really_talk(self):
        for field, value, sentences in (
            ("marital", "widowed", ("My mister expired before Deepavali", "मेरे आदमी को गुज़रे साल भर हो गया")),
            ("lost_earner", True, ("My mister expired, only he was earning", "मेरे आदमी गुज़र गए, कमाने वाले वही थे",
                                   "என் வீட்டுக்காரர் தவறிட்டாரு, அவர் சம்பாத்தியத்துல தான் குடும்பம் ஓடிச்சு")),
            ("girl_child", True, ("I am left with two little girls", "ரெண்டு சின்ன பொண்ணுங்க இருக்காங்க")),
            ("pregnant", True, ("I am in the family way", "मेरा आठवाँ महीना चल रहा है", "എനിക്കിപ്പോൾ ആറാം മാസമാണ്")),
            ("occupation", "other", ("I am sitting at home since three months", "I am not able to go for coolie work now",
                                     "I do food delivery on my own bike",
                                     "இனிமே வேலைக்கு போக முடியல", "ഇനി പണിക്ക് പോകാൻ വയ്യ")),
            ("occupation", "student", ("I cleared 12th and got BSc Nursing seat",)),
            ("occupation", "vendor", ("ரோட்டோரமா பூ வித்து தான் பொழப்பு ஓடுது",)),
            ("occupation", "farmer", ("ನಾವು ಕಬ್ಬು ಬೆಳೀತೀವಿ",)),
            ("disability", True, ("After the stroke my left side is not working", "ನನ್ನ ಬಲಗೈ ಹೋಯ್ತು")),
            ("lpg", False, ("घर में गैस का कनेक्शन नहीं है",)),
        ):
            for sentence in sentences:
                with self.subTest(sentence=sentence):
                    self.assertEqual(understand(sentence, STATES).get(field), value)
        for wanted, sentences in (
            ("maternity", ("For delivery expenses any government help is there?", "కాన్పు ఖర్చులకి ఏదైనా పథకం ఉందా?")),
            ("house", ("Half of our roof came down in the rain", "Anything is there to repair the house?",
                       "వానలకి ఇంటి గోడ కూలిపోయింది")),
            ("food", ("even for rice we are struggling", "दो महीने से अनाज नहीं मिल रहा")),
            ("farm", ("For seeds and all, anything is there for farmers?", "విత్తనాలకి ఏమైనా వస్తుందా?",
                      "ಬೋರ್‌ವೆಲ್ ಹಾಕಿಸೋಕೆ ಸಹಾಯ ಸಿಗುತ್ತಾ?")),
            ("pension", ("is there any monthly money I can get?", "महीने-महीने कुछ पैसा मिल सकता है क्या?",
                         "மாசாமாசம் ஏதாவது உதவி கிடைக்குமா?", "ತಿಂಗಳಿಗೆ ಏನಾದರೂ ದುಡ್ಡು ಬರುತ್ತಾ?")),
            ("gas", ("घर में गैस का कनेक्शन नहीं है, कनेक्शन कैसे मिलेगा?",)),
            ("bus", ("I go to the hospital twice a week, is there a free bus pass?",)),
            ("health", ("మందులకే డబ్బులు సరిపోవట్లేదు", "എനിക്ക് മരുന്ന് വാങ്ങാൻ സഹായം കിട്ടുമോ?")),
        ):
            for sentence in sentences:
                with self.subTest(sentence=sentence):
                    self.assertEqual(need(sentence), wanted)

    def test_other_people_stay_other_people(self):
        for field, sentences in (
            ("marital", ("I am asking for the aunty next door. Her husband passed away, how can she apply for widow pension?",
                         "her husband died last year", "my friend's husband is no more", "उनके पति गुज़र गए",
                         "आंटी के पति नहीं रहे")),
            ("age", ("మా పక్కింటి అవ్వకి ఎనభై ఏళ్ళు, ఆమెకి పెన్షన్ ఎలా పెట్టించాలి?", "the aunty next door is 80 years old")),
            ("occupation", ("മോൾ കോളേജിൽ പഠിക്കുന്നു", "my husband cannot go to work")),
            ("girl_child", ("my daughter is in second year engineering", "my daughter has a job in Pune")),
            ("lost_earner", ("only he was earning but now he has lost his job",)),
        ):
            for sentence in sentences:
                with self.subTest(sentence=sentence):
                    self.assertNotIn(field, understand(sentence, STATES))
        for sentence in ("I am a house wife, what can I get?", "என் வீட்டுக்காரர் பத்தி எப்படி கேக்கறது"):
            with self.subTest(sentence=sentence):
                self.assertNotEqual(need(sentence), "house")
        self.assertTrue(unlisted_work("నేను మగ్గం నేస్తాను"))  # weaving is named work the choices leave out
        self.assertIsNone(need("என் வருமானம் மாதம் ஐயாயிரம் ரூபாய்"))  # "income", not "will it come?"

    def test_words_that_only_sound_alike(self):
        for wanted, sentences in (
            (None, ("I left my home and came down here for work", "I repair home appliances for a living",
                    "పురుగు మందుల ఖర్చు ఎక్కువైంది", "मैं खादी बुनता हूँ, कोई योजना है?")),
            ("loan", ("I pay monthly money to the lender, can I get a loan?", "हर महीने पैसे देने पड़ते हैं, लोन कैसे मिलेगा",
                      "మందుల షాప్ పెట్టడానికి లోన్ కావాలి", "I want to open a medicine shop, I need a loan")),
            ("farm", ("பூச்சி மருந்து வாங்க உதவி வேண்டும்", "कीटनाशक दवा के लिए मदद चाहिए")),
        ):
            for sentence in sentences:
                with self.subTest(sentence=sentence):
                    self.assertEqual(need(sentence), wanted)
        self.assertNotEqual(need("I fell at home and now I can't do anything"), "house")
        for key, sentence in (
            ("occupation", "I am sitting at home and studying for my exams"),
            ("occupation", "my mister is not able to go for work"),
            ("occupation", "I cannot do anything now, the office people are not listening"),
            ("girl_child", "my daughter is in the family way"),
            ("girl_child", "என் மகள் மாசமா இருக்கா"),
        ):
            with self.subTest(sentence=sentence):
                self.assertNotIn(key, understand(sentence, STATES))


if __name__ == "__main__":
    unittest.main()
