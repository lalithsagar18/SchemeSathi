"""Picks out what a sentence says about the speaker, in English, Hindi, Telugu,
Kannada, Tamil or Malayalam.

This is pattern matching, not a language model: it knows the words listed here.
backend/ai.py can ask Claude instead when an API key is configured.
"""

import re
import unicodedata
from functools import lru_cache

LANGUAGES = ("en", "hi", "te", "kn", "ta", "ml")
ACRES_PER_HECTARE = 2.471
GUNTAS_PER_ACRE = 40
CENTS_PER_ACRE = 100

# Devanagari, Telugu, Kannada, Tamil and Malayalam digits become 0-9.
_DIGITS = {base + n: str(n) for base in (0x0966, 0x0C66, 0x0CE6, 0x0BE6, 0x0D66) for n in range(10)}
# Malayalam's final consonants can arrive spelled two ways; keep the single letters.
_CHILLU = {"ണ": "ൺ", "ന": "ൻ", "ര": "ർ", "ല": "ൽ", "ള": "ൾ", "ക": "ൿ"}


def _plain(text):
    """NFC without the nukta and joiners, so both spellings of a word match."""
    text = unicodedata.normalize("NFC", text)
    text = re.sub("([ണനരലളക])\u0d4d\u200d", lambda m: _CHILLU[m[1]], text)
    return text.replace("\u093c", "").replace("\u200c", "").replace("\u200d", "")


def fold(text):
    text = _plain(text).translate(_DIGITS)
    return text.replace("\u00a0", " ").replace("\u2019", "'").lower()


def _words(pattern):
    # ASCII classes: \b and \w would otherwise split Indian words at their vowel signs.
    return re.compile(_plain(pattern), re.ASCII)


# Indian words take endings, so these only insist on where a word starts.
_HI = r"(?<![\u0900-\u097f])"
_TE = r"(?<![\u0c00-\u0c7f])"
_KN = r"(?<![\u0c80-\u0cff])"
_TA = r"(?<![\u0b80-\u0bff])"
_ML = r"(?<![\u0d00-\u0d7f])"

NUMBER_WORDS = {_plain(word): number for word, number in {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5,
    "छह": 6, "सात": 7, "आठ": 8, "नौ": 9, "दस": 10,
    "आधा": 0.5, "आधे": 0.5, "डेढ": 1.5, "ढाई": 2.5,
    "ఒక": 1, "ఒకటి": 1, "రెండు": 2, "మూడు": 3, "నాలుగు": 4, "ఐదు": 5, "అయిదు": 5,
    "ఆరు": 6, "ఏడు": 7, "ఎనిమిది": 8, "తొమ్మిది": 9, "పది": 10,
    "అర": 0.5, "ఒకటిన్నర": 1.5, "రెండున్నర": 2.5,
    "ಒಂದು": 1, "ಎರಡು": 2, "ಮೂರು": 3, "ನಾಲ್ಕು": 4, "ಐದು": 5,
    "ಆರು": 6, "ಏಳು": 7, "ಎಂಟು": 8, "ಒಂಬತ್ತು": 9, "ಹತ್ತು": 10,
    "ಅರ್ಧ": 0.5, "ಒಂದೂವರೆ": 1.5, "ಎರಡೂವರೆ": 2.5,
    "ஒரு": 1, "ஒன்று": 1, "இரண்டு": 2, "ரெண்டு": 2, "மூன்று": 3, "மூணு": 3, "நான்கு": 4, "நாலு": 4,
    "ஐந்து": 5, "அஞ்சு": 5, "ஆறு": 6, "ஏழு": 7, "எட்டு": 8, "ஒன்பது": 9, "ஒம்பது": 9, "பத்து": 10,
    "அரை": 0.5, "ஒன்றரை": 1.5, "ஒன்னரை": 1.5, "இரண்டரை": 2.5, "ரெண்டரை": 2.5,
    "ഒരു": 1, "ഒന്ന്": 1, "രണ്ട്": 2, "മൂന്ന്": 3, "നാല്": 4, "അഞ്ച്": 5,
    "ആറ്": 6, "ഏഴ്": 7, "എട്ട്": 8, "ഒമ്പത്": 9, "ഒൻപത്": 9, "പത്ത്": 10,
    "അര": 0.5, "ഒന്നര": 1.5, "രണ്ടര": 2.5,
}.items()}

# The southern languages often join the number to the word for acre: రెండు + ఎకరాలు -> రెండెకరాలు.
# (word start, {how the joined number begins: number}, rest of "acre", "acre" written on its own)
_JOINED_ACRES = [
    (_TE, {"ఒకటిన్నరె": 1.5, "రెండున్నరె": 2.5, "ఒకె": 1, "రెండె": 2, "మూడె": 3, "నాలుగె": 4, "ఐదె": 5, "అయిదె": 5,
           "ఆరె": 6, "ఏడె": 7, "ఎనిమిదె": 8, "తొమ్మిదె": 9, "పదె": 10}, "కర", "ఎకర"),
    (_KN, {"ಒಂದೂವರೆ": 1.5, "ಎರಡೂವರೆ": 2.5, "ಒಂದೆ": 1, "ಎರಡೆ": 2, "ಮೂರೆ": 3, "ನಾಲ್ಕೆ": 4, "ಐದೆ": 5,
           "ಆರೆ": 6, "ಏಳೆ": 7, "ಎಂಟೆ": 8, "ಒಂಬತ್ತೆ": 9, "ಹತ್ತೆ": 10}, "ಕರೆ", "ಎಕರೆ"),
    (_TA, {"ஒன்றரையே": 1.5, "ஒன்னரையே": 1.5, "இரண்டரையே": 2.5, "ரெண்டரையே": 2.5, "அரையே": 0.5, "ஒரே": 1, "ரெண்டே": 2, "இரண்டே": 2, "மூணே": 3, "மூன்றே": 3, "நாலே": 4,
           "அஞ்சே": 5, "ஆறே": 6, "ஏழே": 7, "எட்டே": 8, "பத்தே": 10}, "க்கர", "ஏக்கர"),
    (_ML, {"ഒന്നരയേ": 1.5, "രണ്ടരയേ": 2.5, "മൂന്നരയേ": 3.5, "അരയേ": 0.5, "ഒരേ": 1, "രണ്ടേ": 2, "മൂന്നേ": 3, "നാലേ": 4, "അഞ്ചേ": 5,
           "ആറേ": 6, "ഏഴേ": 7, "എട്ടേ": 8, "ഒമ്പതേ": 9, "പത്തേ": 10}, "ക്ക", "ഏക്ക"),
]

_UNITS = (r"(?:acres?|hectares?|gunt(?:a|ha)s?|cents?|एकड|हेक्टेयर|गुंठ|ఎకర|హెక్టార|గుంట|సెంట్"
          r"|ಎಕರೆ|ಎಕ್ರೆ|ಏಕರೆ|ಹೆಕ್ಟೇರ|ಗುಂಟೆ|ಸೆಂಟ|ஏக்கர|ஹெக்டேர|குண்ட|சென்ட|செண்ட|ഏക്ക|ഹെക്ട|ഗുണ്ട|സെന്റ)")


def _number_words(text, anywhere):
    """"two acres" -> "2 acres". With anywhere=True a bare "two" is converted too."""
    text = re.sub(r"(?<!\S)(?:ఒక|ಒಂದು|ஒரு|ഒരു)\s+(?=\d)", "", text)  # "about 35", not "one 35"
    for start, joined, rest, unit in _JOINED_ACRES:
        text = re.sub(f"{start}({'|'.join(joined)}){rest}", lambda m: f"{joined[m[1]]} {unit}", text)
    follow = "" if anywhere else rf"(?=\s+(?:and a half\s+)?{_UNITS})"
    text = re.sub(
        r"([^\s.,!?।]+)" + follow,
        lambda m: str(NUMBER_WORDS.get(m[1], m[1])),
        text,
    )
    text = re.sub(r"(\d+) and a half", r"\1.5", text)
    return re.sub(r"\bhalf (?:an? )?(?=acre|hectare)", "0.5 ", text)


NOT_FARMER = _words(
    r"not a farmer|not farming|किसान नहीं|खेती नहीं|రైతును కాదు|వ్యవసాయం చేయను"
    r"|ರೈತ(?:ನ|ಳ)?(?:\s+ಅ)?ಲ್ಲ(?![\u0c80-\u0cff])|(?:ಕೃಷಿ|ಬೇಸಾಯ) (?:ಕೆಲಸ )?ಮಾಡ(?:ುವುದಿಲ್ಲ|ೋದಿಲ್ಲ|ಲ್ಲ|ುತ್ತಿಲ್ಲ)|(?:ಕೃಷಿ|ಬೇಸಾಯ) ಇಲ್ಲ(?![\u0c80-\u0cff])"
    r"|விவசாயி (?:இல்ல|அல்ல)|விவசாயம் (?:செய்ய|பண்ண)(?:வில்லை|லை|ல(?![\u0b80-\u0bff]))|விவசாயம் செய்வதில்லை|விவசாயம் இல்ல(?:ை)?(?![\u0b80-\u0bff])"
    r"|(?:കർഷക|കൃഷിക്കാര)(?:ൻ\s+|ന|യ|ി|\s+)?(?:അ)?ല്ല(?![\u0d00-\u0d7f])|കൃഷി (?:ചെയ്യുന്നില്ല|ചെയ്യാറില്ല|ഇല്ല(?![\u0d00-\u0d7f]))"
)
FARMER = _words(
    r"farmer|farming|\bfarm\b|agricultur|cultivat|\bcrops?\b|kisan|kheti|rythu|raithu|raitu"
    r"|किसान|खेती|रैतु|రైతు|వ్యవసాయ|సేద్యం|పొలం"
    rf"|{_KN}(?:ರೈತ|ಕೃಷಿ|ಬೇಸಾಯ|ವ್ಯವಸಾಯ|ಒಕ್ಕಲು|ಹೊಲ(?![\u0cbc-\u0ccd])|ತೋಟ(?![\u0cbc-\u0ccd]))"  # not ಹೊಲಿಗೆ, stitching
    rf"|{_TA}(?:விவசாய|உழவ|வேளாண்|கிசான்|பயிர்|வயலில்|வயல்)"
    r"|കർഷക|കൃഷി"  # Malayalam compounds: നെൽകൃഷി, rice farming
    rf"|{_ML}(?:കിസാൻ|പാടം|പാടത്ത|തോട്ടം|തോട്ടമ)"
)
ARTISAN = _words(
    r"\b(?:artisan|craftsman|craftswoman|craftsperson|carpenter|blacksmith|goldsmith|locksmith"
    r"|potter|tailor|barber|washerman|cobbler|mason|sculptor)s?\b"
    r"|\b(?:stitch(?:es|ing)?|sewing)\b|\b(?:basket|mat|broom|toy|garland|boat) maker|fishing net"
    rf"|{_HI}(?:कारीगर|बढई|लोहार|कुम्हार|सुनार|दर्जी|धोबी|मोची|राजमिस्त्री|मूर्तिकार|सिलाई|टेलर|कारपेंटर"
    r"|नाई(?![\u0900-\u097f]))"
    rf"|{_TE}(?:చేతివృత్తి|వడ్రంగి|కమ్మరి|కుమ్మరి|కంసాలి|స్వర్ణకార|దర్జీ|టైలర్|కార్పెంటర్|కుట్టు"
    r"|మంగలి|క్షురక|నాయీ|చాకలి|రజక|చెప్పులు కుట్ట|తాపీ|మేస్త్రీ)"
    rf"|{_KN}(?:ಚರ್ಮ ?ಕುಶಲ|ಕರಕುಶಲ|ಬಡಗಿ|ಕಮ್ಮಾರ|ಕುಂಬಾರ|ಅಕ್ಕಸಾಲಿ|ದರ್ಜಿ|ಟೈಲರ|ಹೊಲಿಗೆ|ಕ್ಷೌರಿಕ|ಮಡಿವಾಳ|ಚಮ್ಮಾರ|ಚಪ್ಪಲಿ ?ಹೊಲ[ಿೀ]|ಮೇಸ್ತ್ರಿ"
    r"|ಗಾರೆ ಕೆಲಸ|ಶಿಲ್ಪಿ|ಕಾರ್ಪೆಂಟರ)"
    rf"|{_TA}(?:கைவினை|மண்பாண்ட|சலூன்|தச்ச|கொல்ல(?:ர்|ன்)|குயவ|பொற்கொல்ல|தட்டார|தையல்|தைக்கிற|டெய்லர|சவர|முடி ?திருத்த|பார்பர|சலவை"
    r"|வண்ணா|செருப்பு தை|கொத்தனார|சிற்பி|கார்பெண்டர|கார்பென்டர|மேஸ்திரி)"
    rf"|{_ML}(?:കരകൗശല|ആശാരി|മരപ്പണി|കൊല്ലൻ|കൊല്ലപ്പണി|കുശവ|മൺപാത്ര|തട്ടാൻ|സ്വർണപ്പണി|സ്വർണ്ണപ്പണി|തയ്യൽ|ടെയ്ല[ർറ]|ബാർബ[ർറ]"
    r"|മുടിവെട്ട|അലക്കു|ചെരുപ്പ് ?(?:കുത്തി|നന്നാക്ക|തുന്ന)|മേസ്തിരി|കൽപ്പണി|ശില്പി|കാർപെന്റ[ർറ])"
)
VENDOR = _words(
    r"vendor|hawker|thela|rehri|street (?:shop|stall|seller)"
    r"|sell.*\b(?:street|road|cart)\b|\b(?:street|road|cart)\b.*sell"
    r"|\bsell(?:s|ing)? (?:vegetables|fruits|flowers|fish)|\b(?:vegetable|fruit|flower|fish|tea) (?:seller|stall|cart|shop)"
    r"|रेहडी|ठेला|ठेले|फेरी|पटरी|सडक पर|सब्जी बेच|सब्जी का ठेला|फल बेच|मछली बेच|चाय की दुकान"
    r"|వీధి|తోపుడు|రోడ్డు పక్క|(?:కూరగాయలు|పండ్లు|పూలు|చేపలు) ?అమ్"
    r"|ಬೀದಿ ?(?:ಬದಿ|ವ್ಯಾಪಾರ)|ಬೀದಿ.{0,40}ಮಾರ|ತಳ್ಳು(?:ವ)? ?ಗಾಡಿ|ರಸ್ತೆ ?ಬದಿ|(?:ತರಕಾರಿ|ಹಣ್ಣಿನ|ಹೂವಿನ|ಮೀನಿನ)\S* ಗಾಡಿ|(?:ತರಕಾರಿ|ಹಣ್ಣು|ಹೂ|ಹೂವು|ಮೀನು)\S* (?:ಮಾರ|ವ್ಯಾಪಾರ)"
    r"|(?:ಚಹಾ|ಟೀ) ಅಂಗಡಿ"
    r"|தள்ளுவண்டி|சாலையோர|தெருவோர|நடைபாதை|தெரு ?வியாபார|தெரு.{0,40}(?:விற்|விக்)"
    r"|(?:காய்கறி|காய்|பழம்|பழ|பூக்கள்|பூ|மீன்) ?(?:விற்|விக்|வியாபார|கடை)|பூக்கடை|டீ ?கடை"
    r"|ഉന്തുവണ്ടി|വഴിയോര|തെരുവ്? ?കച്ചവട|(?:പച്ചക്കറി|പഴം|പഴ|പൂ|മീൻ|മീന)\S* ?(?:വിൽ|വിറ്റ|കച്ചവട)|ചായക്കട|തട്ടുകട"
)

_AGE_BEFORE = _words(
    r"(\d{1,3})\s*-?\s*(?:years?\b|yrs?\b|साल|वर्ष|बरस|ఏళ్ల|ఏళ్ళ|ఏండ్ల|సంవత్సర"
    r"|ವರ್ಷ|ವಯಸ್ಸ|ವಯಸ|ಪ್ರಾಯ|வயது|வயசு|வயதா|வயசா|വയസ്സ|വയസ|പ്രായ)"
)
# Not a figure for land: "my age is thirty five, 2 acres" must not read 2 as the age.
_AGE_AFTER = _words(
    r"(?:\baged?\b|उम्र|उमर|आयु|వయస్సు|వయసు|ವಯಸ್ಸು|ವಯಸು|ಪ್ರಾಯ|வயது|வயசு|വയസ്സ്|വയസ്|പ്രായം)\D{0,15}(\d{1,3})"
    rf"(?!\.?\d| ?{_UNITS})"
)
_AGE_I_AM = _words(
    r"(?:\b(?:i am|i'm|im|my age is)|मैं|నేను|ನಾನು|நான்|ഞാൻ) (\d{1,3})\b"
    rf"(?!\.?\d| ?(?:{_UNITS}|years?|yrs?|साल|वर्ष|बरस|సంవత్సర|ఏళ్ల|ఏళ్ళ|ఏండ్ల|ವರ್ಷ|வருஷ|வருட|ஆண்ட|വർഷ|കൊല്ല))"
)
# "farming for 10 years" and "10 साल से" say how long, not how old.
_DURATION_BEFORE = _words(r"\b(?:for|since|last|past)\s+(?:the\s+(?:last|past)\s+)?(?:about\s+|around\s+|over\s+)?$")
_DURATION_AFTER = _words(
    r"\s*(?:of\s+)?(?:experience|farming|ago)\b"
    r"|[\u0900-\u097f]*\s*(?:से|पहले|का अनुभव|के अनुभव)(?![\u0900-\u097f])"
    r"|[\u0c00-\u0c7f]*?(?:గా(?![\u0c00-\u0c7f])|\s*(?:నుంచి|నుండి|క్రితం|అనుభవం))"
    r"|[\u0c80-\u0cff]*?(?:ಿಂದ|\s*ಇಂದ|\s*ಹಿಂದೆ|\s*ಅನುಭವ)(?![\u0c80-\u0cff])"
)

_ACRES = _words(r"(\d+(?:\.\d+)?)\s*(?:acres?\b|एकड|ఎకర|ಎಕರೆ|ಎಕ್ರೆ|ಏಕರೆ|ஏக்கர|ஏக்கா|ഏക്ക)")
_GUNTAS = _words(r"(\d+(?:\.\d+)?)\s*(?:gunt(?:a|ha)s?\b|गुंठ|గుంట|ಗುಂಟೆ|குண்ட|ഗുണ്ട)")
_CENTS = _words(r"(\d+(?:\.\d+)?)\s*(?:cents?\b|సెంట్|ಸೆಂಟ|சென்ட|செண்ட|സെന്റ)")
_HECTARES = _words(r"(\d+(?:\.\d+)?)\s*(?:hectares?\b|हेक्टेयर|హెక్టార|ಹೆಕ್ಟೇರ|ஹெக்டேர|ഹെക്ട)")
NO_LAND = _words(
    r"\bno (?:own )?land\b|(?:don'?t|do not) (?:own|have) (?:any )?(?:own )?land|landless"
    r"|(?:जमीन|भूमि) नहीं|భూమి లేదు"
    r"|(?:ಜಮೀನು|ಭೂಮಿ|ಹೊಲ) ಇಲ್ಲ|நிலம(?:்|ே) ?(?:எதுவும் )?(?:இல்ல|கிடையாது)|நிலமில்ல"
    r"|(?:ഭൂമി|സ്ഥലം) ?ഇല്ല|(?:ഭൂമി|സ്ഥലമ?)യില്ല|സ്ഥലമില്ല"
)
# "not even one cent of land": the area named is what they do not have
NOT_EVEN = _words(
    rf"\bnot even (?:a |an |one |1 )?(?:\S+ )?{_UNITS}"
    rf"|{_UNITS}\S*\s+(?:\S+\s+){{0,2}}?(?:भी|కూడా|ಕೂಡ|ಸಹ|கூட|പോലും)\s+(?:नहीं|లేదు|ಇಲ್ಲ|இல்ல|ഇല്ല)"
    rf"|{_UNITS}\S*\s+(?:ಜಮೀನೂ|ಭೂಮಿಯೂ)\s+ಇಲ್ಲ"
)
TENANT = _words(
    r"\btenant\b|\bleas(?:e|ed|ing)\b(?! out)|share ?crop|\brented (?:land|farm|field)"
    r"|\b(?:land|farm|field)s? (?:on|for) rent|बटाई|पट्टे पर|किराए (?:की|पर) (?:जमीन|खेत)|కౌలు"
    r"|ಗೇಣಿ|ಬಾಡಿಗೆ (?:ಜಮೀನ|ಭೂಮಿ)|ಲೀಸ್|குத்தகை|வாடகை (?:நில|வயல்)|പാട്ടത്ത|പാട്ടഭൂമി|പാട്ടക്കൃഷി|വാടക (?:ഭൂമി|സ്ഥല)"
)
# "In my name", never just "my name is": hence the endings.
OWN = _words(
    r"\bown(?:s|ed)?\b|\bmy (?:own )?(?:land|farm|field)s?\b|\bin my (?:own )?name\b"
    r"|अपनी (?:जमीन|खेती)|मेरे नाम|నా పేరు (?:మీద|పై)|నా పేరున|సొంత"
    r"|ಸ್ವಂತ|ನನ್ನ (?:ಹೆಸರ(?:ಲ್ಲಿ|ಿನಲ್ಲಿ)|ಜಮೀನ|ಭೂಮಿ|ಹೊಲ)"
    r"|சொந்த|(?:என்|என்னோட) (?:பெயரில|பெயர்ல|பேர்ல|பேரில)|என்னோட நில|സ്വന്ത|എന്റെ പേരില"
)
# The land is in someone else's name, or said not to be in theirs.
NOT_MY_NAME = _words(
    r"\bnot (?:in )?my (?:own )?name\b|\b(?:father|mother|husband|wife|brother|grand[a-z]*|uncle)(?:'s)? name\b"
    r"|\bbelongs? to (?:my )?(?:father|mother|husband|wife|brother|grand[a-z]*|uncle|landlord)\b"
    r"|मेरे नाम (?:पर )?नहीं|(?:पिता|पापा|पति|माता|मां|दादा|भाई)(?: जी)? के नाम"
    r"|నా పేరు (?:మీద |పై )?లేదు|(?:నాన్న|తండ్రి|భర్త|అమ్మ|తాత)(?: గారి)? పేరు"
    r"|ನನ್ನ ಹೆಸರ\S* ಇಲ್ಲ|(?:ತಂದೆ|ಅಪ್ಪ|ಗಂಡ|ಅಜ್ಜ)\S* ಹೆಸರ"
    r"|(?:என்|என்னோட) (?:பெயர|பேர)\S* (?:இல்ல|கிடையாது)|(?:அப்பா|தந்தை|கணவர்|தாத்தா)\S* (?:பெயர|பேர)"
    r"|എന്റെ പേരിൽ (?:അല്ല|ഇല്ല)|(?:അച്ഛ|ഭർത്താ|അപ്പൂപ്പ)\S* പേരി"
)
# Words about farm land, so that "my own house" says nothing about it.
LAND_WORDS = _words(
    r"\blands?\b|\bacres?\b|\bfarm\b|\bfields?\b|जमीन|भूमि|खेत|భూమి|పొలం|ఎకర|ಜಮೀನ|ಭೂಮಿ|ಹೊಲ|ಎಕರೆ"
    r"|நிலம|நிலத்த|ஏக்கர|வயல|ഭൂമി|ഏക്ക|പാടം"
)

TAX = _words(
    r"income[- ]?tax|आयकर|इनकम ?टैक्स|ఆదాయపు ?పన్ను|ఇన్కమ్ ?ట్యాక్స్"
    r"|ಆದಾಯ ?ತೆರಿಗೆ|ಇನ್ಕಮ್ ?ಟ್ಯಾಕ್ಸ್|வருமான ?வரி|இன்கம் ?டாக்ஸ்|ആദായ ?നികുതി|ഇൻകം ?ടാക്സ്"
)
BPL = _words(
    r"\bbpl\b|below (?:the )?poverty|white (?:ration )?card|बीपीएल|गरीबी रेखा|తెల్ల రేషన్|తెల్ల కార్డు"
    r"|ಬಿಪಿಎಲ್|ಬಡತನ ರೇಖೆ|பிபிஎல்|வறுமைக் ?கோட்|ബിപിഎൽ|ദാരിദ്ര്യ ?രേഖ"
)
NEGATION = _words(
    r"\b(?:no|not|don'?t|didn'?t|never|nahi|ledu)\b|नहीं|లేదు|కట్టను|కట్టలేదు|కట్టము|కట్టం"
    r"|ಇಲ್ಲ(?![\u0cbf-\u0ccd])|ಿಲ್ಲ(?![\u0cbf-\u0ccd])|ಟ್ಟಲ್ಲ|ಅಲ್ಲ(?![\u0c80-\u0cff])"
    r"|இல்லை|ில்லை|இல்ல(?![\u0b80-\u0bff])|ில்ல(?![\u0b80-\u0bff])|கட்டல(?![\u0b80-\u0bff])|மாட்டே|கிடையாது"
    r"|ഇല്ല(?!ം)|(?<!ജ)ില്ല(?!േജ|റ|്)|അല്ല(?!െങ്കിൽ)"  # not ജില്ല, വില്ലേജ്, ചില്ലറ or ബില്ല്
)
UNSURE = _words(
    r"not sure|don'?t know|do not know|no idea|पता नहीं|मालूम नहीं|తెలియదు"
    r"|ಗೊತ್ತಿಲ್ಲ|ತಿಳಿದಿಲ್ಲ|ಖಚಿತವಿಲ್ಲ|தெரியாது|தெரியல|അറിയില്ല|ഉറപ്പില്ല"
)
SAYS_NO = _words(
    r"^\s*(?:no|nope|nahi|nahin|ledu|kaadu)\b"
    r"|^\s*नो(?![\u0900-\u097f])|^\s*నో(?![\u0c00-\u0c7f])|కాదు"
    # The lookaheads keep "ಇಲ್ಲಿ" (here), "இல்லத்தரசி" (homemaker) and "ഇല്ലം" (house) from reading as no.
    r"|^\s*(?:ಇಲ್ಲ(?![\u0cbf-\u0ccd])|ಅಲ್ಲ(?![\u0cbf-\u0ccd])|ನೋ(?![\u0c80-\u0cff]))"
    r"|^\s*(?:இல்ல(?!த)|நோ(?![\u0b80-\u0bff]))|^\s*(?:ഇല്ല(?!ം)|അല്ല(?!െങ്കിൽ)|നോ(?![\u0d00-\u0d7f]))"
)
SAYS_YES = _words(
    r"^\s*(?:yes|yeah|yep|haan|ha|avunu|i do|i did|i pay|i have)\b"
    r"|^\s*(?:यस|है|हैं)(?![\u0900-\u097f])|^\s*ఎస్(?![\u0c00-\u0c7f])"
    r"|हां|हाँ|भरता|भरती|भरा|అవును|ఔను|ఉంది|కడతా|కట్టాను"
    r"|^\s*(?:ಹೌದು|ಹೂಂ|ಎಸ್(?![\u0c80-\u0cff]))|ಇದೆ|ಕಟ್ಟುತ್ತೇನೆ|ಕಟ್ತೀನಿ|ಕಟ್ಟಿದ್ದೇನೆ|ಕಟ್ಟಿದೆ"
    r"|^\s*(?:ஆமா|ஆம்|எஸ்(?![\u0b80-\u0bff]))|உண்டு(?![\u0b80-\u0bff])|இருக்கு|உள்ளது|கட்டுகிறேன்|கட்டறேன்|கட்டுறேன்"
    r"|^\s*(?:അതെ|യെസ്)|ഉണ്ട്"
)
_CLAUSE = _words(r"[.,;!?।]|\band\b| और | మరియు | ಮತ್ತು | மற்றும் | കൂടാതെ ")

# "My mother is a widow" says nothing about the speaker.
RELATIVE = _words(
    r"\b(?:mother|mom|mum|mummy|father|dad|daddy|wife|husband|son|daughter|brother|sister|grand[a-z]*"
    r"|aunt|uncle|friend|neighbou?r)(?:'s)?\b"
    rf"|{_HI}(?:मां|माँ|माता|पिता|पापा|पत्नी|बीवी|पति|बेटा|बेटे|बेटी|भाई|बहन|दादा|दादी|नाना|नानी|दोस्त|पडोसी)"
    rf"|{_TE}(?:అమ్మ(?![\u0c3e-\u0c4d])|తల్లి|నాన్న|తండ్రి|భార్య|భర్త|కొడుకు|కూతురు|కుమారు|కుమార్తె|అన్నయ్య|తమ్ముడ|అక్క|చెల్లి|స్నేహిత)"
    rf"|{_KN}(?:ಅಮ್ಮ(?![\u0cbe-\u0ccd])|ತಾಯಿ|ಅಪ್ಪ(?![\u0cbe-\u0ccd])|ತಂದೆ|ಹೆಂಡತಿ|ಪತ್ನಿ|ಗಂಡ(?![\u0cb8])|ಪತಿ|ಮಗ(?![\u0c80-\u0cff])|ಮಗನ|ಮಗಳ|ಅಣ್ಣ|ಅಕ್ಕ|ತಂಗಿ|ಸ್ನೇಹಿತ)"
    rf"|{_TA}(?:அம்மா|தாய்|அப்பா|தந்தை|மனைவி|கணவ|மகன்|மகள்|பையன்|அண்ண|தம்பி|அக்கா|தங்கை|நண்ப)"
    rf"|{_ML}(?:അമ്മ(?![\u0d3e-\u0d4c])|അച്ഛ|ഉമ്മ|ഭാര്യ|ഭർത്താ|മകൻ|മകൾ|മകന|മകള|സഹോദര|ചേട്ട|ചേച്ചി|അനിയ|സുഹൃത്ത)"
)
# The speaker speaking of themself, so that an age in the same breath as a relative is theirs.
_SELF = _words(r"\bi(?: am|'m)\b|\bim\b|\bmy age\b|मैं|मेरी (?:उम्र|आयु)|నేను|నా వయ|ನಾನು|ನನ್ನ ವಯ|நான்|என் வய|ഞാൻ|എന്റെ പ്രായ")
STUDENT = _words(
    r"\bstudent\b|\bi(?: am|'m) (?:now )?studying\b|\bi study\b"
    rf"|{_HI}(?:विद्यार्थी|छात्र|पढता हूं|पढती हूं|पढाई कर)"
    rf"|{_TE}(?:విద్యార్థి|స్టూడెంట్|చదువుతున్నా|చదువుకుంటున్నా)"
    rf"|{_KN}(?:ವಿದ್ಯಾರ್ಥಿ|ಸ್ಟೂಡೆಂಟ್|ಓದುತ್ತಿದ್ದೇನೆ|ಓದುತ್ತಿದ್ದೀನಿ|ಓದ್ತಿದ್ದೀನಿ|ಓದ್ತಾ ಇದ್ದೀನಿ)"
    rf"|{_TA}(?:மாணவ|ஸ்டூடண்ட|ஸ்டூடெண்ட|படிக்கிறேன்|படிச்சிட்டு)"
    rf"|{_ML}(?:വിദ്യാർത്ഥി|വിദ്യാർഥി|സ്റ്റുഡന്റ|പഠിക്കുകയാണ്|പഠിക്കുന്നു)"
)
TRANSGENDER = _words(
    r"trans[- ]?gender|ट्रांसजेंडर|किन्नर|ట్రాన్స్జెండర్|హిజ్రా|ಟ್ರಾನ್ಸ್ ?ಜೆಂಡರ್|ತೃತೀಯ ?ಲಿಂಗ"
    r"|திருநங்கை|திருநம்பி|ട്രാൻസ് ?ജെൻഡർ"
)
WOMAN = _words(
    r"\b(?:woman|female|housewife|home ?maker|lady|girl)\b"
    rf"|{_HI}(?:महिला|औरत|स्त्री|गृहिणी|लडकी|छात्रा)"
    # "నేను విద్యార్థిని" can be a man saying he is a student, so only the longer forms count.
    rf"|{_TE}(?:మహిళ|స్త్రీ|ఆడవా|ఆడ మనిషి|ఆడపిల్ల|గృహిణి|విద్యార్థినిని|విద్యార్థినిగా)"
    rf"|{_KN}(?:ಮಹಿಳೆ|ಮಹಿಳಾ|ಹೆಂಗಸ|ಗೃಹಿಣಿ|ಹುಡುಗಿ|ವಿದ್ಯಾರ್ಥಿನಿ)"
    rf"|{_TA}(?:பெண்(?!ஷ)|பொண்ணு|மகளிர்|இல்லத்தரசி|மாணவி)"
    rf"|{_ML}(?:സ്ത്രീ|വനിത|വീട്ടമ്മ|പെൺ|വിദ്യാർത്ഥിനി|വിദ്യാർഥിനി)"
)
MAN = _words(
    r"\bi(?: am|'m) (?:a )?(?:man|boy|gentleman)\b|\bmale\b"
    rf"|{_HI}(?:पुरुष|मैं (?:एक )?आदमी)"
    rf"|{_TE}(?:పురుషు|మగవా|మగ మనిషి|మగాడి)"
    rf"|{_KN}(?:ಪುರುಷ|ಗಂಡಸ)"
    rf"|{_TA}(?:ஆண்(?![\u0b80-\u0bff])|ஆம்பள)"
    rf"|{_ML}പുരുഷ"
)
# A one-word answer to "are you a woman or a man?"
WOMAN_REPLY = _words(
    r"\b(?:woman|female|girl|lady)\b|महिला|औरत|स्त्री|लडकी|ఆడ(?![\u0c00-\u0c7f])|స్త్రీ|మహిళ|ಹೆಣ್ಣು|ಮಹಿಳೆ|பெண்|സ്ത്രീ|പെണ്ണ്"
)
MAN_REPLY = _words(
    r"\b(?:man|male|boy|gent)\b|पुरुष|आदमी|పురుష|మగ|ಪುರುಷ|ಗಂಡು|ಗಂಡಸ|ஆண்(?![\u0b80-\u0bff])|ஆம்பள|പുരുഷ|ആണാണ്"
)
# These say "no" or "not" in themselves, so a death is never read as a negation.
HUSBAND_DIED = _words(
    r"husband (?:has |had )?(?:died|passed|expired|is no more|is dead)|lost my husband"
    r"|पति (?:का |की )?(?:देहांत|निधन|मौत|मृत्यु)|पति (?:गुजर|नहीं रहे)"
    r"|భర్త (?:చనిపోయ|లేరు|లేడు|మరణించ|కాలం చేశ)"
    r"|ಗಂಡ (?:ತೀರಿಕೊಂಡ|ತೀರಿ ?ಹೋ|ಸತ್ತ|ಇಲ್ಲ(?![\u0cbf-\u0ccd]))|ಪತಿ (?:ನಿಧನ|ತೀರಿ)"
    r"|(?:கணவர்|கணவன்|வீட்டுக்காரர்) (?:இறந்த|இறந்துட்ட|தவறிட்ட|காலமா|இல்ல(?![\u0b80-\u0bff]))"
    r"|ഭർത്താവ് (?:മരിച്ച|മരണപ്പെട്ട|ഇല്ല(?!ം))"
)
WIFE_DIED = _words(r"wife (?:has |had )?(?:died|passed|expired|is no more|is dead)|lost my wife")
WIDOW = _words(r"\bwidow(?:ed)?\b|विधवा|వితంతు|ವಿಧವೆ|விதவை|கைம்பெண்|വിധവ")
WIDOWER = _words(r"\bwidower\b|विधुर|ವಿಧುರ|വിഭാര്യ|വിധുരൻ")
SINGLE = _words(
    r"\bunmarried\b|\bsingle (?:woman|mother|lady|girl|man)\b|\bi(?: am|'m) (?:still )?single\b"
    r"|\bdivorce[de]?\b|\bseparated\b|\bdeserted\b"
    r"|अविवाहित|तलाकशुदा|कुंवार|अकेली (?:महिला|औरत)"
    r"|అవివాహిత|విడాకులు|పెళ్లి కాలేదు|పెళ్ళి కాలేదు|ఒంటరి (?:మహిళ|ఆడ)"
    r"|ಅವಿವಾಹಿತ|ವಿಚ್ಛೇದ|ಮದುವೆ ?ಯಾಗಿಲ್ಲ|ಮದುವೆ ಆಗಿಲ್ಲ|ಒಂಟಿ ಮಹಿಳೆ"
    r"|திருமணமாகாத|திருமணம் ஆகல|கல்யாணம் ஆகல|விவாகரத்து"
    r"|അവിവാഹിത|വിവാഹമോചി|വിവാഹം കഴിച്ചിട്ടില്ല|കല്യാണം കഴിച്ചിട്ടില്ല"
)
MARRIED = _words(
    r"\bmarried\b"
    rf"|{_HI}(?:विवाहित|शादीशुदा)"
    rf"|{_TE}(?:వివాహిత|పెళ్లయ|పెళ్ళయ|పెళ్లి అయ)"
    rf"|{_KN}(?:ವಿವಾಹಿತ|ಮದುವೆಯಾಗಿ|ಮದುವೆ ಆಗಿ)"
    rf"|{_TA}(?:திருமணமான|திருமணம் ஆன|கல்யாணம் ஆ(?:ச்சு|ன))"
    rf"|{_ML}(?:വിവാഹിത|വിവാഹം കഴിഞ്ഞ|കല്യാണം കഴിഞ്ഞ)"
)
DISABLED = _words(
    r"\b(?:disabled|disability|handicapped|differently[- ]abled|blind|deaf|sadarem|udid)\b"
    r"|दिव्यांग|विकलांग|दृष्टिहीन|नेत्रहीन"
    r"|వికలాంగ|దివ్యాంగ|అంగవైకల్య|వైకల్యం"
    r"|ಅಂಗವಿಕಲ|ವಿಕಲಚೇತನ|ಅಂಗವೈಕಲ್ಯ"
    r"|மாற்றுத் ?திறன|ஊனமுற்ற|ஊனம்"
    r"|ഭിന്നശേഷി|വികലാംഗ|അംഗവൈകല്യ"
)
GAS = _words(
    r"\b(?:lpg|cooking gas|gas (?:connection|cylinder|stove))\b"
    r"|गैस (?:कनेक्शन|सिलेंडर|चूल्हा)|एलपीजी"
    r"|గ్యాస్ (?:కనెక్షన్|సిలిండర్|బండ|పొయ్యి)|ఎల్పీజీ|ఎల్పిజి"
    r"|ಗ್ಯಾಸ್ (?:ಕನೆಕ್ಷನ್|ಸಿಲಿಂಡರ್|ಒಲೆ)|ಎಲ್ಪಿಜಿ"
    r"|(?:கேஸ்|எரிவாயு) (?:இணைப்பு|கனெக்ஷன்|சிலிண்டர்|அடுப்பு)|எல்பிஜி"
    r"|ഗ്യാസ് (?:കണക്ഷൻ|സിലിണ്ടർ|അടുപ്പ്)|എൽപിജി"
)
# Asking about a gas scheme is not the same as having a connection.
HAVE = _words(
    r"\b(?:have|has|got|having)\b|हमारे पास|मेरे पास|कनेक्शन है|सिलेंडर है"
    r"|ఉంది|ಇದೆ|இருக்கு|உள்ளது|உண்டு|ഉണ്ട്"
)
# "I have a ration card and a gas connection": the "have" is said once for the whole list.
LISTED_GAS = _words(
    r"^\s*(?:also )?(?:(?:a|an|one|the|our|my) )?(?:cooking )?(?:lpg|gas)(?: (?:connection|cylinder|stove))?"
    r"(?: too| also| as well)?\s*$"
)
_SENTENCE = _words(r"[.;!?।]")
PREGNANT = _words(
    r"\b(?:pregnant|pregnancy|expecting a baby|gave birth|delivered a baby|new ?born baby)\b"
    r"|गर्भवती|गर्भावस्था|गर्भ से|बच्चे को जन्म"
    r"|గర్భిణి|గర్భవతి|ప్రసవం"
    r"|ಗರ್ಭಿಣಿ|ಗರ್ಭವತಿ|ಹೆರಿಗೆ"
    r"|கர்ப்பிணி|கர்ப்பமா|கர்ப்பம்|பிரசவம்"
    r"|ഗർഭിണി|ഗർഭവതി|പ്രസവം"
)
GIRL_CHILD = _words(
    r"\b(?:daughters?|girl child|baby girl|little girl)\b"
    r"|बेटी|बेटियाँ|बच्ची"
    r"|కూతురు|కూతుళ్లు|కుమార్తె|ఆడపిల్ల|ఆడబిడ్డ"
    r"|ಮಗಳು|ಮಗಳಿ|ಹೆಣ್ಣು ಮಗು"
    r"|மகள்|பெண் குழந்தை"
    r"|മകൾ|പെൺകുഞ്ഞ്"
)
LOST_EARNER = _words(
    r"\b(?:lost (?:my|our) (?:father|breadwinner|earning member)"
    r"|(?:father|breadwinner|earning member|earner) (?:has |had )?(?:died|passed|expired|is no more))\b"
    r"|पिता (?:की मृत्यु|गुज़र|का देहांत|नहीं रहे)|कमाने वाले (?:की मृत्यु|गुज़र)"
    r"|తండ్రి (?:గారు )?చనిపో|నాన్న (?:గారు )?చనిపో|సంపాదించే (?:వ్యక్తి|మనిషి) చనిపో"
    r"|ತಂದೆ (?:ತೀರಿ|ನಿಧನ)|ಅಪ್ಪ ತೀರಿ"
    r"|(?:அப்பா|தந்தை) (?:இறந்|காலமா)"
    r"|(?:അച്ഛൻ|പിതാവ്) മരി"
)

# Big towns and districts of the two Telugu states, where state schemes differ.
PLACES = {
    "TS": [
        "hyderabad", "warangal", "karimnagar", "nizamabad", "khammam", "nalgonda", "mahbubnagar",
        "mahabubnagar", "adilabad", "medak", "siddipet", "sangareddy", "suryapet",
        "हैदराबाद", "वारंगल", "करीमनगर", "निजामाबाद", "खम्मम", "नलगोंडा", "महबूबनगर", "आदिलाबाद",
        "హైదరాబాద్", "వరంగల్", "కరీంనగర్", "నిజామాబాద్", "ఖమ్మం", "నల్గొండ", "నల్లగొండ",
        "మహబూబ్నగర్", "ఆదిలాబాద్", "మెదక్", "సిద్దిపేట", "సంగారెడ్డి", "సూర్యాపేట",
        "ಹೈದರಾಬಾದ್", "ವಾರಂಗಲ್", "ಕರೀಂನಗರ", "ನಿಜಾಮಾಬಾದ್", "ಖಮ್ಮಂ", "ನಲ್ಗೊಂಡ", "ಮಹಬೂಬ್ನಗರ", "ಆದಿಲಾಬಾದ್",
        "ஹைதராபாத்", "வாரங்கல்", "கரீம்நகர்", "நிஜாமாபாத்", "கம்மம்", "நல்கொண்டா", "மகபூப்நகர்", "ஆதிலாபாத்",
        "ഹൈദരാബാദ്", "വാറങ്കൽ", "കരിംനഗർ", "നിസാമാബാദ്", "ഖമ്മം", "നൽഗൊണ്ട", "മഹബൂബ്നഗർ", "ആദിലാബാദ്",
    ],
    "AP": [
        "vijayawada", "guntur", "visakhapatnam", "vizag", "tirupati", "kurnool", "anantapur",
        "anantapuramu", "nellore", "kadapa", "rajahmundry", "kakinada", "ongole", "srikakulam",
        "vizianagaram", "eluru",
        "विजयवाडा", "गुंटूर", "विशाखापत्तनम", "तिरुपति", "कर्नूल", "अनंतपुर", "नेल्लोर", "कडपा",
        "విజయవాడ", "గుంటూరు", "విశాఖ", "తిరుపతి", "కర్నూలు", "అనంతపురం", "నెల్లూరు", "కడప",
        "రాజమండ్రి", "కాకినాడ", "ఒంగోలు", "శ్రీకాకుళం", "విజయనగరం", "ఏలూరు",
        # no ವಿಜಯನಗರ: in Kannada that is usually Karnataka's Vijayanagara
        "ವಿಜಯವಾಡ", "ಗುಂಟೂರು", "ವಿಶಾಖ", "ತಿರುಪತಿ", "ಕರ್ನೂಲು", "ಅನಂತಪುರ", "ನೆಲ್ಲೂರು", "ಕಡಪ",
        "ರಾಜಮಂಡ್ರಿ", "ಕಾಕಿನಾಡ", "ಒಂಗೋಲ್", "ಶ್ರೀಕಾಕುಳಂ", "ಏಲೂರು",
        "விஜயவாடா", "குண்டூர்", "விசாகப்பட்டினம்", "விசாக", "திருப்பதி", "கர்னூல்", "அனந்தபூர்", "நெல்லூர்", "கடப்பா",
        "ராஜமுந்திரி", "காக்கிநாடா", "ஒங்கோல்", "ஸ்ரீகாகுளம்", "விஜயநகரம்", "ஏலூரு",
        "വിജയവാഡ", "ഗുണ്ടൂർ", "വിശാഖ", "തിരുപ്പതി", "കുർണൂൽ", "അനന്തപൂർ", "നെല്ലൂർ", "കടപ്പ",
        "രാജമുണ്ട്രി", "കാക്കിനാഡ", "ഓങ്കോൾ", "ശ്രീകാകുളം", "വിജയനഗരം", "ഏലൂരു",
    ],
}
# Tamil, Malayalam and Kannada change a word's last vowel before an ending
# (தமிழ்நாடு -> தமிழ்நாட்டில்), so a long name is matched without that final mark.
_FINAL_MARK = re.compile("[\u0b82\u0bbe-\u0bcd\u0c82\u0cbe-\u0ccd\u0d02\u0d3e-\u0d4d]$")
# How a name's last letter can look once an ending follows: (only for names longer than this, forms).
_ENDINGS = {
    # த்தி and த்து only: a bare த் would turn "சிக்கித் தவிக்கிறேன்" (I am struggling) into Sikkim.
    "ம்": (5, "(?:ம|த்தி|த்து)"),
    "ം": (4, "(?:ം|മ|ത്തി|ത്ത്)"),
    "ൺ": (3, "[ൺണ]"), "ൻ": (3, "[ൻന]"), "ർ": (3, "[ർരറ]"), "ൽ": (3, "[ൽല]"), "ൾ": (3, "[ൾള]"),
}


@lru_cache(maxsize=None)
def _name_pattern(name):
    name = fold(name)
    if ord(name[0]) < 0x0900:
        return re.compile(rf"(?<![a-z]){re.escape(name)}(?![a-z])")
    block = ord(name[0]) & ~0x7F  # each Indian script has its own block of 128 characters
    tail = ""
    for ending, (longer_than, forms) in _ENDINGS.items():
        if len(name) > longer_than and name.endswith(ending):
            name, tail = name[: -len(ending)], forms
            break
    if not tail and block in (0x0B80, 0x0C80, 0x0D00) and len(name) > 5:
        name = _FINAL_MARK.sub("", name)
    if not tail and len(name.replace(" ", "").replace(".", "")) <= 3:  # ஏபி is Andhra Pradesh
        # ...but not ஏபிஎல் (an APL card), ஏபிஎம்சி (a market yard) or API.
        tail = r"(?!\s?(?:एल|ఎల్|ಎಲ್|எல்|എൽ|आई|ఐ|ಐ|ஐ|ഐ|एम\s?सी|ఎం\s?స[ిీ]|ಎಂ\s?ಸಿ|எம்\s?சி|എം\s?സി))"
    # Hindi adds "in" and "of" as separate words, so there the name must also end.
    end = "(?![\u0900-\u097f])" if block == 0x0900 else ""
    return re.compile(f"(?<![{chr(block)}-{chr(block + 0x7F)}]){re.escape(name)}{tail}{end}")


# A cyclone in the Bay of Bengal does not mean the speaker lives in West Bengal.
_THE_BAY = _words(r"bay of bengal|बंगाल की खाड़ी|బంగాళాఖాతం|ಬಂಗಾಳ ?ಕೊಲ್ಲಿ|வங்காள விரிகுடா|ബംഗാൾ ഉൾക്കടൽ")


def _state_names(states):
    for state in states:
        for name in (*(state[lang] for lang in LANGUAGES if lang in state), *state["also"]):
            yield state["id"], name
    for code, places in PLACES.items():
        for name in places:
            yield code, name


def find_state(text, states):
    text = _THE_BAY.sub(" ", text)
    return next((code for code, name in _state_names(states) if _name_pattern(name).search(text)), None)


def _tidy(number):
    number = round(number, 2)
    return int(number) if number == int(number) else number


def _relatives_age(text, at):
    """Whether the age at `at` is a relative's ("a 4 year old daughter"), not the speaker's."""
    gaps = list(_CLAUSE.finditer(text))
    start = max((gap.end() for gap in gaps if gap.end() <= at), default=0)
    end = min((gap.start() for gap in gaps if gap.start() >= at), default=len(text))
    if not RELATIVE.search(text[start:end]):
        return False
    said = [match.end() for match in _SELF.finditer(text[start:at])]
    return not said or bool(RELATIVE.search(text[start + said[-1]:at]))


def _age(text):
    for match in _AGE_BEFORE.finditer(text):
        how_long = _DURATION_BEFORE.search(text[:match.start()]) or _DURATION_AFTER.match(text[match.end():])
        if not how_long and not _relatives_age(text, match.start()):
            return int(match[1])
    for match in (*_AGE_AFTER.finditer(text), *_AGE_I_AM.finditer(text)):
        if not _relatives_age(text, match.start(1)):
            return int(match[1])
    return None


def _area(text):
    """Acres stated in the sentence, in whatever unit, or None."""
    acres, guntas, cents = (pattern.search(text) for pattern in (_ACRES, _GUNTAS, _CENTS))
    if acres or guntas or cents:
        total = float(acres[1]) if acres else 0.0
        total += float(guntas[1]) / GUNTAS_PER_ACRE if guntas else 0.0
        total += float(cents[1]) / CENTS_PER_ACRE if cents else 0.0
        return _tidy(total)
    hectares = _HECTARES.search(text)
    return _tidy(float(hectares[1]) * ACRES_PER_HECTARE) if hectares else None


def _land(text):
    """Acres in the person's own name, or None if the sentence does not settle it."""
    if NOT_EVEN.search(text):
        return 0
    area = _area(text)
    tenant = TENANT.search(text)
    if area is not None and not tenant:
        return area
    if NO_LAND.search(text):
        return 0
    if tenant and not OWN.search(text):
        # Rented land is not theirs. With an area named, leave it for the app to ask.
        return 0 if area is None else None
    return area


# Enough on its own only as the answer to "is the farm land in your name?"
RENTED = _words(r"\brent(?:ed|al)?\b|\blease|किराए|किराया|बटाई|పంట కౌలు|కౌలు|ಗೇಣಿ|ಬಾಡಿಗೆ|குத்தகை|வாடகை|പാട്ടം|പാട്ട|വാടക")


def _ownership(text):
    """Whether the farm land is the speaker's own: True, False, or None if the sentence does not say."""
    if NOT_EVEN.search(text) or NO_LAND.search(text) or NOT_MY_NAME.search(text):
        return False
    if _area(text) is not None or LAND_WORDS.search(text):
        clause = _own_clause(text, OWN)
        if clause and not UNSURE.search(clause):
            # "my land is not irrigated" says nothing either way, so the app asks
            return None if NEGATION.search(OWN.sub(" ", clause)) else True
    return False if TENANT.search(text) else None


def _clause_about(text, pattern):
    """The part of the sentence that mentions something, so "not" elsewhere is ignored."""
    return next((clause for clause in _CLAUSE.split(text) if pattern.search(clause)), None)


def _short_reply(text, pending, found):
    """A bare "yes", "no" or number answering the question on screen."""
    if UNSURE.search(text):
        return
    number = re.search(r"\d+(?:\.\d+)?", text)
    if pending == "age" and number and 1 <= float(number[0]) <= 120:
        found["age"] = int(float(number[0]))
    elif pending == "land_owned":
        if TENANT.search(text) or RENTED.search(text) or SAYS_NO.search(text) or NEGATION.search(text):
            found["land_owned"] = False
        elif SAYS_YES.search(text) or OWN.search(text):
            found["land_owned"] = True
    elif pending == "land_acres":
        if number:
            found["land_acres"] = _tidy(float(number[0]))
        elif SAYS_NO.search(text) or NEGATION.search(text) or re.search(r"\b(?:none|nothing|zero)\b", text):
            found["land_acres"] = 0
    elif pending in ("pays_tax", "bpl", "disability", "lpg", "pregnant", "girl_child", "lost_earner"):
        if SAYS_NO.search(text) or NEGATION.search(text):
            found[pending] = False
        elif SAYS_YES.search(text):
            found[pending] = True
    elif pending == "gender":
        replies = (("transgender", TRANSGENDER), ("woman", WOMAN_REPLY), ("man", MAN_REPLY))
        answer = next((value for value, pattern in replies if pattern.search(text)), None)
        if answer:
            found["gender"] = answer
    elif pending == "marital":
        replies = (("widowed", WIDOW), ("widowed", WIDOWER), ("single", SINGLE), ("married", MARRIED),
                   ("single", re.compile(r"\bsingle\b|अकेल|ఒంటరి|ಒಂಟಿ|தனியா|ഒറ്റയ്ക്ക")))
        answer = next((value for value, pattern in replies if pattern.search(text)), None)
        if answer:
            found["marital"] = answer
    elif pending == "occupation" and not found:
        found["occupation"] = "other"


def _own_clause(text, pattern):
    """A part of the sentence that mentions something about the speaker, not about a relative."""
    return next((clause for clause in _CLAUSE.split(text)
                 if pattern.search(clause) and not RELATIVE.search(clause)), None)


def _says(text, pattern):
    """Whether the speaker says this of themself, without denying it or being unsure."""
    clause = _own_clause(text, pattern)
    if not clause or UNSURE.search(clause):
        return False
    return not NEGATION.search(pattern.sub(" ", clause))


def _listed_after_have(text):
    """Whether a gas connection is one item in a list of things the speaker has."""
    for sentence in _SENTENCE.split(text):
        clauses = _CLAUSE.split(sentence)
        for index in range(1, len(clauses)):
            if LISTED_GAS.search(clauses[index]):
                first = " ".join(clauses[:index])
                return bool(HAVE.search(first)) and not (NEGATION.search(first) or RELATIVE.search(first))
    return False


def _personal(text):
    """Gender, marital status, disability and a gas connection, where the sentence states them."""
    found = {}
    if _says(text, TRANSGENDER):
        found["gender"] = "transgender"
    elif _says(text, WOMAN):
        found["gender"] = "woman"
    elif _says(text, MAN):
        found["gender"] = "man"

    if HUSBAND_DIED.search(text):
        found.update(gender="woman", marital="widowed")
    elif WIFE_DIED.search(text):
        found.update(gender="man", marital="widowed")
    elif _says(text, WIDOW):
        found.update(gender="woman", marital="widowed")
    elif _says(text, WIDOWER):
        found.update(gender="man", marital="widowed")
    elif _says(text, SINGLE):
        found["marital"] = "single"
    elif _says(text, MARRIED):
        found["marital"] = "married"
    elif _own_clause(text, MARRIED) and NEGATION.search(_own_clause(text, MARRIED)):
        found["marital"] = "single"

    clause = _own_clause(text, DISABLED)
    if clause and not UNSURE.search(clause):
        found["disability"] = not NEGATION.search(DISABLED.sub(" ", clause))

    clause = _clause_about(text, GAS)
    if clause and not UNSURE.search(clause):
        if NEGATION.search(clause):
            found["lpg"] = False
        elif HAVE.search(clause) or _listed_after_have(text):
            found["lpg"] = True

    if _says(text, PREGNANT):
        found.update(pregnant=True, gender="woman")
    elif _own_clause(text, PREGNANT) and NEGATION.search(_own_clause(text, PREGNANT)):
        found["pregnant"] = False

    clause = _clause_about(text, GIRL_CHILD)
    if clause and not UNSURE.search(clause):
        ages = [float(number) for number in re.findall(r"\d+(?:\.\d+)?", clause)]
        if NEGATION.search(clause):
            found["girl_child"] = False
        elif not ages or min(ages) < 10:
            found["girl_child"] = True

    clause = _clause_about(text, LOST_EARNER)
    if clause and not UNSURE.search(clause):
        found["lost_earner"] = True
    return found


def understand(sentence, states, pending=None):
    """What the sentence says, as profile fields. `pending` is the question on screen."""
    text = _number_words(fold(sentence), pending in ("age", "land_acres"))
    found = {}

    rest = NOT_FARMER.sub(" ", text)
    not_farmer = rest != text
    if _says(text, STUDENT):  # a farmer's child who is studying is asking as a student
        found["occupation"] = "student"
    elif not not_farmer and FARMER.search(rest):
        found["occupation"] = "farmer"
    elif ARTISAN.search(rest):
        found["occupation"] = "artisan"
    elif VENDOR.search(rest):
        found["occupation"] = "vendor"
    elif not_farmer:
        found["occupation"] = "other"

    age = _age(text)
    if age is not None and 1 <= age <= 120:
        found["age"] = age

    land = _land(text)
    if land is not None and land <= 100_000:
        found["land_acres"] = land
    owned = _ownership(text)
    if owned is not None:
        found["land_owned"] = owned

    state = find_state(text, states)
    if state:
        found["state"] = state

    for field, pattern in (("pays_tax", TAX), ("bpl", BPL)):
        clause = _clause_about(text, pattern)
        if clause and not UNSURE.search(clause):
            found[field] = not NEGATION.search(clause)

    found.update(_personal(text))

    if pending and pending not in found:
        _short_reply(text, pending, found)
    # The acres question asks for land in their own name, so a figure answers both.
    if pending == "land_acres" and "land_acres" in found and "land_owned" not in found:
        found["land_owned"] = found["land_acres"] > 0
    return found
