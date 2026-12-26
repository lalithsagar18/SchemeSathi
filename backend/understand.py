"""Picks out what a sentence says about the speaker, in English, Hindi or Telugu.

This is pattern matching, not a language model: it knows the words listed here.
backend/ai.py can ask Claude instead when an API key is configured.
"""

import re
import unicodedata
from functools import lru_cache

ACRES_PER_HECTARE = 2.471
GUNTAS_PER_ACRE = 40
CENTS_PER_ACRE = 100

# Devanagari and Telugu digits become 0-9.
_DIGITS = {base + n: str(n) for base in (0x0966, 0x0C66) for n in range(10)}


def _plain(text):
    """NFC without the nukta and joiners, so both spellings of a word match."""
    text = unicodedata.normalize("NFC", text)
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

NUMBER_WORDS = {_plain(word): number for word, number in {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5,
    "छह": 6, "सात": 7, "आठ": 8, "नौ": 9, "दस": 10,
    "आधा": 0.5, "आधे": 0.5, "डेढ": 1.5, "ढाई": 2.5,
    "ఒక": 1, "ఒకటి": 1, "రెండు": 2, "మూడు": 3, "నాలుగు": 4, "ఐదు": 5, "అయిదు": 5,
    "ఆరు": 6, "ఏడు": 7, "ఎనిమిది": 8, "తొమ్మిది": 9, "పది": 10,
    "అర": 0.5, "ఒకటిన్నర": 1.5, "రెండున్నర": 2.5,
}.items()}

# Telugu often joins the number to the word for acre: రెండు + ఎకరాలు -> రెండెకరాలు.
JOINED_ACRES = {
    "ఒకె": 1, "రెండె": 2, "మూడె": 3, "నాలుగె": 4, "ఐదె": 5, "అయిదె": 5,
    "ఆరె": 6, "ఏడె": 7, "ఎనిమిదె": 8, "తొమ్మిదె": 9, "పదె": 10,
}

_UNITS = r"(?:acres?|hectares?|gunt(?:a|ha)s?|cents?|एकड|हेक्टेयर|गुंठ|ఎకర|హెక్టార|గుంట|సెంట్)"


def _number_words(text, anywhere):
    """"two acres" -> "2 acres". With anywhere=True a bare "two" is converted too."""
    text = re.sub(f"{_TE}({'|'.join(JOINED_ACRES)})కర", lambda m: f"{JOINED_ACRES[m[1]]} ఎకర", text)
    follow = "" if anywhere else rf"(?=\s+(?:and a half\s+)?{_UNITS})"
    text = re.sub(
        r"([^\s.,!?।]+)" + follow,
        lambda m: str(NUMBER_WORDS.get(m[1], m[1])),
        text,
    )
    text = re.sub(r"(\d+) and a half", r"\1.5", text)
    return re.sub(r"\bhalf (?:an? )?(?=acre|hectare)", "0.5 ", text)


NOT_FARMER = _words(r"not a farmer|not farming|किसान नहीं|खेती नहीं|రైతును కాదు|వ్యవసాయం చేయను")
FARMER = _words(
    r"farmer|farming|\bfarm\b|agricultur|cultivat|\bcrops?\b|kisan|kheti|rythu|raithu|raitu"
    r"|किसान|खेती|रैतु|రైతు|వ్యవసాయ|సేద్యం|పొలం"
)
ARTISAN = _words(
    r"\b(?:artisan|craftsman|craftswoman|craftsperson|carpenter|blacksmith|goldsmith|locksmith"
    r"|potter|tailor|barber|washerman|cobbler|mason|sculptor)s?\b"
    r"|\b(?:stitch(?:es|ing)?|sewing)\b|\b(?:basket|mat|broom|toy|garland|boat) maker|fishing net"
    rf"|{_HI}(?:कारीगर|बढई|लोहार|कुम्हार|सुनार|दर्जी|धोबी|मोची|राजमिस्त्री|मूर्तिकार|सिलाई|टेलर|कारपेंटर"
    r"|नाई(?![\u0900-\u097f]))"
    rf"|{_TE}(?:చేతివృత్తి|వడ్రంగి|కమ్మరి|కుమ్మరి|కంసాలి|స్వర్ణకార|దర్జీ|టైలర్|కార్పెంటర్|కుట్టు"
    r"|మంగలి|క్షురక|నాయీ|చాకలి|రజక|చెప్పులు కుట్ట|తాపీ|మేస్త్రీ)"
)
VENDOR = _words(
    r"vendor|hawker|thela|rehri|street (?:shop|stall|seller)"
    r"|sell.*\b(?:street|road|cart)\b|\b(?:street|road|cart)\b.*sell"
    r"|\bsell(?:s|ing)? (?:vegetables|fruits|flowers)|\b(?:vegetable|fruit|flower|tea) (?:seller|stall|cart|shop)"
    r"|रेहडी|ठेला|ठेले|फेरी|पटरी|सडक पर|सब्जी बेच|सब्जी का ठेला|फल बेच|चाय की दुकान"
    r"|వీధి|తోపుడు|రోడ్డు పక్క|(?:కూరగాయలు|పండ్లు|పూలు) ?అమ్"
)

_AGE_BEFORE = _words(r"(\d{1,3})\s*-?\s*(?:years?\b|yrs?\b|साल|वर्ष|बरस|ఏళ్ల|ఏళ్ళ|ఏండ్ల|సంవత్సర)")
_AGE_AFTER = _words(r"(?:\baged?\b|उम्र|उमर|आयु|వయస్సు|వయసు)\D{0,15}(\d{1,3})")
_AGE_I_AM = _words(
    r"(?:\b(?:i am|i'm|im|my age is)|मैं) (\d{1,3})\b"
    r"(?!\.?\d| ?(?:acres?|hectares?|gunt|cents?|years?|yrs?|एकड|हेक्टेयर|साल|वर्ष|बरस))"
)
# "farming for 10 years" and "10 साल से" say how long, not how old.
_DURATION_BEFORE = _words(r"\b(?:for|since|last|past)\s+(?:the\s+(?:last|past)\s+)?(?:about\s+|around\s+|over\s+)?$")
_DURATION_AFTER = _words(
    r"\s*(?:of\s+)?(?:experience|farming|ago)\b"
    r"|[\u0900-\u097f]*\s*(?:से|पहले|का अनुभव|के अनुभव)(?![\u0900-\u097f])"
    r"|[\u0c00-\u0c7f]*?(?:గా(?![\u0c00-\u0c7f])|\s*(?:నుంచి|నుండి|క్రితం|అనుభవం))"
)

_ACRES = _words(r"(\d+(?:\.\d+)?)\s*(?:acres?\b|एकड|ఎకర)")
_GUNTAS = _words(r"(\d+(?:\.\d+)?)\s*(?:gunt(?:a|ha)s?\b|गुंठ|గుంట)")
_CENTS = _words(r"(\d+(?:\.\d+)?)\s*(?:cents?\b|సెంట్)")
_HECTARES = _words(r"(\d+(?:\.\d+)?)\s*(?:hectares?\b|हेक्टेयर|హెక్టార)")
NO_LAND = _words(
    r"\bno (?:own )?land\b|(?:don'?t|do not) (?:own|have) (?:any )?(?:own )?land|landless"
    r"|(?:जमीन|भूमि) नहीं|భూమి లేదు"
)
TENANT = _words(
    r"\btenant\b|\bleas(?:e|ed|ing)\b|share ?crop|\brented (?:land|farm|field)"
    r"|\b(?:land|farm|field)s? (?:on|for) rent|बटाई|पट्टे पर|किराए (?:की|पर) (?:जमीन|खेत)|కౌలు"
)
OWN = _words(r"\bown(?:s|ed)?\b|\bmy (?:own )?land\b|अपनी (?:जमीन|खेती)|मेरे नाम|నా పేరు|సొంత")

TAX = _words(r"income[- ]?tax|आयकर|इनकम ?टैक्स|ఆదాయపు ?పన్ను|ఇన్కమ్ ?ట్యాక్స్")
BPL = _words(r"\bbpl\b|below (?:the )?poverty|white (?:ration )?card|बीपीएल|गरीबी रेखा|తెల్ల రేషన్|తెల్ల కార్డు")
NEGATION = _words(r"\b(?:no|not|don'?t|didn'?t|never|nahi|ledu)\b|नहीं|లేదు|కట్టను|కట్టలేదు|కట్టము|కట్టం")
UNSURE = _words(r"not sure|don'?t know|do not know|no idea|पता नहीं|मालूम नहीं|తెలియదు")
SAYS_NO = _words(
    r"^\s*(?:no|nope|nahi|nahin|ledu|kaadu)\b"
    r"|^\s*नो(?![\u0900-\u097f])|^\s*నో(?![\u0c00-\u0c7f])|కాదు"
)
SAYS_YES = _words(
    r"^\s*(?:yes|yeah|yep|haan|ha|avunu|i do|i did|i pay|i have)\b"
    r"|^\s*(?:यस|है|हैं)(?![\u0900-\u097f])|^\s*ఎస్(?![\u0c00-\u0c7f])"
    r"|हां|हाँ|भरता|भरती|भरा|అవును|ఔను|ఉంది|కడతా|కట్టాను"
)
_CLAUSE = _words(r"[.,;!?।]|\band\b| और | మరియు ")

# Big towns and districts of the two Telugu states, where state schemes differ.
PLACES = {
    "TS": [
        "hyderabad", "warangal", "karimnagar", "nizamabad", "khammam", "nalgonda", "mahbubnagar",
        "mahabubnagar", "adilabad", "medak", "siddipet", "sangareddy", "suryapet",
        "हैदराबाद", "वारंगल", "करीमनगर", "निजामाबाद", "खम्मम", "नलगोंडा", "महबूबनगर", "आदिलाबाद",
        "హైదరాబాద్", "వరంగల్", "కరీంనగర్", "నిజామాబాద్", "ఖమ్మం", "నల్గొండ", "నల్లగొండ",
        "మహబూబ్నగర్", "ఆదిలాబాద్", "మెదక్", "సిద్దిపేట", "సంగారెడ్డి", "సూర్యాపేట",
    ],
    "AP": [
        "vijayawada", "guntur", "visakhapatnam", "vizag", "tirupati", "kurnool", "anantapur",
        "anantapuramu", "nellore", "kadapa", "rajahmundry", "kakinada", "ongole", "srikakulam",
        "vizianagaram", "eluru",
        "विजयवाडा", "गुंटूर", "विशाखापत्तनम", "तिरुपति", "कर्नूल", "अनंतपुर", "नेल्लोर", "कडपा",
        "విజయవాడ", "గుంటూరు", "విశాఖ", "తిరుపతి", "కర్నూలు", "అనంతపురం", "నెల్లూరు", "కడప",
        "రాజమండ్రి", "కాకినాడ", "ఒంగోలు", "శ్రీకాకుళం", "విజయనగరం", "ఏలూరు",
    ],
}


@lru_cache(maxsize=None)
def _name_pattern(name):
    name = fold(name)
    if re.fullmatch(r"[a-z ,]+", name):
        return re.compile(rf"\b{re.escape(name)}\b", re.ASCII)
    if "\u0900" <= name[0] <= "\u097f":
        # Hindi adds "in" and "of" as separate words, so the name must also end.
        return re.compile(rf"{_HI}{re.escape(name)}(?![\u0900-\u097f])")
    return re.compile(f"{_TE}{re.escape(name)}")


def _state_names(states):
    for state in states:
        for name in (state["en"], state["hi"], state["te"], *state["also"]):
            yield state["id"], name
    for code, places in PLACES.items():
        for name in places:
            yield code, name


def find_state(text, states):
    return next((code for code, name in _state_names(states) if _name_pattern(name).search(text)), None)


def _tidy(number):
    number = round(number, 2)
    return int(number) if number == int(number) else number


def _age(text):
    for match in _AGE_BEFORE.finditer(text):
        how_long = _DURATION_BEFORE.search(text[:match.start()]) or _DURATION_AFTER.match(text[match.end():])
        if not how_long:
            return int(match[1])
    match = _AGE_AFTER.search(text) or _AGE_I_AM.search(text)
    return int(match[1]) if match else None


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
    elif pending == "land_acres":
        if number:
            found["land_acres"] = _tidy(float(number[0]))
        elif SAYS_NO.search(text) or NEGATION.search(text) or re.search(r"\b(?:none|nothing|zero)\b", text):
            found["land_acres"] = 0
    elif pending in ("pays_tax", "bpl"):
        if SAYS_NO.search(text) or NEGATION.search(text):
            found[pending] = False
        elif SAYS_YES.search(text):
            found[pending] = True
    elif pending == "occupation" and not found:
        found["occupation"] = "other"


def understand(sentence, states, pending=None):
    """What the sentence says, as profile fields. `pending` is the question on screen."""
    text = _number_words(fold(sentence), pending in ("age", "land_acres"))
    found = {}

    rest = NOT_FARMER.sub(" ", text)
    not_farmer = rest != text
    if not not_farmer and FARMER.search(rest):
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

    state = find_state(text, states)
    if state:
        found["state"] = state

    for field, pattern in (("pays_tax", TAX), ("bpl", BPL)):
        clause = _clause_about(text, pattern)
        if clause and not UNSURE.search(clause):
            found[field] = not NEGATION.search(clause)

    if pending and pending not in found:
        _short_reply(text, pending, found)
    return found
