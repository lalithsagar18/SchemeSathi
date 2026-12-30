"""Picks out what a sentence says about the speaker, in English, Hindi, Telugu,
Kannada, Tamil or Malayalam, in their own letters or (the common words) typed in English letters.

This is pattern matching, not a language model: it knows the words listed here.
backend/ai.py can ask Claude instead when an API key is configured.
"""

import re
import unicodedata
from functools import lru_cache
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
    """NFC without the nukta and joiners, and with one nasal mark, so both spellings match."""
    text = unicodedata.normalize("NFC", text)
    text = re.sub("([ണനരലളക])\u0d4d\u200d", lambda m: _CHILLU[m[1]], text)
    # Hindi writers use the two nasal marks for each other (U+0901 and U+0902: हूँ, हूं).
    return text.replace("\u093c", "").replace("\u0901", "\u0902").replace("\u200c", "").replace("\u200d", "")


def fold(text):
    text = _plain(text).translate(_DIGITS)
    # The danda (U+0964) sits among the Devanagari letters, so it would hide the end of a Hindi word.
    return text.replace("\u00a0", " ").replace("\u2019", "'").replace("\u0964", ".").lower()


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

# Guntur is written like "gunta" plus more in three scripts, so those three look ahead.
_UNITS = (r"(?:(?:acres?|hectares?|gunt(?:a|ha)s?|cents?|ek(?:k?ar(?:aa?l[au]|a|e)?|ad))(?![a-z])|एकड|हेक्टेयर|गुंठ|ఎకర|హెక్టార|గుంట(?!ూర)|సెంట్"
          r"|ಎಕರೆ|ಎಕ್ರೆ|ಏಕರೆ|ಹೆಕ್ಟೇರ|ಗುಂಟೆ|ಸೆಂಟ|ஏக்கர|ஹெக்டேர|குண்ட(?!ூர)|சென்ட|செண்ட|ഏക്ക|ഹെക്ട|ഗുണ്ട(?!ൂ)|സെന്റ)")

# Figures that are neither an age nor acres: sums of money, and land or plot sizes not converted here.
# The lookaheads are for places: Hazaribagh, Lakshadweep, Vellore and Gajwel are not sums or sizes.
_OTHER_AMOUNTS = (
    r"(?:(?:hundreds?|thousands?|lakhs?|lacs?|crores?|rupees?|bighas?|biswa|kanals?|marlas?|katt?has?"
    r"|square|sq(?:ft|yd|m)?|yards?)(?![a-z])"
    r"|हजार(?!ी)|लाख|करोड|सौ(?![\u0900-\u097f])|रुपय|बीघ|बिस्वा|कनाल|मरला|कट्ठ|गज(?![\u0900-\u097f])"
    r"|వేల(?!ూర)|వేలు|లక్ష(?!ద్వీ)|కోట్ల|కోటి|వంద|రూపాయ|కుంట|గజ(?!్)"
    r"|ಸಾವಿರ|ಲಕ್ಷ(?!ದ್ವೀ)|ಕೋಟಿ|ರೂಪಾಯಿ|ಕುಂಟೆ|ಗಜ(?!ೇ)"
    r"|ஆயிரம்|லட்சம்|கோடி|ரூபாய்|ஏக்கா|சதுர|குழி"
    r"|ആയിരം|ലക്ഷം|കോടി|രൂപ|ചതുരശ്ര)"
)


def _listed(first, words):
    """{word: number} for numbers counting up from `first`; other spellings follow a |."""
    return {_plain(spelling): number
            for number, group in enumerate(words.split(), first) for spelling in group.split("|")}


def _tens(words):
    """The same for twenty, thirty, forty and so on."""
    return {word: 10 * number for word, number in _listed(2, words).items()}


# Numbers from 11 to 100 said in words, which is how many people say their age. One to ten stay in
# NUMBER_WORDS, which counts only before a land unit or as an answer on screen, so that
# "my daughter is five" gives the speaker no age.
_ONES = {
    "en": _listed(1, "one two three four five six seven eight nine"),
    "te": _listed(1, "ఒకటి|ఒక్కటి|ఒక్క|ఒక రెండు మూడు నాలుగు ఐదు|అయిదు ఆరు ఏడు ఎనిమిది తొమ్మిది"),
    "kn": _listed(1, "ಒಂದು ಎರಡು ಮೂರು ನಾಲ್ಕು ಐದು ಆರು ಏಳು ಎಂಟು ಒಂಬತ್ತು"),
    "ta": _listed(1, "ஒன்று|ஒன்னு|ஒண்ணு|ஒரு இரண்டு|ரெண்டு மூன்று|மூணு நான்கு|நாலு ஐந்து|அஞ்சு ஆறு ஏழு எட்டு ஒன்பது|ஒம்பது"),
    "ml": _listed(1, "ഒന്ന് രണ്ട് മൂന്ന് നാല് അഞ്ച് ആറ് ഏഴ് എട്ട് ഒമ്പത്|ഒൻപത്"),
}
_TEENS = {
    "en": _listed(11, "eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen"),
    "te": _listed(11, "పదకొండు పన్నెండు పదమూడు పద్నాలుగు|పధ్నాలుగు|పదునాలుగు పదిహేను|పదహేను పదహారు పదిహేడు|పదహేడు"
                      " పద్దెనిమిది|పద్ధెనిమిది పంతొమ్మిది|పందొమ్మిది"),
    "kn": _listed(11, "ಹನ್ನೊಂದು ಹನ್ನೆರಡು ಹದಿಮೂರು ಹದಿನಾಲ್ಕು ಹದಿನೈದು ಹದಿನಾರು ಹದಿನೇಳು ಹದಿನೆಂಟು ಹತ್ತೊಂಬತ್ತು"),
    "ta": _listed(11, "பதினொன்று|பதினொன்னு|பதினோரு பன்னிரண்டு|பன்னெண்டு|பன்னிரெண்டு|பனிரெண்டு"
                      " பதின்மூன்று|பதிமூன்று|பதிமூணு|பதின்மூணு பதினான்கு|பதினாலு பதினைந்து|பதினஞ்சு பதினாறு"
                      " பதினேழு பதினெட்டு பத்தொன்பது|பத்தொம்பது"),
    "ml": _listed(11, "പതിനൊന്ന് പന്ത്രണ്ട് പതിമൂന്ന് പതിനാല് പതിനഞ്ച് പതിനാറ് പതിനേഴ് പതിനെട്ട് പത്തൊമ്പത്|പത്തൊൻപത്"),
}
_TENS = {
    "en": _tens("twenty thirty forty|fourty fifty sixty seventy eighty ninety"),
    "te": _tens("ఇరవై ముప్పై|ముప్ఫై నలభై|నలబై యాభై|ఏభై|యాబై అరవై డెబ్బై|డెబ్భై ఎనభై|ఎనబై తొంభై|తొంబై"),
    "kn": _tens("ಇಪ್ಪತ್ತು ಮೂವತ್ತು ನಲವತ್ತು|ನಲ್ವತ್ತು ಐವತ್ತು ಅರವತ್ತು ಎಪ್ಪತ್ತು ಎಂಬತ್ತು ತೊಂಬತ್ತು"),
    "ta": _tens("இருபது|இருவது முப்பது நாற்பது|நாப்பது ஐம்பது|அம்பது அறுபது எழுபது எண்பது|எம்பது தொண்ணூறு"),
    "ml": _tens("ഇരുപത് മുപ്പത് നാല്പത്|നാൽപത്|നാൽപ്പത് അമ്പത്|അൻപത് അറുപത് എഴുപത് എൺപത് തൊണ്ണൂറ്"),
}
# Hindi has a word of its own for every number.
_HINDI = _listed(11, """ग्यारह बारह तेरह चौदह पंद्रह|पन्द्रह सोलह सत्रह अठारह उन्नीस
    बीस इक्कीस|इकीस बाईस तेईस चौबीस पच्चीस|पचीस छब्बीस सत्ताईस|सताईस अट्ठाईस|अठाईस|अट्ठाइस उनतीस|उन्तीस|उनत्तीस
    तीस इकतीस|इकत्तीस बत्तीस तैंतीस|तेंतीस|तेतीस|तैतीस चौंतीस|चौतीस पैंतीस|पैतीस छत्तीस सैंतीस|सैतीस अड़तीस
    उनतालीस|उन्तालीस चालीस इकतालीस|इक्तालीस बयालीस|बियालीस तैंतालीस|तेतालीस|तैतालीस चवालीस|चौवालीस
    पैंतालीस|पैतालीस|पेंतालीस छियालीस|छयालीस सैंतालीस|सैतालीस अड़तालीस उनचास|उन्चास
    पचास इक्यावन|इकावन बावन तिरपन|तरेपन|त्रेपन चौवन|चव्वन पचपन छप्पन सत्तावन अट्ठावन|अठावन उनसठ|उन्सठ
    साठ इकसठ बासठ तिरसठ|तिरेसठ|त्रेसठ चौंसठ|चौसठ पैंसठ|पैसठ|पेंसठ छियासठ|छयासठ सड़सठ|सरसठ अड़सठ उनहत्तर|उन्हत्तर
    सत्तर इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर|पिचहत्तर|पचत्तर छिहत्तर सतहत्तर|सतत्तर अठहत्तर|अठत्तर
    उन्यासी|उनासी|उनयासी अस्सी इक्यासी बयासी तिरासी चौरासी पचासी छियासी सतासी|सत्तासी अठासी|अट्ठासी नवासी
    नब्बे इक्यानवे बानवे तिरानवे चौरानवे पचानवे|पंचानवे छियानवे सत्तानवे अट्ठानवे|अठानवे निन्यानवे""")

# Tamil, Malayalam and Kannada run the tens and the ones into one word: அறுபத்த + ைந்து, sixty-five.
_STEMS_TA = _tens("இருபத்த|இருவத்த முப்பத்த நாற்பத்த|நாப்பத்த ஐம்பத்த|அம்பத்த அறுபத்த எழுபத்த எண்பத்த|எம்பத்த தொண்ணூற்ற|தொண்ணூத்த")
_STEMS_ML = _tens("ഇരുപത്ത മുപ്പത്ത നാല്പത്ത|നാൽപത്ത|നാൽപ്പത്ത അമ്പത്ത|അൻപത്ത അറുപത്ത എഴുപത്ത എൺപത്ത തൊണ്ണൂറ്റ")
_STEMS_KN = {word[:-1]: number for word, number in _TENS["kn"].items()}
_ENDS = (
    (_STEMS_TA, {"ொன்று": 1, "ொன்னு": 1, "ொண்ணு": 1, "ொரு": 1, "ிரண்டு": 2, "ிரெண்டு": 2, "ினான்கு": 4, "ைந்து": 5, "ஞ்சு": 5,
                 "ாறு": 6, "ேழு": 7, "ெட்டு": 8, "ொன்பது": 9, "ொம்பது": 9}),
    (_STEMS_ML, {"ൊന്ന്": 1, "ിയൊന്ന്": 1, "ിരണ്ട്": 2, "ിമൂന്ന്": 3, "ിനാല്": 4, "ഞ്ച്": 5, "ിയഞ്ച്": 5, "ാറ്": 6,
                 "ിയാറ്": 6, "േഴ്": 7, "ിയേഴ്": 7, "െട്ട്": 8, "ിയെട്ട്": 8, "ൊമ്പത്": 9, "ിയൊമ്പത്": 9, "ൊൻപത്": 9,
                 "ിയൊൻപത്": 9}),
    (_STEMS_KN, {"ೊಂದು": 1, "ೆರಡು": 2, "ಮೂರು": 3, "ನಾಲ್ಕು": 4, "ೈದು": 5, "ಾರು": 6, "ೇಳು": 7, "ೆಂಟು": 8, "ೊಂಬತ್ತು": 9}),
)

# Every number from 11 to 99 that is one word.
SPOKEN = {word: number for table in (*_TEENS.values(), *_TENS.values(), _HINDI) for word, number in table.items()}
SPOKEN.update({_plain(stem + end): tens + ones
               for stems, ends in _ENDS for stem, tens in stems.items() for end, ones in ends.items()})
# இருபத்தி + மூன்று: how a two-word number can begin and end.
_FIRST = {word: number for language in ("en", "te", "kn") for word, number in _TENS[language].items()}
_FIRST.update({stem + vowel: tens for stems, vowels in ((_STEMS_TA, "ிு"), (_STEMS_ML, "ി"))
               for stem, tens in stems.items() for vowel in vowels})
_SECOND = {word: number for table in _ONES.values() for word, number in table.items()}
_SECOND.update({"ಮೂರು": 3, "ನಾಲ್ಕು": 4})
_FIRST.update({word[:-2]: number for word, number in _TENS["kn"].items()})  # ಇಪ್ಪತ್ + ಮೂರು
# Before another word, Malayalam often says a final ് as ു: അഞ്ചു വയസ്സ്.
for _table in (SPOKEN, _SECOND):
    _table.update({word[:-1] + "ു": number for word, number in _table.items() if word.endswith("്")})

_APART = r"\s.,!?।;:()\"'/\-"  # what can stand on either side of a word
_SPOKEN_WORD = re.compile(
    rf"(?<![^{_APART}])(?:({'|'.join(_FIRST)})[ -]*({'|'.join(_SECOND)}|[1-9](?:\.5)?(?= ?{_UNITS}))"
    rf"|([^{_APART}]+))(?![^{_APART}])"
)
_NOT_A_COUNT = re.compile(rf"[ -]*{_plain(_OTHER_AMOUNTS)}")
_HUNDRED = re.compile(_plain(
    rf"(?<![^{_APART}])(?:(?:one|a|एक|ఒక|ಒಂದು|ஒரு|ഒരു)[ -]+)?(?:hundred|सौ|వంద|నూరు|ನೂರು|நூறு|നൂറ[്ു])(?![^{_APART}])"
))
_YEARS_NEXT = re.compile(_plain(
    r"[ -]*(?:years?|yrs?|साल|वर्ष|ఏళ్ల|ఏళ్ళ|ఏండ్ల|సంవత్సర|ವರ್ಷ|ವಯಸ|வயது|வயசு|വയസ)"
))
# Telugu joins the number to "years": అరవై ఐదు + ఏళ్లు -> అరవై ఐదేళ్లు.
_JOINED_ONES = _listed(1, "ఒక్క|ఒక|ఒకట రెండ మూడ నాలుగ ఐద|అయిద ఆర ఏడ ఎనిమిద తొమ్మిద")
_JOINED_WHOLE = {word[:-1]: number for word, number in _TEENS["te"].items()}
_JOINED_WHOLE.update(_tens("ఇరవయ్య|ఇరవైయ ముప్పయ్య|ముప్పైయ|ముప్ఫయ్య నలభయ్య|నలభైయ యాభయ్య|యాభైయ"
                           " అరవయ్య|అరవైయ డెబ్బయ్య|డెబ్బైయ ఎనభయ్య|ఎనభైయ తొంభయ్య|తొంభైయ"))
_JOINED_WHOLE.update({"వంద": 100, "నూర": 100})
_JOINED_YEARS = re.compile(
    rf"(?<![^{_APART}])(?:({'|'.join(_TENS['te'])})\s*)?({'|'.join((*_JOINED_ONES, *_JOINED_WHOLE))})ే(ళ్ల|ళ్ళ|ండ్ల)"
)


def _joined_years(match):
    tens, word, years = match.groups()
    if tens and word in _JOINED_ONES:
        number = _TENS["te"][tens] + _JOINED_ONES[word]
    elif not tens and word in _JOINED_WHOLE:
        number = _JOINED_WHOLE[word]
    else:  # రెండేళ్లు on its own: two years, a child's age or how long
        return match[0]
    return f"{number} ఏ{years}"


def _spoken(match):
    first, second, word = match.groups()
    if _NOT_A_COUNT.match(match.string, match.end()):  # "fifty thousand", "बीस बीघा"
        return match[0]
    if first:
        return str(_tidy(_FIRST[first] + (_SECOND[second] if second in _SECOND else float(second))))
    return str(SPOKEN.get(word, word))


def _spoken_numbers(text, anywhere):
    """"sixty five" -> "65", "अट्ठाईस" -> "28", "అరవై ఐదేళ్లు" -> "65 ఏళ్లు"."""
    text = _JOINED_YEARS.sub(_joined_years, text)
    text = _SPOKEN_WORD.sub(_spoken, text)

    def hundred(match):
        before = match.string[:match.start()].split()
        if before and (before[-1] in NUMBER_WORDS or before[-1] in SPOKEN):  # "two hundred"
            return match[0]
        return "100" if anywhere or _YEARS_NEXT.match(match.string, match.end()) else match[0]

    return _HUNDRED.sub(hundred, text)


def _number_words(text, anywhere):
    """"two acres" -> "2 acres", "sixty five" -> "65". With anywhere=True a bare "two" is converted too."""
    for start, joined, rest, unit in _JOINED_ACRES:
        text = re.sub(f"{start}({'|'.join(joined)}){rest}", lambda m: f"{joined[m[1]]} {unit}", text)
    text = _spoken_numbers(text, anywhere)
    text = re.sub(r"(?<!\S)(?:ఒక|ಒಂದು|ஒரு|ഒരു)\s+(?=\d)", "", text)  # "about 35", not "one 35"
    follow = "" if anywhere else rf"(?=\s+(?:and a half\s+)?{_UNITS})"
    text = re.sub(
        r"([^\s.,!?।]+)" + follow,
        lambda m: str(NUMBER_WORDS.get(m[1], m[1])),
        text,
    )
    text = re.sub(r"(\d+) and a half", r"\1.5", text)
    return re.sub(r"\bhalf (?:an? )?(?=acre|hectare)", "0.5 ", text)


NOT_FARMER = _words(
    r"not a farmer|not farming|किसान नहीं|खेती नहीं|రైతు(?:ను|ని)? (?:కాద|కాను)|వ్యవసాయం చేయను"
    r"|ರೈತ(?:ನ|ಳ)?(?:\s+ಅ)?ಲ್ಲ(?![\u0c80-\u0cff])|(?:ಕೃಷಿ|ಬೇಸಾಯ) (?:ಕೆಲಸ )?ಮಾಡ(?:ುವುದಿಲ್ಲ|ೋದಿಲ್ಲ|ಲ್ಲ|ುತ್ತಿಲ್ಲ)|(?:ಕೃಷಿ|ಬೇಸಾಯ) ಇಲ್ಲ(?![\u0c80-\u0cff])"
    r"|விவசாயி (?:இல்ல|அல்ல)|விவசாயம் (?:செய்ய|பண்ண)(?:வில்லை|லை|ல(?![\u0b80-\u0bff]))|விவசாயம் செய்வதில்லை|விவசாயம் இல்ல(?:ை)?(?![\u0b80-\u0bff])"
    r"|(?:കർഷക|കൃഷിക്കാര)(?:ൻ\s+|ന|യ|ി|\s+)?(?:അ)?ല്ല(?![\u0d00-\u0d7f])|കൃഷി (?:ചെയ്യുന്നില്ല|ചെയ്യാറില്ല|ഇല്ല(?![\u0d00-\u0d7f]))"
    r"|(?:kisaa?n|kheti) (?:nahi|nahin|nhi)\b|(?:rythu|raithu|raitu|raitha)(?:ni|nu)? (?:kaadu|kadu|kaanu|kanu|alla)\b"
    r"|vivasaa?yi (?:illa|illai|alla)\b|vivasaa?yam (?:illa|pannala|seiyala)\b|vyavasaa?yam (?:cheyanu|cheyyanu|ledu)\b"
    r"|karshakan? alla\b|krishi (?:illa|cheyyunnilla)\b"
)
FARM_LABOUR = _words(
    r"\b(?:farm|agricultur(?:al|e))[- ]?(?:labou?r(?:er)?|worker|coolie)s?\b"
    r"|\bwork(?:s|ing)? (?:on|in) (?:other|another|someone(?: else)?'?s)(?: (?:people|person)'?s?)? (?:fields?|farms?)\b"
    r"|खेत(?:ी)? ?(?:का |की |में )?मजदूर(?:ी)?|खेतिहर मजदूर"
    r"|వ్యవసాయ (?:కూలీ|కూలి|కార్మిక)|రైతు కూలీ"
    r"|விவசாய(?:க்)? ?(?:கூலி|தொழிலாளி)"
    r"|ಕೃಷಿ (?:ಕೂಲಿ|ಕಾರ್ಮಿಕ)|കർഷക ?ത്തൊഴിലാളി"
    r"|\b(?:vyavasaa?ya|vivasaa?ya|krishi|rythu) (?:koo?lie?|coolie|ma(?:j|z)(?:doo|du)r)\b"
    r"|\bkhet(?:i)? (?:ka |mein |me )?ma(?:j|z)(?:doo|du)ri?\b"
)
FARMER = _words(
    r"farmer|farming|\bfarm\b|agricultur|cultivat|\bcrops?\b|kisan|kheti|rythu|raithu|raitu"
    r"|\bgrow(?:s|ing)? (?:rice|paddy|wheat|cotton|maize|sugarcane|chill?i(?:es|s)?|groundnuts?|turmeric|pulses|millets?|vegetables)\b"
    r"|किसान|खेती|रैतु|फसल|उगाता|उगाती|उगाते|రైతు|వ్యవసాయ|సేద్యం|పొలం"
    rf"|{_KN}(?:ರೈತ|ಕೃಷಿ|ಬೇಸಾಯ|ವ್ಯವಸಾಯ|ಒಕ್ಕಲು|ಹೊಲ(?![\u0cbc-\u0ccd])|ತೋಟ(?![\u0cbc-\u0ccd]))"  # not ಹೊಲಿಗೆ, stitching
    rf"|{_TA}(?:விவசாய|உழவ|வேளாண்|கிசான்|பயிர்|வயலில்|வயல்)"
    r"|കർഷക|കൃഷി"  # Malayalam compounds: നെൽകൃഷി, rice farming
    rf"|{_ML}(?:കിസാൻ|പാടം|പാടത്ത|തോട്ടം|തോട്ടമ)"
    r"|\bkisaan\b|vivasaa?y|\buzhavar\b|\braitha(?:ru|nu|ne|n)?\b|karshak|\bkrishi\b|vyavasaa?ya|\bsedyam\b"
    r"|\bpolam\b|\bvayalil\b"
    r"|ಬೆಳೀತೀ(?:ವಿ|ನಿ)|ಬೆಳೆಯುತ್ತೀ(?:ವಿ|ನಿ)|ಬೆಳೆಯುತ್ತೇ(?:ವೆ|ನೆ)"  # "we grow"
)
ARTISAN = _words(
    r"\b(?:artisan|craftsman|craftswoman|craftsperson|carpenter|blacksmith|goldsmith|locksmith"
    r"|potter|tailor|barber|washerman|cobbler|mason|sculptor)s?\b"
    r"|\b(?:stitch(?:es|ing)?|sewing|tailoring|carpentry)\b|\b(?:basket|mat|broom|toy|garland|boat) maker|fishing net"
    r"|\b(?:basket|mat|coir) weav(?:er|ing)\b"
    r"|\bmak(?:e|es|ing) (?:clay |earthen )?pot(?:s|tery)?\b|\bpottery\b"
    rf"|{_HI}(?:कारीगर|बढई|लोहार|कुम्हार|सुनार|दर्जी|धोबी|मोची|राजमिस्त्री|मूर्तिकार|सिलाई|टेलर|कारपेंटर"
    r"|नाई(?![\u0900-\u097f])|मिट्टी के (?:बर्तन|घडे|दीये))"
    rf"|{_TE}(?:చేతివృత్తి|వడ్రంగి|కమ్మరి|కుమ్మరి|కంసాలి|స్వర్ణకార|దర్జీ|టైలర్|కార్పెంటర్|కుట్టు"
    r"|మంగలి|క్షురక|నాయీ|చాకలి|రజక|చెప్పులు కుట్ట|బట్టలు కుట్ట|తాపీ|మేస్త్రీ)"
    rf"|{_KN}(?:ಚರ್ಮ ?ಕುಶಲ|ಕರಕುಶಲ|ಬಡಗಿ|ಕಮ್ಮಾರ|ಕುಂಬಾರ|ಅಕ್ಕಸಾಲಿ|ದರ್ಜಿ|ಟೈಲರ|ಹೊಲಿಗೆ|ಕ್ಷೌರಿಕ|ಮಡಿವಾಳ|ಚಮ್ಮಾರ|ಚಪ್ಪಲಿ ?ಹೊಲ[ಿೀ]|ಮೇಸ್ತ್ರಿ"
    r"|ಗಾರೆ ಕೆಲಸ|ಶಿಲ್ಪಿ|ಕಾರ್ಪೆಂಟರ)"
    rf"|{_TA}(?:கைவினை|மண்பாண்ட|சலூன்|தச்ச|கொல்ல(?:ர்|ன்)|குயவ|பொற்கொல்ல|தட்டார|தையல்|தைக்கிற|டெய்லர|சவர|முடி ?திருத்த|பார்பர|சலவை"
    r"|வண்ணா|செருப்பு தை|கொத்தனார|சிற்பி|கார்பெண்டர|கார்பென்டர|மேஸ்திரி)"
    rf"|{_ML}(?:കരകൗശല|ആശാരി|മരപ്പണി|കൊല്ലൻ|കൊല്ലപ്പണി|കുശവ|മൺപാത്ര|തട്ടാൻ|സ്വർണപ്പണി|സ്വർണ്ണപ്പണി|തയ്യൽ|ടെയ്ല[ർറ]|ബാർബ[ർറ]"
    r"|മുടിവെട്ട|അലക്കു|ചെരുപ്പ് ?(?:കുത്തി|നന്നാക്ക|തുന്ന)|മേസ്തിരി|കൽപ്പണി|ശില്പി|കാർപെന്റ[ർറ])"
    r"|\b(?:darzi|darji|kumhar|mochi|lohar|silai|vadrangi|kammari|kummari|thaiyal|thayyal)\b"
)
# Selling by the road: the only job words that can reach across a whole sentence.
_ROADSIDE = r"sell.*\b(?:street|road|roadside|footpath|pavement|cart)\b|\b(?:street|road|roadside|footpath|pavement|cart)\b.*sell"
VENDOR = _words(
    r"vendor|hawker|thela|rehri|street (?:shop|stall|seller)|" + _ROADSIDE +
    r"|\bsell(?:s|ing)? (?:vegetables|fruits|flowers|fish|tea|chai|snacks)\b|\b(?:vegetable|fruit|flower|fish|tea) (?:seller|stall|cart|shop)"
    r"|रेहडी|ठेला|ठेले|फेरी|पटरी|सडक पर|सब्जी बेच|सब्जी का ठेला|फल बेच|मछली बेच|चाय की दुकान"
    r"|వీధి|తోపుడు|రోడ్డు పక్క|(?:కూరగాయలు|పండ్లు|పూలు|చేపలు) ?అమ్"
    r"|ಬೀದಿ ?(?:ಬದಿ|ವ್ಯಾಪಾರ)|ಬೀದಿ.{0,40}ಮಾರ|ತಳ್ಳು(?:ವ)? ?ಗಾಡಿ|ರಸ್ತೆ ?ಬದಿ|(?:ತರಕಾರಿ|ಹಣ್ಣಿನ|ಹೂವಿನ|ಮೀನಿನ)\S* ಗಾಡಿ|(?:ತರಕಾರಿ|ಹಣ್ಣು|ಹೂ|ಹೂವು|ಮೀನು)\S* (?:ಮಾರ|ವ್ಯಾಪಾರ)"
    r"|(?:ಚಹಾ|ಟೀ) ಅಂಗಡಿ"
    r"|(?:టీ|చాయ్|టిఫిన్|ఇడ్లీ|బజ్జీల|జ్యూస్|పండ్ల|పూల|కూరగాయల) బండి"
    r"|தள்ளுவண்டி|சாலையோர|தெருவோர|நடைபாதை|தெரு ?வியாபார|தெரு.{0,40}(?:விற்|விக்)"
    r"|(?:காய்கறி|காய்|பழம்|பழ|பூக்கள்|பூ|மீன்) ?(?:விற்|விக்|வித்து|வியாபார|கடை)|பூக்கடை|டீ ?கடை"
    r"|ഉന്തുവണ്ടി|വഴിയോര|തെരുവ്? ?കച്ചവട|(?:പച്ചക്കറി|പഴം|പഴ|പൂ|മീൻ|മീന)\S* ?(?:വിൽ|വിറ്റ|കച്ചവട)|ചായക്കട|തട്ടുകട"
    r"|\b(?:sabzi|sabji|sabziyan|phal|phool|machh?li) (?:bech|ka thela|ki (?:thadi|rehdi))|\brehdi\b|\bferi ?wal"
    r"|\b(?:koo?ra ?gayalu?|pandlu|poolu) amm|\bkaa?ikari (?:vikk|vitt|virk|viy?aa?par|kadai)|\bthallu ?vandi\b"
    r"|\btarakari (?:mar|vyapara)|\bpachakkari (?:vil|vitt|kachavada|kada)|\bthattukada\b"
)

# Work that none of the four options names, or might or might not fit. It is never guessed.
UNLISTED_WORK = _words(
    r"\b(?:weaver|weaving|handloom|fisher(?:man|men|woman)?|fishing|milk ?(?:man|woman|seller)|dairy|shop ?keeper|kirana)\b"
    r"|\b(?:run|runs|running|own|owns|have|has) (?:a |an |my )?(?:small |own )?(?:\S+ )?(?:shop|store|business)\b"
    rf"|{_HI}(?:बुनकर|मछुआर|दूधवाल|किराना|दुकानदार|दुकान चला)"
    rf"|{_TE}(?:నేత (?:పని|కార)|చేనేత|మగ్గం|మత్స్యకార|కిరాణ|పాల వ్యాపార|దుకాణం (?:ఉంది|నడుపు))"
    rf"|{_KN}(?:ನೇಕಾರ|ಮೀನುಗಾರ|ಕಿರಾಣಿ|ಹಾಲು ವ್ಯಾಪಾರ|ಅಂಗಡಿ (?:ಇದೆ|ನಡೆಸ))"
    rf"|{_TA}(?:நெசவ|மீனவ|பால்கார|மளிகை|கடை (?:வைத்த|நடத்த))"
    rf"|{_ML}(?:നെയ്ത്ത|മത്സ്യത്തൊഴിലാളി|പാൽക്കാര|പലചരക്ക|കട (?:നടത്ത|ഉണ്ട്))"
    r"|\b(?:bunkar|machhuar|doodhwal|dukaandaar|dukandar)"
)

# Named work that is none of the four. A teacher or nurse counts only as "I am", because people
# also speak of their teacher or the nurse.
OTHER_WORK = _words(
    r"\b(?:security guard|daily[- ]wage|domestic (?:work|worker|help))\b|\bdrive (?:an? )?(?:auto|taxi|cab|truck|lorry|bus|rickshaw)\b"
    r"|\b(?:i am|i'm|im|work(?:s|ing)? as|job as) (?:an? )?(?:\S+ )?(?:guard|watchman|driver|labou?rer|coolie|maid|teacher|nurse"
    r"|peon|clerk|sweeper|cleaner|electrician|plumber|painter|welder|mechanic|engineer)\b"
    rf"|{_HI}(?:चौकीदार|गार्ड(?![\u0900-\u097f])|ड्राइवर|(?:ऑटो|रिक्शा|टैक्सी|गाडी|ट्रक|बस) चला|मजदूर|दिहाडी|झाडू(?! बना)|पोंछा|पोछा"
    r"|घरों में काम|बर्तन धो|(?:शिक्षक|टीचर|नर्स) हूं|चपरासी|सफाई कर|नौकरी करत)"
    rf"|{_TE}(?:సెక్యూరిటీ గార్డ|వాచ్మన్|డ్రైవర్|ఆటో (?:నడ|తోల)|కూలి (?:పని|పనుల)|కూలీ|ఇళ్లలో పని|పాచి పని|(?:టీచర్|నర్స్)గా|ఉద్యోగం చేస్)"
    rf"|{_KN}(?:ಸೆಕ್ಯೂರಿಟಿ ಗಾರ್ಡ|ವಾಚ್ಮನ್|ಡ್ರೈವರ್|ಆಟೋ ಓಡಿಸ|ಕೂಲಿ ಕೆಲಸ|ದಿನಗೂಲಿ|ಮನೆಗೆಲಸ)"
    rf"|{_TA}(?:செக்யூரிட்டி (?:கார்ட|வேலை)|வாட்ச்மேன்|டிரைவர்|ஓட்டுனர்|ஆட்டோ ஓட்ட|கூலி(?:த்)? ?வேலை|வீட்டு வேலை)"
    rf"|{_ML}(?:സെക്യൂരിറ്റി (?:ഗാർഡ|ജോലി)|വാച്ച്മാൻ|ഡ്രൈവർ|ഓട്ടോ ഓടി|കൂലിപ്പണി|വീട്ടുജോലി)"
    # Out of work is not farming, studying, a craft or selling either.
    r"|\b(?:unemployed|jobless)\b|\bno job\b(?! card)"
    rf"|{_HI}(?:बेरोजगार|बेरोजगारी)|{_TE}నిరుద్యోగ|{_KN}ನಿರುದ್ಯೋಗ|{_TA}வேலை(?:யில்லா| இல்லா)|{_ML}(?:തൊഴിൽരഹിത|തൊഴിൽ രഹിത)"
    r"|\b(?:ma(?:j|z)(?:doo|du)r(?:i)?|dihadi|koolie?|coolie|house ?maid)\b|\bkuli (?:pani|kelsa|kelasa|velai)\b"
    r"|\b(?:veettu velai|veettujoli|mane ?kelasa|intlo pani)\b|\bghar(?:on)? (?:mein|me) kaam\b|\bas an? maid\b"
    r"|\bwork(?:s|ing)? (?:on|in) (?:other|another|someone(?: else)?'?s)(?: (?:people|person)'?s?)? (?:fields?|farms?)\b"
    r"|\b(?:clean(?:s|ing)? (?:(?:other )?people'?s )?(?:houses|homes)|housekeeping)\b"
    r"|\bjhad[uo]o? (?:pocha|poncha|katka)\b|\bbartan (?:dho|manj)|ಮನೆ ?(?:ಗೆ)?ಕೆಲಸ"
    r"|\bfood delivery\b|\bdelivery (?:boy|partner|agent|executive)\b"
    # "I have no job", "my work is gone"
    rf"|{_HI}(?:नौकरी (?:चली ग[ईय]|छूट ग[ईय]|नहीं (?:है|रही|मिल))|काम (?:नहीं (?:है|मिल)|छूट))"
    rf"|{_TE}(?:ఉద్యోగం (?:లేదు|పోయిం|ఊడిం)|(?:ఏ )?పని (?:లేదు|లేక|దొరకడం లేదు))"
    rf"|{_TA}வேலை (?:எதுவும் |ஒன்றும் |ஏதும் )?(?:இல்ல(?:ை)?(?![\u0b80-\u0bff])|போயிடு|போயிட|போச்சு)"
    rf"|{_KN}ಕೆಲಸ (?:ಇಲ್ಲ(?![\u0cbf-\u0ccd])|ಹೋಯ|ಹೋಗಿ|ಸಿಗ(?:ುತ್ತಿಲ್ಲ|ಲ್ಲ))"
    rf"|{_ML}(?:ജോലി|പണി) (?:ഇല്ല(?!ം)|പോയി|നഷ്ട|കിട്ടുന്നില്ല)"
    # at home without work, or no longer able to go to it
    r"|\bsitting (?:at )?home (?:since|for|without|jobless)\b(?![^.!?]*\b(?:stud\w+|prepar\w+|exams?)\b)"
    r"|\b(?:not able|unable|cannot|can't|can not) (?:to )?(?:go (?:for|to) )?(?:coolie |daily wage |any )?(?:work|job)\b(?! (?:out|it|this|the|with|today|tomorrow)\b)"
    r"|काम पर (?:नहीं जा|जा नहीं) (?:पा|सक)|పనికి (?:వెళ్లలేక|వెళ్ళలేక|పోలేక)"
    r"|வேலைக்கு போக (?:முடியல|முடியவில்லை|முடியாது)"
    r"|ಕೆಲಸಕ್ಕೆ ಹೋಗ(?:ಲು |ೋಕೆ )?ಆಗ(?:ಲ್ಲ|ುವುದಿಲ್ಲ|ುತ್ತಿಲ್ಲ)|പണിക്ക് പോകാൻ (?:വയ്യ|കഴിയില്ല|പറ്റില്ല|പറ്റുന്നില്ല)"
)
# Running the home is none of the four, and many women give it as their work.
HOMEMAKER = _words(
    r"\bhouse[- ]?wi(?:fe|ves)\b|\bhome[- ]?makers?\b"
    r"|\b(?:look(?:s|ing)? after|tak(?:e|es|ing) care of|manag(?:e|es|ing)) (?:the |my |our )?(?:house(?:hold)?|home)\b"
    rf"|{_HI}(?:गृहिणी|गृहणी|हाउस ?वाइफ|घरेलू (?:महिला|औरत)|घर (?:संभाल|सम्भाल)|घर का काम (?:कर|देख))"
    rf"|{_TE}(?:గృహిణి(?!(?:ని)? (?:కాద|కాను))|హౌస్ ?వైఫ్|ఇంటి (?:పని|పనులు) (?:చే|చూ))"
    rf"|{_KN}(?:ಗೃಹಿಣಿ|ಹೌಸ್ ?ವೈಫ್)"
    rf"|{_TA}(?:இல்லத்தரசி|குடும்பத் ?தலைவி|ஹவுஸ் ?வைஃப்)"
    rf"|{_ML}(?:വീട്ടമ്മ|ഹൗസ് ?വൈഫ്)"
    r"|\b(?:gruhini|grihini|illatharasi|veettamma|gharelu (?:mahila|aurat)|ghar (?:sambh?al|ka kaam (?:kar|dekh)))"
)

_AGE_BEFORE = _words(
    r"(\d{1,3})\s*-?\s*(?:years?\b|yrs?\b|साल|वर्ष|बरस|ఏళ్ల|ఏళ్ళ|ఏండ్ల|సంవత్సర"
    r"|ವರ್ಷ|ವಯಸ್ಸ|ವಯಸ|ಪ್ರಾಯ|வயது|வயசு|வயதா|வயசா|വയസ്സ|വയസ|പ്രായ)"
)
# The same in English letters: "50 saal", "40 vayasu", "umar 55". Two figures at least, so that a
# loan for "2 saal" or a child called in by the name Umar gives nobody an age.
_AGE_BEFORE_TYPED = _words(r"\b(\d{2,3})\s*(?:saal|sal|varsha?|y?ellu|vayas[a-z]*|vayathu)\b")
_AGE_AFTER_TYPED = _words(
    r"\b(?:umar|umr|umra|vayas(?:u|su|a)?|vayassu|vayathu|prayam)\b\D{0,15}(\d{2,3})"
    rf"(?!\.?\d| ?(?:{_UNITS}|{_OTHER_AMOUNTS}))"
)
# Not a figure for land: "my age is thirty five, 2 acres" must not read 2 as the age.
_AGE_AFTER = _words(
    r"(?:\baged?\b|उम्र|उमर|आयु|వయస్సు|వయసు|ವಯಸ್ಸು|ವಯಸು|ಪ್ರಾಯ|வயது|வயசு|വയസ്സ്|വയസ്|പ്രായം)\D{0,15}(\d{1,3})"
    rf"(?!\.?\d| ?(?:{_UNITS}|{_OTHER_AMOUNTS}))"
)
_AGE_I_AM = _words(
    r"(?:\b(?:i am|i'm|im|my age is)|मैं|నేను|ನಾನು|நான்|ഞാൻ) (\d{1,3})\b"
    rf"(?!\.?\d| ?(?:{_UNITS}|{_OTHER_AMOUNTS}|years?|yrs?|साल|वर्ष|बरस|సంవత్సర|ఏళ్ల|ఏళ్ళ|ఏండ్ల|ವರ್ಷ|வருஷ|வருட|ஆண்ட|വർഷ|കൊല്ല))"
)
# "65 का हो गया हूं", "पटना का 40 का हूं": a man or woman saying how old they are.
_AGE_HINDI_SELF = _words(
    r"(?<!वार्ड )(?<!सेक्टर )(?<!नंबर )\b(\d\d) (?:का|की) (?:हो (?:गया|गई|गयी|चुका|चुकी) )?हूं"
)
# "male, 23" and "23, male": how people list themselves.
_AGE_LISTED = _words(
    rf"\b(?:male|female|man|woman),\s*(\d\d)\b(?!\.?\d| ?(?:{_UNITS}|{_OTHER_AMOUNTS}))|\b(\d\d),\s*(?:male|female)\b"
)
# "farming for 10 years" and "10 साल से" say how long, not how old.
_DURATION_BEFORE = _words(
    r"\b(?:for|since|last|past)\s+(?:the\s+(?:last|past)\s+)?(?:(?:about|around|over|nearly|almost|more than)\s+)?$"
    r"|\bpichh?le\s+$"
)
# The speaker giving their own age. "I am a 30 year old" and "my age is 30" are about nobody else.
_I_AM_AGE = _words(
    r"(?:(?<![a-z])(?:i am|i'm|im)(?: (?:a|an|aged))?|\b(?:main|mai)"
    rf"|{_HI}मैं|{_TE}నేను|{_KN}ನಾನು|{_TA}நான்|{_ML}ഞാൻ)"
    r"[\s,:]{0,3}(?:(?:एक|ఒక|ಒಬ್ಬ|ஒரு|ഒരു) )?$"
)
_MY_AGE = _words(
    r"(?:\b(?:my|meri) (?:age|umar|umr|umra)(?: is| hai)?"
    rf"|{_HI}मेरी (?:उम्र|आयु|उमर)(?: है)?|{_TE}నా (?:వయసు|వయస్సు)|{_KN}ನನ್ನ (?:ವಯಸ್ಸು|ವಯಸು)"
    rf"|{_TA}என் (?:வயது|வயசு)|{_ML}എന്റെ (?:പ്രായം|വയസ്സ്))[\s,:]{{0,3}}$"
)
# "నాకు 40", "to me, 40 years": their own age too, unless a child is named next ("నాకు 30 ఏళ్ల కొడుకు").
_TO_ME_AGE = _words(
    rf"(?:\b(?:naaku|nanage|enakku|enikku)|{_TE}నాకు|{_KN}ನನಗೆ|{_TA}எனக்கு|{_ML}എനിക്ക്)[\s,:]{{0,3}}$"
)
# "4 year old daughter", "4 साल की बेटी": the figure describes whoever is named next.
_UNIT_NEXT = (
    r"\s*-?\s*(?:years?|yrs?|साल|वर्ष|बरस|సంవత్సరాల|సంవత్సరం|ఏళ్ల|ఏళ్ళ|ఏండ్ల|ವರ್ಷದ|ವರ್ಷ|வயது|வயசு|വയസ്സ|വയസ)"
    r"[^\s.,;!?]*"
    r"(?:[\s-]+(?:old|old's|का|की|के|గల|వయసు|వయస్సు|வயதுள்ள|வயதான|പ്രായമുള്ള|small|little|young|school[- ]going"
    r"|छोटी|छोटा|చిన్న|ಚಿಕ್ಕ|சிறிய|ചെറിയ|एक|ఒక|ಒಬ್ಬ|ஒரு|ഒരു))*[\s-]+"
)
_CHILD_NEXT = _words(
    _UNIT_NEXT + r"(?:son|daughter|child|kid|baby|grand[a-z]+|बेटा|बेटे|बेटी|बेटि|बच्च"
    r"|బాబు|పాప(?!ం)|కూతు|కొడుకు|బిడ్డ|కుమార|పిల్ల"
    r"|ಮಗ(?!\u0ccd)|ಮಕ್ಕಳ|ಪಾಪು|மகன|மகள(?!ிர்)|குழந்தை|பாப்பா|பிள்ளை|മകൻ|മകൾ|മകന|മകള|കുട്ടി|കുഞ്ഞ|മോൻ|മോൾ)"
)
_ADULT_NEXT = _words(
    _UNIT_NEXT + r"(?:mother|father|mom|mum|dad|wife|husband|parents?|माँ|मां|माता|पिता|पापा|पत्नी|पति"
    r"|అమ్మ|నాన్న|తల్లి|తండ్రి|భార్య|భర్త|ತಾಯಿ|ತಂದೆ|ಅಮ್ಮ|ಅಪ್ಪ|ಹೆಂಡತಿ|ಗಂಡ|அம்மா|அப்பா|தாய்|தந்தை|மனைவி|கணவ"
    r"|അമ്മ|അച്ഛ|ഭാര്യ|ഭർത്താ)"
)
# "farmer, 45, Guntur": two figures on their own after a comma.
_AGE_BARE = _words(r"(?<!\d)[,;]\s*(\d\d)\s*(?=$|;|,(?!\d)|\.(?!\d))")
_DURATION_AFTER = _words(
    r"\s*(?:of\s+)?(?:experience|farming|ago|back|since)\b"
    r"|[\u0900-\u097f]*\s*(?:से|पहले|तक|बाद|पुराना|पुरानी|पुराने|हो (?:गए|गये|गया|चुके|चुका)|का अनुभव|के अनुभव)"
    r"(?![\u0900-\u097f])"
    r"|[\u0c00-\u0c7f]*?(?:గా(?![\u0c00-\u0c7f])|యింది|ైంది|\s*(?:నుంచి|నుండి|క్రితం|అనుభవం|పాటు|పాత|అయింది|అయ్యింది))"
    r"|[\u0c80-\u0cff]*?(?:ಿಂದ|\s*ಇಂದ|\s*ಹಿಂದೆ|\s*ಅನುಭವ)(?![\u0c80-\u0cff])"
    r"|\s*(?:(?:ka|ki|ke|se) (?:kheti|anubhav|loan|karz|karja|beema|bima)"
    r"|(?:se|pehle|tak|baad|mein|ke liye|ho (?:gaye|gaya|gayi|chuke|chuka)|nunchi|nundi|krindata|inda|hinde)\b)"
)

_ACRES = _words(r"(\d+(?:\.\d+)?)\s*(?:acres?\b|ek(?:k?ar(?:aa?l[au]|a|e)?|ad)\b|एकड|ఎకర|ಎಕರೆ|ಎಕ್ರೆ|ಏಕರೆ|ஏக்கர|ஏக்கா|ഏക്ക)")
_GUNTAS = _words(r"(\d+(?:\.\d+)?)\s*(?:gunt(?:a|ha)s?\b|गुंठ|గుంట(?!ూర)|ಗುಂಟೆ|குண்ட(?!ூர)|ഗുണ്ട(?!ൂ))")
_CENTS = _words(r"(\d+(?:\.\d+)?)\s*(?:cents?\b|సెంట్|ಸೆಂಟ|சென்ட|செண்ட|സെന്റ)")
_HECTARES = _words(r"(\d+(?:\.\d+)?)\s*(?:hectares?\b|हेक्टेयर|హెక్టార|ಹೆಕ್ಟೇರ|ஹெக்டேர|ഹെക്ട)")
NO_LAND = _words(
    r"\bno (?:own )?land\b|(?:don'?t|do not) (?:own|have) (?:any )?(?:own )?land|landless"
    r"|(?:जमीन|भूमि) नहीं|భూమి లేదు"
    r"|(?:ಜಮೀನು|ಭೂಮಿ|ಹೊಲ) ಇಲ್ಲ|நிலம(?:்|ே) ?(?:எதுவும் )?(?:இல்ல|கிடையாது)|நிலமில்ல"
    r"|(?:ഭൂമി|സ്ഥലം) ?ഇല്ല|(?:ഭൂമി|സ്ഥലമ?)യില്ല|സ്ഥലമില്ല"
    r"|\b(?:zameen|jameen|zamin|jamin|bhoomi|bhumi|polam|nilam)(?: bhi)? (?:nahi|nahin|nhi|ledu|illa|illai)\b"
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
    r"|\b(?:meri|apni|hamari) (?:zameen|jameen|zamin|jamin|khet)\b|\bsonth?a\b"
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
    r"|\bmere naam (?:pe |par )?(?:nahi|nahin|nhi)\b"
)
# Words about farm land, so that "my own house" says nothing about it.
LAND_WORDS = _words(
    r"\blands?\b|\bacres?\b|\bfarm\b|\bfields?\b|जमीन|भूमि|खेत|భూమి|పొలం|ఎకర|ಜಮೀನ|ಭೂಮಿ|ಹೊಲ|ಎಕರೆ"
    r"|நிலம|நிலத்த|ஏக்கர|வயல|ഭൂമി|ഏക്ക|പാടം"
    r"|\b(?:zameen|jameen|zamin|jamin|bhoomi|bhumi|polam|nilam)\b"
)

TAX = _words(
    r"income[- ]?tax|\btax[- ]?payer|आयकर|इनकम ?टैक्स|ఆదాయపు ?పన్ను|ఇన్కమ్ ?ట్యాక్స్"
    r"|ಆದಾಯ ?ತೆರಿಗೆ|ಇನ್ಕಮ್ ?ಟ್ಯಾಕ್ಸ್|வருமான ?வரி|இன்கம் ?டாக்ஸ்|ആദായ ?നികുതി|ഇൻകം ?ടാക്സ്"
)
BPL = _words(
    r"\bbpl\b|below (?:the )?poverty|white (?:ration )?card|बीपीएल|गरीबी रेखा|తెల్ల రేషన్|తెల్ల కార్డు"
    r"|బీపీఎల్|బిపిఎల్|దారిద్ర్య ?రేఖ"
    r"|ಬಿಪಿಎಲ್|ಬಡತನ ರೇಖೆ|பிபிஎல்|வறுமைக் ?கோட்|ബിപിഎൽ|ദാരിദ്ര്യ ?രേഖ"
)
NEGATION = _words(
    r"\b(?:no|not|don'?t|didn'?t|never|nahi|nahin|nhi|ledu|illa|illai|kaadu)\b|नहीं|లేదు|కట్టను|కట్టలేదు|కట్టము|కట్టం"
    r"|కాదు|కాను(?![\u0c00-\u0c7f])|அல்ல(?![\u0b80-\u0bff])|യല്ല(?![\u0d00-\u0d7f])"
    r"|ಇಲ್ಲ(?![\u0cbf-\u0ccd])|ಿಲ್ಲ(?![\u0cbf-\u0ccd])|ಟ್ಟಲ್ಲ|ಅಲ್ಲ(?![\u0c80-\u0cff])"
    r"|இல்லை|ில்லை|இல்ல(?![\u0b80-\u0bff])|ில்ல(?![\u0b80-\u0bff])|கட்டல(?![\u0b80-\u0bff])|மாட்டே|கிடையாது"
    r"|ഇല്ല(?!ം)|(?<!ജ)ില്ല(?!േജ|റ|്)|അല്ല(?!െങ്കിൽ)"  # not ജില്ല, വില്ലേജ്, ചില്ലറ or ബില്ല്
)
UNSURE = _words(
    r"not sure|don'?t know|do not know|no idea|पता नहीं|मालूम नहीं|తెలియదు"
    r"|ಗೊತ್ತಿಲ್ಲ|ತಿಳಿದಿಲ್ಲ|ಖಚಿತವಿಲ್ಲ|தெரியாது|தெரியல|അറിയില്ല|ഉറപ്പില്ല"
)
SAYS_NO = _words(
    r"^\s*(?:no|nope|nahi|nahin|nhi|ledu|kaadu|illa|illai)\b"
    r"|^\s*नो(?![\u0900-\u097f])|^\s*నో(?![\u0c00-\u0c7f])|కాదు"
    # The lookaheads keep "ಇಲ್ಲಿ" (here), "இல்லத்தரசி" (homemaker) and "ഇല്ലം" (house) from reading as no.
    r"|^\s*(?:ಇಲ್ಲ(?![\u0cbf-\u0ccd])|ಅಲ್ಲ(?![\u0cbf-\u0ccd])|ನೋ(?![\u0c80-\u0cff]))"
    r"|^\s*(?:இல்ல(?!த)|நோ(?![\u0b80-\u0bff]))|^\s*(?:ഇല്ല(?!ം)|അല്ല(?!െങ്കിൽ)|നോ(?![\u0d00-\u0d7f]))"
)
SAYS_YES = _words(
    r"^\s*(?:yes|yeah|yep|haan|ha|avunu|howdu|haudu|aama+|athe|i do|i did|i pay|i have)\b"
    r"|^\s*(?:यस|है|हैं)(?![\u0900-\u097f])|^\s*ఎస్(?![\u0c00-\u0c7f])"
    r"|हां|हाँ|भरता|भरती|भरा|అవును|ఔను|ఉంది|కడతా|కట్టాను"
    r"|^\s*(?:ಹೌದು|ಹೂಂ|ಎಸ್(?![\u0c80-\u0cff]))|ಇದೆ|ಕಟ್ಟುತ್ತೇನೆ|ಕಟ್ತೀನಿ|ಕಟ್ಟಿದ್ದೇನೆ|ಕಟ್ಟಿದೆ"
    r"|^\s*(?:ஆமா|ஆம்|எஸ்(?![\u0b80-\u0bff]))|உண்டு(?![\u0b80-\u0bff])|இருக்கு|உள்ளது|கட்டுகிறேன்|கட்டறேன்|கட்டுறேன்"
    r"|^\s*(?:അതെ|യെസ്)|ഉണ്ട്"
)
_CLAUSE = _words(
    r"[.,;!?।]|\band\b| और | మరియు | ಮತ್ತು | மற்றும் | കൂടാതെ "
    r"|\bbut\b| (?:लेकिन|मगर|కానీ|ಆದರೆ|ஆனால்|പക്ഷേ|പക്ഷെ) "
)
# Voice typing gives no full stops, so "i have a bpl card i don't have gas" must still be two
# statements, or the "don't" spills onto the card. English puts "not" first, so a new "I", "my"
# or "no" starts the next statement, unless a word such as "in" or "who" ties it to this one.
_TIED = "who that whom which whether if sure know think have has got get in of for to with on at from by about".split()
_NEXT_IN_ENGLISH = (
    r"(?<=\s)" + "".join(rf"(?<!\b{word} )" for word in _TIED)
    + r"(?=(?:i|we|my|our)\b(?! (?:think|mean|guess)\b))"
    # Only "no gas" and "not a ...": in "BPL card not there" the "not" belongs to the card.
    r"|(?<=\s)(?=(?:no(?! +(?:i|we|idea|clue)\b)|not (?:a|an|the|any))\b +\S)"
)
# The Indian languages put "not" last. A statement can end after its "है" or "లేదు", or before the
# speaker's next "I" or "my", but only when what follows is a statement with an ending of its own:
# "नहीं है मेरे पास कार्ड" stays whole.
_ENDINGS_SAID = ("ఉంది", "ఉన్నాయి", "లేదు", "లేవు", "కాదు", "கிடையாது", "இல்லை", "ில்லை", "இருக்கு", "உண்டு",
                 "ಇಲ್ಲ", "ಿಲ್ಲ", "ಇದೆ", "ಅಲ್ಲ", "ഇല്ല", "ില്ല", "ഉണ്ട്", "ുണ്ട്", "അല്ല")
_ENDED = "|".join([rf"(?<= {word})" for word in ("है", "हैं", "हूं", "hai", "hain", "hoon", "ledu", "illa", "illai")]
                  + [rf"(?<={word})" for word in _ENDINGS_SAID])
# Also the endings of "I do" and "I am doing", which close a statement without one of those words.
_FIRST_PERSON = ("ాను", "ேன்", "ೇನೆ", "ೀನಿ", "ുന്നു")
_FULL = rf"(?:{NEGATION.pattern}|{'|'.join((*_ENDINGS_SAID, *_FIRST_PERSON))}|है|हूं|\bhai\b|\bhoon\b)"
_SPEAKS_AGAIN = (
    r"(?:(?:मैं|हम|मेरे|मेरा|मेरी|हमारे|हमारा|हमारी|मुझे|हमें)(?![\u0900-\u097f])"
    r"|(?:నేను|మేము|నాకు|మాకు|నా|మా)(?![\u0c00-\u0c7f])"
    r"|(?:நான்|நாங்க|நாங்கள்|எனக்கு|எங்களுக்கு|எங்களிடம்|என்னிடம்|என்|எங்க)(?![\u0b80-\u0bff])"
    r"|(?:ನಾನು|ನಾವು|ನನಗೆ|ನಮಗೆ|ನನ್ನ|ನಮ್ಮ)(?![\u0c80-\u0cff])"
    r"|(?:ഞാൻ|ഞങ്ങൾ|എനിക്ക്|ഞങ്ങൾക്ക്|എന്റെ|ഞങ്ങളുടെ)(?![\u0d00-\u0d7f]))"
)
_STATEMENT = _words(
    rf"{_CLAUSE.pattern}|{_NEXT_IN_ENGLISH}"
    rf"|(?:{_ENDED})(?= .*{_FULL})"
    rf"|(?<=\s)(?={_SPEAKS_AGAIN}.*{_FULL})"
)

# "My mother is a widow" says nothing about the speaker.
RELATIVE = _words(
    r"(?<!house )(?<!house-)"  # "house wife" is the speaker's own work
    r"\b(?:mothers?|mom|mum|mummy|fathers?|dad|daddy|wife|wives|husbands?|misters?|sons?|daughters?|brothers?|sisters?|grand[a-z]*"
    r"|aunt(?:y|ie)?s?|uncles?|friends?|neighbou?rs?)(?:'s)?\b"
    rf"|{_HI}(?:मां|माँ|माता|पिता|पापा|पत्नी|बीवी|पति|बेटा|बेटे|बेटी|बेटि|भाई|बहन|दादा|दादी|नाना|नानी|दोस्त|पडोसी|आंटी)"
    rf"|{_ML}(?:മോൻ|മോൾ|മോന|മോള)"
    rf"|{_TE}(?:అమ్మ(?![\u0c3e-\u0c4d])|తల్లి|నాన్న|తండ్రి|భార్య|భర్త|కొడుకు|కూతు|కుమారు|కుమార్తె|అన్నయ్య|తమ్ముడ|అక్క(?!డ)|చెల్లి|స్నేహిత)"
    rf"|{_KN}(?:ಅಮ್ಮ(?![\u0cbe-\u0ccd])|ತಾಯಿ|ಅಪ್ಪ(?![\u0cbe-\u0ccd])|ತಂದೆ|ಹೆಂಡತಿ|ಪತ್ನಿ|ಗಂಡ(?![\u0cb8])|ಪತಿ|ಮಗ(?![\u0c80-\u0cff])|ಮಗನ|ಮಗಳ|ಅಣ್ಣ|ಅಕ್ಕ(?![\u0cbf\u0caa\u0cb8])|ತಂಗಿ|ಸ್ನೇಹಿತ)"
    rf"|{_TA}(?:அம்மா|தாய்|அப்பா|தந்தை|மனைவி|கணவ|மகன|மகள(?!ிர்)|பையன|அண்ண|தம்பி|அக்கா|தங்கை|நண்ப)"
    rf"|{_ML}(?:അമ്മ(?![\u0d3e-\u0d4c])|അച്ഛ|ഉമ്മ|ഭാര്യ|ഭർത്താ|മകൻ|മകൾ|മകന|മകള|സഹോദര|ചേട്ട|ചേച്ചി|അനിയ|സുഹൃത്ത)"
    r"|\b(?:mere|meri|mera|hamare|hamari|maa|naa|en|enga|ennoda|nanna|ente) (?:pati|pita|papa|mata|maa|patni"
    r"|biwi|beta|bete|beti|bhai|behen|bahen|didi|dada|dadi|nana|nani|bharta|bharya|aayana|ayana|amma|nanna"
    r"|thandri|thalli|kanavar|manaivi|appa|magan|magal|anna|thambi|akka|thangai|ganda|hendathi|hendti|maga"
    r"|magalu|bharthavu|achan|makan|makal|mol|mon)\b"
)
# More people whose age or town is not the speaker's. Kept out of RELATIVE, or "I am pregnant with
# my first baby" would stop being about the speaker.
OTHER_PEOPLE = _words(
    r"\b(?:child(?:ren)?|kids?|parents?|spouse|nephew|niece|cousin)\b|\bnext[- ]door\b"
    r"|పక్కింటి|పక్కింట్లో|பக்கத்து வீட்டு|ಪಕ್ಕದ ಮನೆ|അയൽ|पडोस"
    r"|\b(?:little (?:one|girl|boy)|my (?:girl|boy))\b"
    rf"|{_HI}(?:बच्च|बहू(?![\u0900-\u097f])|दामाद|पोता|पोती|नाती|नातिन|सास(?![\u0900-\u097f])"
    r"|ससुर(?![\u0900-\u097f])|घरवाल|(?:मेरा|मेरी|मेरे) लडक)"
    rf"|{_TE}(?:పాప(?!ం)|బాబు(?:కు|కి)|బిడ్డ|పిల్ల|మనవ(?:డ|రాల)|(?:మా|నా) (?:బాబు|అబ్బాయి|అమ్మాయి|ఆయన|ఆవిడ|వారు|వారికి"
    r"|అత్త|మామ|అన్న|కోడలు|అల్లుడ))"
    rf"|{_KN}(?:ಮಗು|ಮಕ್ಕಳ|ಪಾಪು|ಮೊಮ್ಮ|ಅತ್ತೆ|ಮಾವ(?![\u0cbe-\u0ccd])|ಸೊಸೆ|ಅಳಿಯ|ಯಜಮಾನ)"
    rf"|{_TA}(?:குழந்தை|பிள்ளைக|பாப்பா|பேரன்|பேத்தி|மாமியார்|மாமனார்|மருமக|வீட்டுக்கார|(?:என்|எங்க) (?:பொண்ணு|பையன்|பெண்))"
    rf"|{_ML}(?:കുട്ടി|കുഞ്ഞ|പേരക്കുട്ടി|കൊച്ചുമ|അമ്മായി|മരുമക|എന്റെ (?:മോൻ|മോൾ|മോന|മോള))"
    r"|\b(?:meri|mera|mere) (?:ladka|ladki|ladke|bahu|damad|pota|poti|saas|sasur)\b|\bbachch[aei]n?\b"
    r"|\b(?:en|enga) (?:ponnu|pennu)\b"
)
# What can stand between a person and their job: "my husband is a small farmer", "पिताजी भी खेती".
_BETWEEN = (
    r"(?:(?:is|was|are|were|works?|working|worked|does|do|did|doing|runs?|has|a|an|the|as|also|too|now|still|only"
    r"|small|marginal|poor|tenant|vegetable|fruit|flower|fish|tea|grows?|भी|एक|तो|जी|छोटे|కూడా|ఒక|గారు|చిన్న"
    r"|ಕೂಡ|ಒಬ್ಬ|ಸಣ್ಣ|ஒரு|கூட|சிறு|ഒരു|ചെറുകിട|bhi|ek|ji|kuda|oka|oru) +)*"
)
# A job said of someone else is theirs: "my husband is a farmer, I am a tailor" is a tailor. Not so
# when the speaker is with them or on their land: "I work on my husband's farm", "భర్తతో వ్యవసాయం".
THEIR_JOB = _words(
    rf"(?:{RELATIVE.pattern}|{OTHER_PEOPLE.pattern}|\b(?:sons|daughters|brothers|sisters|uncles|aunts|friends)\b)"
    r"[^\s.,;!?]*"
    r"(?<!తో)(?<!ுடன்)(?<!ோடு)(?<!ின்)(?<!പ്പം)(?<!ന്റെ)(?<!ಡನ)(?<!ಂದಿಗೆ)"  # "with" and "of" endings
    r"(?:(?<!'s) +| +(?=an? )| +(?:job|work|occupation|profession) +)"
    rf"{_BETWEEN}(?:{FARMER.pattern}|{ARTISAN.pattern}|{OTHER_WORK.pattern}|{HOMEMAKER.pattern}|"
    # A relative's selling must not swallow what the speaker says next.
    + VENDOR.pattern.replace(_ROADSIDE, r"sell(?:s|ing)?\b").replace(".{0,40}", "[^.,;!?]{0,40}")
    + ")"
)
# The person is someone else: "my late husband", or one named where a clause starts. The speaker in
# "I'm a single mother doing tailoring" keeps her work.
THEIRS = _words(
    r"(?:(?:^|[.,;!?]|\band\b|\bbut\b| और| लेकिन| మరియు| కానీ| ಮತ್ತು| ಆದರೆ| மற்றும்| ஆனால்| കൂടാതെ| പക്ഷേ)\s*"
    r"|(?<![^\s.,;!?])(?:my|our|mera|mere|meri|hamare|maa|naa|en|enga|ennoda|nanna|ente|मेरे|मेरी|मेरा|हमारे|हमारी"
    r"|మా|నా|ನನ್ನ|ನಮ್ಮ|என்|என்னோட|எங்க|എന്റെ) (?:[^\s.,;!?]+ )?)$"
)
POSSESSED = _words(r"(?:my|mera|mere|meri|maa|naa|en|enga|ennoda|nanna|ente|మా|నా|என்|எங்க) ")
# "Me and my wife farm": a job said of the speaker and another together is the speaker's too.
TOGETHER = _words(
    r"(?:\b(?:me|i|myself) (?:and|&) (?:my (?:[^\s.,;!?]+ )?)?|(?:मैं|हम) (?:और|व) (?:(?:मेरी|मेरे|मेरा) (?:[^\s.,;!?]+ )?)?"
    r"|(?:నేను|నేనూ)(?:,| మరియు)? (?:(?:నా|మా) )?|(?:ನಾನು ಮತ್ತು|ನಾನೂ) (?:ನನ್ನ )?|நானும் (?:(?:என்|என்னோட) )?"
    r"|ഞാനും (?:എന്റെ )?|\b(?:main|mai|hum) (?:aur|or) (?:(?:meri|mera|mere) )?|\bnaanum (?:en )?|\bnjanum (?:ente )?)$"
)
# "I am a farmer's wife" says whose wife the speaker is, not what they do.
OF_A_FARMER = _words(
    r"\bfarmer'?s (?:wife|son|daughter|husband)\b|\b(?:wife|son|daughter) of (?:a )?farmer\b"
    r"|किसान (?:की|का) (?:पत्नी|बीवी|बेटी|बेटा)"
    # Telugu drops the "'s", so only "I am a farmer's wife" (భార్యను), not a farmer who names a wife.
    r"|రైతు (?:భార్య|కూతురు|కుమార్తె|కొడుకు)(?:ను|ని)|రైతు కుమారుడ(?:ను|ిని)|ರೈತನ (?:ಹೆಂಡತಿ|ಪತ್ನಿ|ಮಗ)"
    r"|விவசாயி(?:யின்)? (?:மனைவி|மகள்|மகன்)|കർഷകന്റെ (?:ഭാര്യ|മകൾ|മകൻ)"
    r"|\bkisaa?n (?:ki|ka) (?:patni|biwi|beti|beta)\b"
)
# A baby is never past ten, so a larger number beside one is the mother's or father's own age.
BABY = _words(r"\b(?:baby|babies|newborn|toddler|infant)\b")
# "a widow with a 4 year old daughter": naming a child one has does not make the sentence the child's.
_CHILDREN = (
    r"(?:[\s-]+(?:a|an|one|two|three|four|five|my|our|small|little|young|school[- ]going|\d{1,2}|years?|yrs?|old))*"
    r"[\s-]+(?:sons?|daughters?|child(?:ren)?|kids?|baby|babies)\b(?!\s*,?\s*(?:who|that|which))"
)
_WITH_CHILD = _words(r"\b(?:with|having)" + _CHILDREN)
_HAS_CHILD = _words(r"\b(?:have|has|got|having)" + _CHILDREN)
# What is said straight after "I am" is the speaker's, whoever else the same breath names.
_I_AM = _words(
    r"(?:(?<![a-z])(?:i am|i'm|im)(?: (?:a|an|also|now))?(?: (?:poor|young|old|married))?"
    rf"|{_HI}मैं(?: एक)?|{_TE}నేను(?: ఒక)?|{_KN}ನಾನು(?: ಒಬ್ಬ(?:ಳು)?)?|{_TA}நான்(?: ஒரு)?|{_ML}ഞാൻ(?: ഒരു)?) $"
)
# In these languages the "not" comes after: "विधवा नहीं", "వితంతువును కాదు", "വിധവയല്ല".
_DENIED_NEXT = _words(
    r"[^\s.,;!?]*\s*(?:नहीं|లేదు|కాద|కాను|ಅಲ್ಲ(?![\u0cbf-\u0ccd])|ಇಲ್ಲ(?![\u0cbf-\u0ccd])|அல்ல(?![\u0b80-\u0bff])"
    r"|இல்ல|അല്ല|ഇല്ല(?!ം)|(?:nahi|nahin|nhi|ledu|illa|illai|kaadu|alla)\b)"
    r"|[^\s.,;!?]*?(?:యల్ల|ಯಲ್ಲ|യല്ല)(?![\u0c00-\u0d7f])"
)
# The word after, when it shows the first one described somebody else: "நான் பெண் குழந்தைக்கு தந்தை".
_NEXT_WORD = _words(r"[^\s.,;!?]*\s+([^\s.,;!?]+)")
_OWN_ROLES = ("mother", "father", "mom", "mum", "dad", "wife", "husband")
# The speaker speaking of themself, so that an age in the same breath as a relative is theirs.
_SELF = _words(
    r"\bi(?: am|'m)\b|\bim\b|\bmy age\b|मैं|मेरी (?:उम्र|आयु)|నేను|నా వయ|ನಾನು|ನನ್ನ ವಯ|நான்|என் வய|ഞാൻ|എന്റെ പ്രായ"
    # "main" is an English word too, so it counts only right before a figure.
    r"|\b(?:main|mai) (?=\d\d\b|$)|\bmeri (?:umar|umr|umra)\b|\b(?:nenu|naaku|naan|enakku|nanu|nanage|njan|enikku)\b"
)
# What someone is at a school or college for when they are not the one studying there.
_AN_ERRAND = (r"[^.,;!?]*\b(?:drop\w*|pick\w*|fetch\w*|teach\w*|clean\w*|cook\w*|sell\w*|work\w*|job|canteen"
              r"|son|daughter|child|children|kids?)\b")
STUDENT = _words(
    r"\bstudent\b|\bi(?: am|'m) (?:now )?studying\b|\bi study\b|\b(?:college|school) (?:girl|boy)\b"
    r"|\b(?:doing|pursuing|studying) (?:my )?(?:b\.?tech|m\.?tech|b\.?sc|b\.?com|b\.?a|degree|intermediate|inter|diploma|iti"
    r"|engineering|mbbs|polytechnic|graduation|(?:first|second|third|final|1st|2nd|3rd) year)\b"
    rf"|{_HI}(?:विद्यार्थी|छात्र|पढता हूं|पढती हूं|पढ रहा हूं|पढ रही हूं|पढाई कर)"
    # Telugu: "I am studying", not "he is studying" (చదువుతున్నాడు).
    rf"|{_TE}(?:విద్యార్థి|స్టూడెంట్|చదువు(?:తున్న|కుంటున్న)(?:ాను|ాం|ాము|ా(?![\u0c00-\u0c7f])| (?:అమ్మాయిని|అబ్బాయిని|వాడిని|దాన్ని)))"
    rf"|{_KN}(?:ವಿದ್ಯಾರ್ಥಿ|ಸ್ಟೂಡೆಂಟ್|ಓದುತ್ತಿದ್ದೇನೆ|ಓದುತ್ತಿದ್ದೀನಿ|ಓದ್ತಿದ್ದೀನಿ|ಓದ್ತಾ ಇದ್ದೀನಿ)"
    rf"|{_TA}(?:மாணவ|ஸ்டூடண்ட|ஸ்டூடெண்ட|படிக்கிறேன்|படிச்சிட்டு)"
    rf"|{_ML}(?:വിദ്യാർത്ഥി|വിദ്യാർഥി|സ്റ്റുഡന്റ|പഠിക്കുകയാണ്|പഠിക്കുന്നു)"
    r"|\bvidh?yaa?rth(?:i|ini)\b|\bpadh (?:raha|rahi|rahe)\b|\bpadhai kar|\bpadh(?:ta|ti) (?:hoon|hu|hun)\b"
    r"|\bchadh?uv(?:u(?:t|th)unn|ukunt)|\bpadikk?[iu]ren\b|\bpadikkunnu\b|\bodutt(?:a )?idd|\bodta idd"
    # "I'm a 19 year old girl studying in college". The words in between must not bring in someone
    # else ("I am a widow with a daughter studying ...") or say it is over.
    r"|\b(?:i am|i'm|im)\b(?:(?!\b(?:not|no|never|my|our|his|her|their|with|for|about|who|whose|has|have"
    r"|he|she|they|is|are|was|were|son|daughter|child|children|kids?|brother|sister|wife|husband|mother"
    r"|father|parents?|guardian|grandson|granddaughter|niece|nephew|teach\w*|done|finished|stopped|left"
    r"|quit|dropped|passed|completed|after|before|if|until)\b)[^.,;!?]){0,40}?"
    r"\b(?:studying (?:in|at) (?:a |an |the )?(?:(?:\d{1,2} ?(?:st|nd|rd|th)|tenth|eleventh|twelfth) )?"
    r"(?:college|school|university|class|standard|std|grade)\b"
    r"|(?:college|school) student\b)"
    # "I got a BSc Nursing seat"
    r"|\bgot (?:a |an |my )?(?:[\w.]+ ){0,2}?(?:b\.?sc|b\.?tech|b\.?com|nursing|engineering|medical|mbbs|degree|college"
    r"|diploma|iti|polytechnic) (?:[\w.]+ )?(?:seat|admission)\b"
    # Going or being there is not studying there when it is for an errand, a child or a job.
    r"|\bi(?: also| now| still)? (?:go|am going) to (?:a |the )?(?:college|school|university)\b"
    r"(?! (?:to|as|road|street)\b)(?!" + _AN_ERRAND + ")"
    # "I am in 12th class", "I'm in class 10", "I am in college"
    r"|\b(?:i am|i'm|im)(?: now| currently| still)? (?:in|doing) (?:my )?"
    # not "class 4 government job" or "grade 2 pay scale"
    r"(?:(?:class|grade|standard|std)\.? ?(?:[1-9]|1[0-2])(?![\d/])"
    r"(?! (?:government|govt|job|employee|post|cadre|service|officer|staff|pay|scale)\b)"
    r"|(?:[1-9]|1[0-2]) ?(?:st|nd|rd|th)(?= *(?:$|[.,;!?]|(?:class|standard|std|grade|now)\b))"
    r"|(?:tenth|eleventh|twelfth)(?= *(?:$|[.,;!?]|(?:class|standard|std|grade|now)\b))"
    r"|(?:college|school)\b(?! (?:to|as|for|road|street|nagar|colony|gate)\b)(?!" + _AN_ERRAND + "))"
)
# "I am 17 and studying in school": "and" starts a new statement, so this is looked for whole.
AGE_AND_STUDYING = _words(
    r"\b(?:i am|i'm|im) \d{1,2}(?: years?(?: old)?)? and (?:now |currently |also )?studying (?:in|at) "
    r"(?:a |an |the )?(?:college|school|university|class|standard|std|grade)\b"
)
TRANSGENDER = _words(
    r"trans[- ]?gender|ट्रांसजेंडर|किन्नर|ట్రాన్స్జెండర్|హిజ్రా|ಟ್ರಾನ್ಸ್ ?ಜೆಂಡರ್|ತೃತೀಯ ?ಲಿಂಗ"
    r"|திருநங்கை|திருநம்பி|ട്രാൻസ് ?ജെൻഡർ"
)
WOMAN = _words(
    r"\b(?:woman|female|housewife|home ?maker|lady|girl)\b|\bladies\b(?=\s*(?:[.,!?]|$))"
    rf"|{_HI}(?:महिला|औरत|स्त्री|गृहिणी|लडकी|छात्रा)"
    # "నేను విద్యార్థిని" can be a man saying he is a student, so only the longer forms count.
    rf"|{_TE}(?:మహిళ|స్త్రీ|ఆడవా|ఆడ మనిషి|ఆడపిల్ల|గృహిణి|విద్యార్థినిని|విద్యార్థినిగా)"
    rf"|{_KN}(?:ಮಹಿಳೆ|ಮಹಿಳಾ|ಹೆಂಗಸ|ಗೃಹಿಣಿ|ಹುಡುಗಿ|ವಿದ್ಯಾರ್ಥಿನಿ)"
    rf"|{_TA}(?:பெண்(?!ஷ)|பொண்ணு|மகளிர்|இல்லத்தரசி|மாணவி)"
    rf"|{_ML}(?:സ്ത്രീ|വനിത|വീട്ടമ്മ|പെൺ|വിദ്യാർത്ഥിനി|വിദ്യാർഥിനി)"
    r"|\b(?:mahila|aurat|aurath|hengasu|pennu?)\b|\bvidh?yaa?rthini ?ni\b"
)
MAN = _words(
    r"\bi(?: am|'m) (?:a )?(?:man|boy|gentleman)\b|\bmale\b|\bgents\b(?=\s*(?:[.,!?]|$))"
    r"|\b(?:main|mai) (?:ek )?(?:aadmi|admi|mard|ladka) (?:hoon|hu|hun)\b"
    rf"|{_HI}(?:पुरुष|मैं (?:एक )?आदमी)"
    rf"|{_TE}(?:పురుషు|మగవా|మగ మనిషి|మగాడి)"
    rf"|{_KN}(?:ಪುರುಷ|ಗಂಡಸ)"
    rf"|{_TA}(?:ஆண்(?![\u0b80-\u0bff])|ஆம்பள)"
    rf"|{_ML}പുരുഷ"
)
# Said of oneself, whoever else the clause names: "I'm her dad", Hindi's verbs (करती हूं is a
# woman speaking, करता हूं a man) and Telugu's "చదువుతున్న అమ్మాయిని".
IS_WOMAN = _words(
    r"\bi(?: am|'m) (?:her|his|their|the|a) (?:single )?(?:mom|mum|mother|wife)\b"
    r"|(?:^|[.!?]\s*)(?:woman|female),\s*\d\d\b"
    rf"|{_HI}(?!(?:नाती|भर्ती|गुजराती|देहाती) )\S*(?:ती|रही|गई|गयी|चुकी|आई|हुई|वाली|की|बेटी|बहू|पत्नी|विधवा|बेवा|मां|दादी|नानी) हूं(?![\u0900-\u097f])"
    rf"|{_TE}(?:నేనైతే|నేను|చదువుతున్న|చదువుకుంటున్న) (?:ఒక )?(?:అమ్మాయిని|ఆడపిల్లని|ఆడపిల్లను|ఆడదాన్ని)"
    rf"|{_TE}నేను (?!మా |నా )(?:\S+ ){{0,4}}?తల్లిని"
    rf"|{_TE}నేను (?!మా |నా )(?:ఒక )?(?:వికలాంగురాలిని|దివ్యాంగురాలిని|వృద్ధురాలిని)"
    rf"|{_ML}ഞാൻ (?:ഒരു )?(?:ഭിന്നശേഷിക്കാരിയാണ്|വികലാംഗയാണ്)"
)
IS_MAN = _words(
    r"\bi(?: am|'m) (?:her|his|their|the|a) (?:single )?(?:dad|daddy|father|husband)\b"
    r"|(?:^|[.!?]\s*)man,\s*\d\d\b"
    # माता (mother), नेता (leader), मतदाता (voter) and the like end like a man's verb and are not one.
    rf"|{_HI}(?!(?:माता|दाता|अन्नदाता|मतदाता|नेता|विजेता|श्रोता|उपभोक्ता|वक्ता) )\S*(?:ता|रहा|गया|चुका|आया|हुआ|वाला|का|बेटा|पति|विधुर|बाप|दादा|नाना) हूं(?![\u0900-\u097f])"
    rf"|{_TE}(?:నేనైతే|నేను|చదువుతున్న|చదువుకుంటున్న) (?:ఒక )?(?:అబ్బాయిని|మగపిల్లాడిని|మగాడిని|వాడిని)"
    rf"|{_TE}నేను (?!మా |నా )(?:\S+ ){{0,4}}?తండ్రిని"
    rf"|{_TE}నేను (?!మా |నా )(?:ఒక )?(?:వికలాంగుడిని|దివ్యాంగుడిని|వృద్ధుడిని)"
    rf"|{_ML}ഞാൻ (?:ഒരു )?(?:ഭിന്നശേഷിക്കാരനാണ്|വികലാംഗനാണ്)"
)
# Someone who speaks of their wife or husband is taken to be the other one.
HAS_WIFE = _words(
    r"\bmy wife\b|मेरी (?:पत्नी|बीवी)|(?:మా|నా) (?:ఆవిడ|భార్య)|ನನ್ನ (?:ಹೆಂಡತಿ|ಪತ್ನಿ)"
    r"|(?:என்|என்னோட|எங்க) (?:மனைவி|பொண்டாட்டி)|എന്റെ ഭാര്യ"
    r"|\bmeri (?:patni|biwi)\b|\b(?:maa|naa) bharya\b|\bnanna hendathi\b|\ben manaivi\b|\bente bharya\b"
)
HAS_HUSBAND = _words(
    r"\bmy husband\b|(?:मेरे|मेरा) पति|(?:మా|నా) (?:ఆయన|భర్త)|ನನ್ನ (?:ಗಂಡ(?![\u0cb8])|ಪತಿ)"
    r"|(?:என்|என்னோட|எங்க) (?:கணவ|வீட்டுக்காரர்)|എന്റെ ഭർത്താ"
    r"|\b(?:mere|mera) pati\b|\b(?:maa|naa) (?:aayana|bharta)\b|\bnanna ganda\b|\b(?:en|enga) kanavar\b|\bente bharthavu\b"
)
# A one-word answer to "are you a woman or a man?"
WOMAN_REPLY = _words(
    r"\b(?:woman|female|girl|lady)\b|महिला|औरत|स्त्री|लडकी|ఆడ(?![\u0c00-\u0c7f])|స్త్రీ|మహిళ|ಹೆಣ್ಣು|ಮಹಿಳೆ|பெண்|സ്ത്രീ|പെണ്ണ്"
    r"|\b(?:ladki|aurath?|mahila|ammayi|penn|hengasu|sthree)\b|అమ్మాయి|ಹುಡುಗಿ|பொண்ணு|പെൺകുട്ടി"
)
MAN_REPLY = _words(
    r"\b(?:man|male|boy|gent)\b|पुरुष|आदमी|పురుష|మగ|ಪುರುಷ|ಗಂಡು|ಗಂಡಸ|ஆண்(?![\u0b80-\u0bff])|ஆம்பள|പുരുഷ|ആണാണ്"
    r"|\b(?:aa?dmi|mard|ladka|abbayi|aan|gandasu|purushan)\b|मर्द|लडका|అబ్బాయి|ಹುಡುಗ(?!ಿ)|பையன்|ആൺകുട്ടി"
)
# These say "no" or "not" in themselves, so a death is never read as a negation.
HUSBAND_DIED = _words(
    r"(?:husband|mister) (?:has |had )?(?:died|passed|expired|is no more|is dead|is not alive|not alive)"
    r"|lost my (?:husband|mister)|\bmy late husband\b"
    r"|मेरे आदमी (?:को )?(?:अब )?(?:गुजर(?!ात)|नहीं रहे)|मेरा आदमी (?:गुजर(?!ात)|नहीं रहा)"
    r"|पति (?:का |की )?(?:देहांत|निधन|मौत|मृत्यु)|पति (?:जी )?(?:को )?(?:अब )?(?:इस दुनिया में )?(?:गुजर(?!ात)|नहीं रहे)"  # गुजरात is Gujarat
    r"|భర్త (?:గారు )?(?:ఇప్పుడు )?(?:చనిపోయ|లేరు|లేడు|పోయారు|మరణించ|కాలం చేశ)"
    r"|(?:మా|నా) ఆయన (?:గారు )?(?:చనిపోయ|మరణించ|కాలం చేశ)"
    r"|ಗಂಡ (?:ಈಗ )?(?:ತೀರಿಕೊಂಡ|ತೀರಿ ?ಹೋ|ಸತ್ತ|ಇಲ್ಲ(?![\u0cbf-\u0ccd]))|ಪತಿ (?:ನಿಧನ|ತೀರಿ)"
    r"|(?:கணவர்|கணவன்|வீட்டுக்காரர்) (?:இப்போ |இப்ப )?(?:இறந்த|இறந்துட்ட|தவறிட்ட|காலமா|இல்ல(?![\u0b80-\u0bff]))"
    r"|ഭർത്താവ് (?:ഇപ്പോൾ )?(?:മരിച്ച|മരണപ്പെട്ട|ഇല്ല(?!ം))"
    # In English letters. "Gujar" must be followed by "gaye" (not Gujarat), and "irandh" keeps its h (irandu is two).
    r"|\b(?:pati|pathi)(?: ji)? (?:ab )?(?:ka |ki )?(?:(?:gu[zj]ar|guzr) ?(?:gaye|gaya|gaey|gae|chuk)|(?:nahi|nahin|nhi) rahe\b"
    r"|dehant|nidhan|maut\b|mrityu|death\b|expire|mar gaye|chal base)"
    r"|\b(?:bharta|aayana|ayana)(?: garu)? (?:chanipoy|chanipoi|leru\b)"
    r"|\bkanavar (?:iran(?:[dt]h|[dt]ut+aa?r)|sethu(?:t+aa?r| po[iy])|poyitt)"
    r"|\bganda (?:theeri|teeri|satt)|\bbharthavu marich"
)
WIFE_DIED = _words(r"wife (?:has |had )?(?:died|passed|expired|is no more|is dead)|lost my wife")
# "Her husband passed away", "my sister's husband is no more": somebody else's loss, not the speaker's.
_ANOTHERS = _words(
    r"(?:(?<![a-z])(?:her|his|their|whose)|'s|उनके|उसके|ఆమె|ఆవిడ|அவங்க|ಅವರ|ಆಕೆಯ|അവരുടെ|അവളുടെ) ?$"
    rf"|(?:{RELATIVE.pattern}|{OTHER_PEOPLE.pattern}|आंटी|भाभी|चाची|मौसी|बुआ)[^\s.,;!?]*(?: के| కి| యొక్క)? $"
)
# "How can she apply for widow pension?"
_THEM = _words(r"\b(?:she|her|he|him|his|they|them|their)\b|उनके|उनकी|उनका|उनको|उसके|उसकी|उसका|ఆమె|ఆవిడ|அவங்க|ಅವರ|അവർ")
# It makes the loss the family's earner only together with being widowed.
ONLY_EARNER = _words(
    r"\bonly he (?:was )?(?:earning|used to earn)\b"
    r"|\bhe was (?:the )?(?:only|sole) (?:earner|earning (?:member|person)|bread ?winner)\b"
    r"|कमाने वाले (?:वही|वो|वे)(?: ही)? थे|(?:சம்பாத்தியத்துல|வருமானத்துல)[^.;!?]{0,25}?(?:ஓடிச்சு|ஓடியது|ஓடுச்சு)"
)
WIDOW = _words(
    r"\bwidow(?:ed)?\b|\bvidha?[wv](?:a|e|ai)\b|\bvi[dt]h?anth?uvu\b|विधवा|बेवा(?![\u0900-\u097f])|వితంతు"
    rf"|{_TE}విధవ|ವಿಧವೆ|விதவை|கைம்பெண்|വിധവ"
)
WIDOWER = _words(r"\bwidower\b|\bvidhur\b|विधुर|ವಿಧುರ|വിഭാര്യ|വിധുരൻ")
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
    r"|\bvika?lang|\bdivyaa?ng|\bapahij\b"
    # Said without the word: a limb that does not work, not being able to see, hear or walk at all.
    # The limb and what is wrong with it stand side by side, so a hand pump is not a hand.
    r"|\b(?:legs?|hands?|arms?|eyes?)(?: and (?:legs?|hands?|arms?|eyes?))?(?: (?:also|now|still))?"
    r" (?:(?:do|does) ?(?:n't|not) (?:work|move)"
    r"|(?:is|are|was|were|got|has been|have been) (?:paraly[sz]ed|amputated))\b|\bparaly[sz]ed\b"
    r"|\b(?:cannot|can't|can not) (?:walk(?= *(?:at all\b|any ?more\b|$|[.,;!?]))|(?:see|hear)(?= +at all\b))"
    r"|\b(?:in|use|uses|using) (?:a )?wheel ?chair\b|\bpolio (?:affected|patient)\b"
    r"|\b(?:had|have|has) polio\b(?! (?:drop|vaccin|camp|dose))"
    r"|(?:पैर|टांग(?:ें)?|हाथ|आंख(?:ें)?)(?: भी| अब| ठीक से| बिल्कुल| ही| तो)* काम नहीं कर|लकवा"
    r"|आंख(?:ों)? से (?:दिखाई|दिखता) नहीं"
    r"|(?:కాలు|కాళ్లు|కాళ్ళు|చెయ్యి|చేయి|చేతులు|కళ్లు|కళ్ళు)(?: కూడా| ఇప్పుడు| సరిగా| సరిగ్గా| అసలు)*"
    r" (?:పని ?చేయ(?:దు|వు|డం లేదు)|కనిపించ(?:దు|వు|డం లేదు))|పక్షవాతం"
    r"|(?:ஒரு|என்) (?:கால்|கை|கண்)(?: கூட| இப்போ| சரியா| சரியாக)*"
    r" (?:வேலை செய்(?:யா|யல|யவில்லை)|செயல்பட(?:ாது|ல|வில்லை)|விளங்கல)|பக்கவாதம்"
    r"|(?:ನನ್ನ|ಒಂದು) (?:ಕಾಲು|ಕೈ|ಕಣ್ಣು)(?: ಕೂಡ| ಈಗ| ಸರಿಯಾಗಿ)*"
    r" (?:ಕೆಲಸ ಮಾಡ|ಕಾಣಿಸ)(?:ಲ್ಲ|ುವುದಿಲ್ಲ|ೋದಿಲ್ಲ|ುತ್ತಿಲ್ಲ)|ಪಾರ್ಶ್ವವಾಯು|ಲಕ್ವ"
    r"|(?:എന്റെ|ഒരു)(?: ഒരു)? (?:കാൽ|കൈ|കണ്ണ്)(?: ഇപ്പോൾ| ശരിയായി)*"
    r" (?:പ്രവർത്തിക്കുന്നില്ല|അനങ്ങുന്നില്ല|അനങ്ങില്ല|കാണുന്നില്ല)|പക്ഷാഘാതം|തളർവാത"
    r"|\b(?:left|right) side (?:of (?:my|the) body )?(?:is |has been |got )?(?:not working|paraly[sz]ed)\b"
    r"|ನನ್ನ (?:ಬಲಗೈ|ಎಡಗೈ|ಬಲಗಾಲು|ಎಡಗಾಲು|ಕೈ|ಕಾಲು) (?:ಹೋಯ್ತು|ಹೋಯಿತು|ಹೋಗಿದೆ)"
)
# "I lost my leg": looked for whole, because a new "my" otherwise starts a new statement.
DISABLED_SELF = _words(
    r"\bi(?: have| had)? lost (?:a |my |one (?:of my )?)(?:eye ?sight|legs?|arms?|hands?|eyes?)\b"
    r"(?! ?(?:bag|phone|kerchief|glass(?:es)?|pump|cart))"
)
# Work that is gone, said by the speaker. It counts only when no other work is named.
JOB_GONE = _words(
    r"\bi(?: have| had| just| recently)* lost (?:my |the )?(?:job|work)\b"
    r"|\bi (?:don't|dont|do not) have (?:a |any )?(?:job|work)\b(?! card)"
    r"|\bmy job (?:is|was|has) (?:been )?(?:gone|lost|taken)\b"
    r"|\bi(?: am|'m) (?:out of work|without (?:a )?(?:job|work))\b"
)
GAS = _words(
    r"\b(?:lpg|cooking gas|gas (?:connection|cylinder|stove))\b"
    r"|गैस (?:का )?(?:कनेक्शन|सिलेंडर|चूल्हा)|एलपीजी"
    r"|గ్యాస్ (?:కనెక్షన్|సిలిండర్|బండ|పొయ్యి)|ఎల్పీజీ|ఎల్పిజి"
    r"|ಗ್ಯಾಸ್ (?:ಕನೆಕ್ಷನ್|ಸಿಲಿಂಡರ್|ಒಲೆ)|ಎಲ್ಪಿಜಿ"
    r"|(?:கேஸ்|எரிவாயு) (?:இணைப்பு|கனெக்ஷன்|சிலிண்டர்|அடுப்பு)|எல்பிஜி"
    r"|ഗ്യാസ് (?:കണക്ഷൻ|സിലിണ്ടർ|അടുപ്പ്)|എൽപിജി"
    # "no gas at home"; the "not" is read afterwards, as for a connection. Not gas in the stomach.
    r"|\bno gas\b(?! (?:pain|problem|trouble|agency|station|left|today|in (?:the|my|our) cylinder))"
    r"|\bgas (?:at home|in (?:my|our|the) (?:house|home))\b"
    r"|(?<!पेट में )गैस नहीं(?! बन)|(?<!కడుపులో )గ్యాస్ లేదు|(?:கேஸ்|எரிவாயு) இல்ல|ಗ್ಯಾಸ್ ಇಲ್ಲ|ഗ്യാസ് ഇല്ല"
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
    r"|गर्भवती|गर्भावस्था|गर्भ से|पेट से हूं|बच्चे को जन्म"
    r"|గర్భిణి|గర్భవతి|ప్రసవ|కాన్పు"
    r"|ಗರ್ಭಿಣಿ|ಗರ್ಭವತಿ|ಹೆರಿಗೆ"
    r"|கர்ப்பிணி|கர்ப்பமா|கர்ப்பம்|பிரசவ"
    r"|ഗർഭിണി|ഗർഭവതി|പ്രസവ"
    r"|\bin the family way\b|(?<=मेरा )(?:पा[ंँ]चवा[ंँ]|छठा|सातवा[ंँ]|आठवा[ंँ]|नौवा[ंँ]) महीना (?:चल|लगा)"
    r"|എനിക്ക(?:്|ിപ്പോൾ) (?:ഇപ്പോൾ )?(?:അഞ്ചാം|ആറാം|ഏഴാം|എട്ടാം|ഒമ്പതാം) മാസ"
    r"|\bgarbha?[vw]a?th?i\b|\bgarbh?ini\b|\bkarpp?ini\b|\bpet se (?:hoon|hu|hun)\b"
    # "I am expecting my first baby", and the everyday words for it
    r"|\bexpecting (?:a |my |our |the )?(?:(?:first|second|third|next|new) )?(?:baby|child)\b"
    r"|(?:(?<=i am )|(?<=i'm ))(?:expecting(?= *(?:$|[.,;!?]))|(?:going|about) to (?:have a baby|become a (?:mother|mom|mum))\b)"
    r"|(?:मां|माँ) बनने (?:वाली|जा रही)|मुझे बच्चा होने वाला"
    r"|(?<!ఆకలి )(?<!ఖాళీ )కడుపుతో (?:ఉన్న|వున్న)|నెల తప్పింది"  # not "on a hungry stomach"
    # "I am" expecting, not "I have been here a month"
    r"|(?<!ஒரு )(?<!ரெண்டு )(?<!மூணு )(?<!பல )(?<!\d )மாசமா(?:க)? இருக்(?:கேன்|கிறேன்)"
    r"|ಬಸುರಿ|അമ്മയാകാൻ (?:പോകു|ഒരുങ്ങ)"
)
GIRL_CHILD = _words(
    r"\b(?:daughters?|girl child|baby girl|little girls?)\b|சின்ன (?:பொண்ணு|பெண் பிள்ளை)"
    r"|बेटी|बेटि|बच्ची"
    r"|కూతురు|కూతురి|కూతుళ్లు|కూతుళ్ళు|కుమార్తె|ఆడపిల్ల|ఆడబిడ్డ"
    r"|ಮಗಳು|ಮಗಳಿ|ಹೆಣ್ಣು ಮಗು"
    r"|மகள(?!ிர்)|பெண் குழந்தை"
    r"|മകൾ|മകള|പെൺകുഞ്ഞ്"
    r"|\b(?:beti|bitiya|k(?:oo|u)thuru)\b|\b(?:en|enga|nanna|ente) (?:magal|magalu|makal)\b"
)
# A daughter who is married, or about to be, is no girl under ten.
DAUGHTER_WED = _words(
    r"\bmarried daughters?\b|\b(?:marriage|wedding) of (?:my|our) daughters?\b"
    r"|\bdaughters?(?:'s)?(?: (?:is|are|was|were|has|have|got|gets|getting|already))* (?:married|marriage|wedding)\b"
    r"|(?:बेटी|बेटियों) की (?:शादी|विवाह)|(?:शादीशुदा|विवाहित) बेटी"
    r"|కూతు\S* (?:పెళ్ల|పెళ్ళ|వివాహ)|ಮಗಳ\S* (?:ಮದುವೆ|ವಿವಾಹ)|மகள\S* (?:திருமண|கல்யாண)|(?:മകൾ|മകള)\S* (?:വിവാഹ|കല്യാണ)"
)
# Nor is one who is at college or has a job.
DAUGHTER_GROWN = _words(
    r"\bdaughters?\b[^.,;!?]{0,40}?\b(?:college|university|engineering|degree|polytechnic|mbbs|b\.?(?:sc|tech|com)"
    r"|intermediate|(?:11|12)th|(?:first|second|third|fourth|final) year|job|working|works|pregnan\w*|family way)\b"
    r"|(?:बेटी|కూతురు|மகள்|ಮಗಳು|മകൾ)[^.,;!?]{0,40}?(?:कॉलेज|डिग्री|इंजीनियरिंग|नौकरी|కాలేజ|డిగ్రీ|ఇంజినీరింగ్"
    r"|கல்லூரி|ಕಾಲೇಜ|ಡಿಗ್ರಿ|കോളേജ|ഡിഗ്രി)"
    r"|(?:बेटी|కూతురు|மகள்|ಮಗಳು|മകൾ)[^.,;!?]{0,40}?"
    r"(?:गर्भ|डिलीवरी|प्रसव|గర్భ|ప్రసవ|కాన్పు|கர்ப்ப|பிரசவ|மாசமா|ಗರ್ಭ|ಹೆರಿಗೆ|ഗർഭ|പ്രസവ)"
)
LOST_EARNER = _words(
    r"\b(?:lost (?:my|our) (?:father|breadwinner|earning member)"
    r"|(?:father|breadwinner|earning member|earner) (?:has |had )?(?:died|passed|expired|is no more))\b"
    r"|पिता (?:जी )?(?:अब )?(?:की मृत्यु|गुज़र(?!ात)|का देहांत|नहीं रहे)|कमाने वाले (?:की मृत्यु|गुज़र(?!ात))"
    r"|తండ్రి (?:గారు )?చనిపో|నాన్న (?:గారు )?చనిపో|సంపాదించే (?:వ్యక్తి|మనిషి) చనిపో"
    r"|ತಂದೆ (?:ತೀರಿ|ನಿಧನ)|ಅಪ್ಪ ತೀರಿ"
    r"|(?:அப்பா|தந்தை) (?:இறந்|காலமா)"
    r"|(?:അച്ഛൻ|പിതാവ്) മരി"
    r"|\b(?:pita|papa)(?: ?ji)? (?:ka |ki )?(?:(?:gu[zj]ar|guzr) ?(?:gaye|gaya|chuk)|(?:nahi|nahin|nhi) rahe\b|dehant|nidhan|maut\b)"
    r"|\bnanna(?: garu)? chanipo|\bappa (?:iran[dt]h|theeri)|\bachan marich"
)

# Big towns and districts of the two Telugu states, where state schemes differ. Gaya is also
# the Hindi for "went", so it counts only with words that mark a place.
PLACES = {
    "TS": [
        "hyderabad", "warangal", "karimnagar", "nizamabad", "khammam", "nalgonda", "mahbubnagar",
        "mahabubnagar", "adilabad", "medak", "siddipet", "sangareddy", "suryapet", "sircilla", "सिरसिल्ला", "సిరిసిల్ల",
        "हैदराबाद", "वारंगल", "करीमनगर", "निजामाबाद", "खम्मम", "नलगोंडा", "महबूबनगर", "आदिलाबाद",
        "హైదరాబాద్", "వరంగల్", "కరీంనగర్", "నిజామాబాద్", "ఖమ్మం", "నల్గొండ", "నల్లగొండ",
        "మహబూబ్నగర్", "ఆదిలాబాద్", "మెదక్", "సిద్దిపేట", "సంగారెడ్డి", "సూర్యాపేట",
        "ಹೈದರಾಬಾದ್", "ವಾರಂಗಲ್", "ಕರೀಂನಗರ", "ನಿಜಾಮಾಬಾದ್", "ಖಮ್ಮಂ", "ನಲ್ಗೊಂಡ", "ಮಹಬೂಬ್ನಗರ", "ಆದಿಲಾಬಾದ್",
        "ஹைதராபாத்", "வாரங்கல்", "கரீம்நகர்", "நிஜாமாபாத்", "கம்மம்", "நல்கொண்டா", "மகபூப்நகர்", "ஆதிலாபாத்",
        "ഹൈദരാബാദ്", "വാറങ്കൽ", "കരിംനഗർ", "നിസാമാബാദ്", "ഖമ്മം", "നൽഗൊണ്ട", "മഹബൂബ്നഗർ", "ആദിലാബാദ്",
    ],
    "BR": ["गया जिले के", "गया जिले में", "गया शहर"],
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
# Not Tamil's ி, which stays (திருப்பதியில்): without it Tirupati also matched Tirupathur.
_FINAL_MARK = re.compile("[\u0b82\u0bbe\u0bc0-\u0bcd\u0c82\u0cbe-\u0ccd\u0d02\u0d3e-\u0d4d]$")
# How a name's last letter can look once an ending follows: (only for names longer than this, forms).
_ENDINGS = {
    # த்தி and த்து only: a bare த் would turn "சிக்கித் தவிக்கிறேன்" (I am struggling) into Sikkim.
    "ம்": (5, "(?:ம|த்தி|த்து)"),
    "ം": (4, "(?:ം|മ|ത്തി|ത്ത്)"),
    "ൺ": (3, "[ൺണ]"), "ൻ": (3, "[ൻന]"), "ർ": (3, "[ർരറ]"), "ൽ": (3, "[ൽല]"), "ൾ": (3, "[ൾള]"),
}


@lru_cache(maxsize=None)
def _name_pattern(name, stem=False):
    """Matches a place name. With stem=True the name is already written without its final mark."""
    name = fold(name)
    if ord(name[0]) < 0x0900:
        return re.compile(rf"(?<![a-z]){re.escape(name)}(?![a-z])")
    block = ord(name[0]) & ~0x7F  # each Indian script has its own block of 128 characters
    tail = ""
    for ending, (longer_than, forms) in _ENDINGS.items():
        if len(name) > longer_than and name.endswith(ending):
            name, tail = name[: -len(ending)], forms
            break
    if not stem and not tail and block in (0x0B80, 0x0C80, 0x0D00) and len(name) > 5:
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


# A bank, a road, a sari or a fruit named after a city does not say where someone lives. Only the
# word right after the name counts: a Telugu ending such as లో ("in") means it is the place itself.
_NAMED_AFTER = _words(
    r"[\u0bc1\u0bcd\u0cc1\u0ccd\u0d41\u0d4d]?\s*(?:"
    r"bank|road|highway|express|hotel|bakery|sweets|tiffin|paan?\b|pak\b|mirch|dal\b|rice|apple|orange|onion|grape"
    r"|turmeric|saree|sari\b|silk|suit\b|salwar|painting|art\b|tiles?\b|foot\b"
    r"|बैंक|रोड|हाईवे|होटल|बेकरी|स्वीट|मिर्च|चावल|संतर|प्याज|अंगूर|साडी|सिल्क|सलवार"
    r"|(?:पान|पाक|दाल|सेब|सूट|फुट)(?![\u0900-\u097f])"
    r"|బ్యాంక|బాంక|రోడ|హైవే|హోటల|బేకరీ|స్వీట్|పాన్|పాక్|మిర్చి|పప్పు|బియ్యం|ఆపిల్|యాపిల్|సంత్ర|కమల|ఉల్లి|ద్రాక్ష|పసుపు"
    r"|చీర|సారీ|పెంక|పెయింటింగ్|బొమ్మ|ఫుట్(?![\u0c00-\u0c7f])"
    r"|ಬ್ಯಾಂಕ|ರಸ್ತೆ|ರೋಡ|ಹೋಟೆಲ|ಹೊಟೇಲ|ಪಾಕ|ಸೀರೆ|வங்கி|பேங்க|ரோடு|ஹோட்டல|பாக|பருப்பு|பட்டு|புடவை|ബാങ്ക|റോഡ|ഹോട്ടൽ|സാരി)"
)
_BANK_OF = _words(r"\bbank of $")
# Someone saying where they themselves are, so that a relative in the same clause does not matter.
_SPEAKER = _words(
    r"\b(?:i|im|we)\b"
    rf"|{_HI}(?:मैं|हम(?![\u0900-\u097f])|हूं|हूँ)"
    rf"|{_TE}(?:నేను|మేము|మాది|మా ఊరు|ఉంటా|ఉంటున్నా)"
    rf"|{_KN}(?:ನಾನು|ನಾವು|ನಮ್ಮ ಊರು|ಇದ್ದೇನೆ|ಇದ್ದೀನಿ|ಇದ್ದೇವೆ)"
    rf"|{_TA}(?:நான்|நாங்க|எங்க ஊர|இருக்கேன்|இருக்கிறேன்)"
    rf"|{_ML}(?:ഞാൻ|ഞങ്ങ|എന്റെ നാട)"
)


def _lives_there(text, match, pending):
    """Whether a city named at `match` says where the speaker lives."""
    if _NAMED_AFTER.match(text, match.end()) or _BANK_OF.search(text[:match.start()]):
        return False
    if pending == "state":
        return True
    gaps = list(_CLAUSE.finditer(text))
    start = max((gap.end() for gap in gaps if gap.end() <= match.start()), default=0)
    end = min((gap.start() for gap in gaps if gap.start() >= match.end()), default=len(text))
    clause = text[start:end]
    # "my son works in Pune" is about the son
    return bool(_SPEAKER.search(clause)) or not (RELATIVE.search(clause) or OTHER_PEOPLE.search(clause))


# കൊല്ലം is both Kollam and "year", so in Malayalam only the forms that can only be the city count.
_KOLLAM = _words(r"(?<![\u0d00-\u0d7f])(?:കൊല്ലത്ത(?:്|ു|ാണ്)(?![\u0d00-\u0d7f])|കൊല്ലം ജില്ല)")


def _city_state(text, states, pending):
    """The state of a city named in the sentence; None if the cities are in different states."""
    found = {state["id"] for state in states for name in state.get("cities", ())
             for match in _name_pattern(name, stem=True).finditer(text) if _lives_there(text, match, pending)}
    found |= {"KL" for match in _KOLLAM.finditer(text) if _lives_there(text, match, pending)}
    return found.pop() if len(found) == 1 else None


def find_state(text, states, pending=None):
    text = _THE_BAY.sub(" ", text)
    named = next((code for code, name in _state_names(states) if _name_pattern(name).search(text)), None)
    # Cities come last, so one mentioned in passing never outranks a state or a Telugu-state town.
    return named or _city_state(text, states, pending)


# A state's short name, as people type it: "UP", "TS". In capitals only, since "up" and "ap" are
# ordinary words, or beside an Indian word that makes it plain: "UP mein", "TS lo".
_SHORT_STATE = re.compile(  # "my MP" is the member of parliament
    r"(?<![A-Za-z0-9])(AP|TS|TG|UP|TN|(?<![Mm]y )(?<![Oo]ur )(?<![Tt]he )(?<![Yy]our )(?<![Ll]ocal )MP)(?![A-Za-z0-9])"
)
# "we are in ap" and "from ts": speech typing does not always capitalise them.
_SHORT_SAID = _words(r"(?<![a-z])(?:(up|mp) (?:mein|se)|(ap|ts|tg) lo|(?:in|from) (ap|ts|tg|tn))\b")
_SHORT_IDS = {"ap": "AP", "ts": "TS", "tg": "TS", "up": "UP", "mp": "MP", "tn": "TN"}


def _short_state(sentence, text, pending):
    if pending == "state" and text.strip(" .!?") in _SHORT_IDS:
        return _SHORT_IDS[text.strip(" .!?")]
    words = re.findall(r"[A-Za-z]+", sentence)
    shouted = len(words) > 1 and all(word.isupper() for word in words)  # "SIGN UP" is not a place
    match = None if shouted else _SHORT_STATE.search(sentence)
    if match:
        return _SHORT_IDS[match[1].lower()]
    match = _SHORT_SAID.search(text)
    return _SHORT_IDS[match[1] or match[2] or match[3]] if match else None


def _tidy(number):
    number = round(number, 2)
    return int(number) if number == int(number) else number


# "my kids are 12 and 15": the second age goes with the first, though "and" splits the clause.
_AND_BEFORE = _words(r"\d+(?: ?(?:years?|साल|ఏళ్లు))? ?(?:\band\b|&|और|మరియు|ಮತ್ತು|மற்றும்|കൂടാതെ) ?$")


def _relatives_age(text, at):
    """Whether the age at `at` is a relative's ("a 4 year old daughter"), not the speaker's."""
    figure = re.match(r"\d+", text[at:])[0]
    age, rest = int(figure), text[at + len(figure):]
    mine = bool(_I_AM_AGE.search(text, 0, at) or _MY_AGE.search(text, 0, at))
    if _CHILD_NEXT.match(rest) and (age <= 17 or not mine):
        return True
    if _ADULT_NEXT.match(rest) and not mine:
        return True
    if mine or _TO_ME_AGE.search(text, 0, at):
        return False
    if age <= 12:  # a child's age, unless the speaker says it of themself
        return True
    young = age <= 10

    def someone_else(part):
        return bool(RELATIVE.search(part) or OTHER_PEOPLE.search(part) or (young and BABY.search(part)))

    gaps = list(_CLAUSE.finditer(text))
    listed = _AND_BEFORE.search(text, 0, at)
    if listed and _relatives_age(text, listed.start()):  # "my children, 12 and 15"
        return True
    first = listed.start() if listed else at
    start = max((gap.end() for gap in gaps if gap.end() <= first), default=0)
    end = min((gap.start() for gap in gaps if gap.start() >= at), default=len(text))
    if not someone_else(text[start:end]):
        return False
    said = [match.end() for match in _SELF.finditer(text[start:at])]
    return not said or someone_else(text[start + said[-1]:at])


def _age(text):
    for match in (*_AGE_BEFORE.finditer(text), *_AGE_BEFORE_TYPED.finditer(text)):
        how_long = _DURATION_BEFORE.search(text[:match.start()]) or _DURATION_AFTER.match(text[match.end():])
        if not how_long and not _relatives_age(text, match.start()):
            return int(match[1])
    for match in (*_AGE_AFTER.finditer(text), *_AGE_AFTER_TYPED.finditer(text), *_AGE_I_AM.finditer(text)):
        if not _relatives_age(text, match.start(1)):
            return int(match[1])
    mine = _AGE_HINDI_SELF.search(text)  # हूं says whose age it is, even in "65 का हूं बेटा"
    if mine:
        return int(mine[1])
    for match in _AGE_LISTED.finditer(text):
        before = _SENTENCE.split(text[:match.start()])[-1]
        if not (RELATIVE.search(before) or OTHER_PEOPLE.search(before)):
            return int(match[1] or match[2])
    if not (RELATIVE.search(text) or OTHER_PEOPLE.search(text)):
        for match in _AGE_BARE.finditer(text):
            if int(match[1]) >= 18:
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
        clause = _own_clause(text, OWN, _CLAUSE)  # "my land is not irrigated" is one statement
        if clause and not UNSURE.search(clause):
            # "my land is not irrigated" says nothing either way, so the app asks
            return None if NEGATION.search(OWN.sub(" ", clause)) else True
    return False if TENANT.search(text) else None


# One sentence is cut up many times while it is read, so each cut is made once.
@lru_cache(maxsize=64)
def _split(splitter, text):
    return tuple(splitter.split(text))


def _clause_about(text, pattern, split=_CLAUSE):
    """The part of the sentence that mentions something, so "not" elsewhere is ignored."""
    return next((clause for clause in _split(split, text) if pattern.search(clause)), None)


# A number in a short answer, leaving out one that is plainly about something else.
_AGE_REPLY = _words(rf"\d+(?:\.\d+)?(?!\.?\d| ?(?:{_UNITS}|{_OTHER_AMOUNTS}))")
_LAND_REPLY = _words(rf"\d+(?:\.\d+)?(?!\.?\d| ?(?:{_OTHER_AMOUNTS}))")


def _short_reply(text, pending, found):
    """A bare "yes", "no" or number answering the question on screen."""
    if UNSURE.search(text):
        return
    # An answer can carry other figures: acres are not an age, and an age or a sum is not acres.
    pattern = _AGE_REPLY if pending == "age" else _LAND_REPLY
    numbers = [float(match[0]) for match in pattern.finditer(text)]
    if pending == "land_acres":
        numbers = [number for number in numbers if number != found.get("age")]
    number = numbers[0] if numbers else None
    if pending == "age" and number is not None and 1 <= number <= 120:
        found["age"] = int(number)
    elif pending == "land_owned":
        if TENANT.search(text) or RENTED.search(text) or SAYS_NO.search(text) or NEGATION.search(text):
            found["land_owned"] = False
        elif SAYS_YES.search(text) or OWN.search(text):
            found["land_owned"] = True
    elif pending == "land_acres":
        if number is not None:
            found["land_acres"] = _tidy(number)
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
    elif pending == "occupation" and not found and not need(text):
        found["occupation"] = "other"


def _own_clause(text, pattern, split=_STATEMENT):
    """A part of the sentence that mentions something about the speaker, not about a relative."""
    return next((clause for clause in _split(split, text)
                 if pattern.search(clause) and not RELATIVE.search(_WITH_CHILD.sub(" ", clause))), None)


def _own_statement(text, pattern):
    """Whether this follows "I am" directly: "I am a widow with a daughter"."""
    for match in pattern.finditer(text):
        if not _I_AM.search(text, 0, match.start()) or text.startswith("'s", match.end()):
            continue
        after = _NEXT_WORD.match(text, match.end())
        other = after and after[1] not in _OWN_ROLES and (RELATIVE.match(after[1]) or OTHER_PEOPLE.match(after[1]))
        if not other and not _DENIED_NEXT.match(text, match.end()):
            return True
    return False


def _says(text, pattern):
    """Whether the speaker says this of themself, without denying it or being unsure."""
    if _own_statement(text, pattern):
        return True
    clause = _own_clause(text, pattern)
    if not clause or UNSURE.search(clause):
        return False
    return not NEGATION.search(pattern.sub(" ", clause))


def _someone_else(clause):
    """A clause about another person and not the speaker: "my kid is a student", "మా ఆవిడ గర్భిణి"."""
    return bool(clause and OTHER_PEOPLE.search(_WITH_CHILD.sub(" ", clause)) and not _SELF.search(clause))


def _speaker_says(text, pattern):
    """_says, also leaving out what is said of a child, a spouse known by another word, and so on."""
    if _own_statement(text, pattern):
        return True
    return _says(text, pattern) and not _someone_else(_own_clause(text, pattern))


def _own_loss(text, pattern):
    """A death in the speaker's own marriage, not in somebody else's."""
    return any(not _ANOTHERS.search(text, 0, match.start()) for match in pattern.finditer(text))


def _about_them(text, pattern):
    """Whether it is said of "her" or "them" and not of the speaker."""
    if _own_statement(text, pattern):
        return False
    clause = _own_clause(text, pattern)
    return bool(clause and _THEM.search(clause) and not _SELF.search(clause))


def _listed_after_have(text):
    """Whether a gas connection is one item in a list of things the speaker has."""
    for sentence in _SENTENCE.split(text):
        clauses = _CLAUSE.split(sentence)
        for index in range(1, len(clauses)):
            if LISTED_GAS.search(clauses[index]):
                first = " ".join(clauses[:index])
                others = RELATIVE.search(_HAS_CHILD.sub(" ", first))  # "two sons and a gas connection"
                return bool(HAVE.search(first)) and not (NEGATION.search(first) or others)
    return False


def _personal(text, age):
    """Gender, marital status, disability and a gas connection, where the sentence states them."""
    found = {}
    woman, man = bool(IS_WOMAN.search(text)), bool(IS_MAN.search(text))
    if _says(text, TRANSGENDER):
        found["gender"] = "transgender"
    elif woman != man:  # a verb or a role in the first person outweighs a noun
        found["gender"] = "woman" if woman else "man"
    elif _says(text, WOMAN):
        found["gender"] = "woman"
    elif _says(text, MAN):
        found["gender"] = "man"

    if _own_loss(text, HUSBAND_DIED):
        found.update(gender="woman", marital="widowed")
    elif _own_loss(text, WIFE_DIED):
        found.update(gender="man", marital="widowed")
    elif _says(text, WIDOW) and not _about_them(text, WIDOW):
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
    if _own_statement(text, DISABLED):
        found["disability"] = True
    elif clause and not UNSURE.search(clause) and not _someone_else(clause):  # not "my child is disabled"
        found["disability"] = not NEGATION.search(DISABLED.sub(" ", clause))
    if DISABLED_SELF.search(text):
        found["disability"] = True

    clause = _clause_about(text, GAS, _STATEMENT)
    if clause and not UNSURE.search(clause):
        if NEGATION.search(clause):
            found["lpg"] = False
        elif HAVE.search(clause) or _listed_after_have(text):
            found["lpg"] = True

    if _speaker_says(text, PREGNANT):
        found.update(pregnant=True, gender="woman")
    elif _own_clause(text, PREGNANT) and NEGATION.search(_own_clause(text, PREGNANT)):
        found["pregnant"] = False

    clause = _clause_about(text, GIRL_CHILD)
    if clause and not UNSURE.search(clause):
        ages = [float(number) for number in re.findall(r"\d+(?:\.\d+)?", clause)]
        if age in ages:  # "I am twenty five with a daughter": 25 is not her age
            ages.remove(age)
        if NEGATION.search(clause):
            found["girl_child"] = False
        elif min(ages) < 10 if ages else not (DAUGHTER_WED.search(clause) or DAUGHTER_GROWN.search(clause)):
            found["girl_child"] = True

    clause = _clause_about(text, LOST_EARNER)
    if clause and not UNSURE.search(clause):
        found["lost_earner"] = True
    elif found.get("marital") == "widowed" and ONLY_EARNER.search(text):
        found["lost_earner"] = True

    # Not when pregnancy is mentioned: asking for a wife keeps the maternity schemes open.
    if "gender" not in found and not PREGNANT.search(text):
        if HAS_WIFE.search(text):
            found["gender"] = "man"
        elif HAS_HUSBAND.search(text):
            found["gender"] = "woman"
    return found


# A person may ask for something instead of saying who they are: "I need a loan", "पेंशन चाहिए".
# This only changes which schemes the page shows first. rules.py still decides who qualifies.
_ASKING = _words(
    r"\b(?:needs?|want|looking for|apply|how (?:do|can|to)|get|help me|about|free|new|any|(?<!do )anything|scheme)\b"
    r"|\bcan(?:'t|not| not) (?:pay|afford)\b|\bno(?: ?|-)?(?:one|body) can (?:pay|afford)\b|क्या करें|क्या करूं|मिल सकत|(?:मिलता|मिलती|मिलते) (?:है|हैं) क्या|ಬರುತ್ತಾ(?![\u0c80-\u0cff])|வருமா(?![\u0b80-\u0bff])|पैसे नहीं|డబ్బు(?:లు)? లే|பணம் இல்ல|ಹಣ ಇಲ್ಲ|ದುಡ್ಡು ಇಲ್ಲ|പണമില്ല|പണം ഇല്ല"
    r"|चाहिए|चाहिये|कैसे|मिलेगा|मिलेगी|बनवा|लेना|बारे|आवेदन|मदद|योजना|मुफ्त"
    r"|కావాల|ఎలా|వస్తుందా|కోసం|గురించి|ఇవ్వ|దరఖాస్తు|సహాయం|పథకం|ఉచిత"
    r"|வேண்டும்|வேணும்|எப்படி|பற்றி|கிடைக்க|கிடைக்கு|விண்ணப்ப|உதவி|திட்டம்|இலவச"
    r"|ಬೇಕ|ಹೇಗೆ|ಬಗ್ಗೆ|ಸಿಗ|ಅರ್ಜಿ|ಸಹಾಯ|ಯೋಜನೆ|ಉಚಿತ"
    r"|വേണ|എങ്ങനെ|കുറിച്ച്|കിട്ട|അപേക്ഷ|സഹായം|പദ്ധതി|സൗജന്യ"
    r"|\b(?:chahiye|chaiye|kaise|milega|yojana|kavali|kaavali|venum|vendum|eppadi|beku|hege|venam|engane)\b"
)
_NOT_ASKING = _words(
    r"\b(?:don'?t|do not|not) (?:need|want)\b|नहीं चाहिए|వద్దు|వేండాం|வேண்டாம்|ಬೇಡ(?![\u0cbe-\u0ccd])|വേണ്ട"
    r"|\b(?:nahi|nahin) chahiye\b"
)
# (need, words that ask by themselves, words that count only beside asking words).
# The first that matches wins, so the narrower ones come first.
NEEDS = tuple((name, by_itself and _words(by_itself), when_asked and _words(when_asked))
              for name, by_itself, when_asked in (
    ("farm", r"crop insurance|फसल बीमा|పంట బీమా|பயிர் காப்பீடு|ಬೆಳೆ ವಿಮೆ|വിള ഇൻഷുറൻസ്", None),
    ("maternity", r"pregnan|maternity|गर्भवती|प्रसव|గర్భిణ|ప్రసవ|கர்ப்ப|பிரசவ|ಗರ್ಭಿಣ|ಹೆರಿಗೆ|ഗർഭിണ|പ്രസവ"
                  r"|\bin the family way\b|\bdelivery expenses?\b|डिलीवरी (?:के )?(?:खर्च|पैस)|కాన్పు", None),
    ("pension", r"pension|senior citizen|old[- ]age|पेंशन|पेन्शन|वृद्धावस्था|పెన్షన్|పింఛ|వృద్ధాప్య|பென்ஷன்"
                r"|ஓய்வூதிய|முதியோர்|ಪಿಂಚಣಿ|ಪೆನ್ಷನ್|ವೃದ್ಧಾಪ್ಯ|പെൻഷൻ|വാർദ്ധക്യ|വാർധക്യ", None),
    ("bus", None, r"\bbus pass\b|\bfree bus\b|बस पास|मुफ्त बस|ఉచిత బస్|బస్ పాస్|பஸ் பாஸ்|இலவச பஸ்"
                  r"|ಬಸ್ ಪಾಸ್|ಉಚಿತ ಬಸ್|ബസ് പാസ്|സൗജന്യ ബസ്"),
    ("study", r"scholarship|education loan|स्कॉलरशिप|छात्रवृत्ति|वजीफा|స్కాలర్|ఉపకార వేతన|ஸ்காலர்|கல்வி"
              r"|ಸ್ಕಾಲರ್|ವಿದ್ಯಾರ್ಥಿ ?ವೇತನ|സ്കോളർ"
              # wanting to study is asking, even without asking words
              r"|\b(?:want|wants|like|wish|hope) to study\b(?! (?:about|how|them\b|it\b"
              r"|(?:the|these|this|those|your) (?:scheme|form|detail|rule|list|page)))|\bstud(?:y|ies|ying) further\b"
              r"|\bfurther stud(?:y|ies)\b|\bcontinue (?:my |our )?stud(?:y|ies)\b"
              r"|आगे (?:की पढाई|पढना|पढाई)|पढाई करना चाह|పై చదువు|ఇంకా చదవాల|చదువుకోవాల|చదవాలని ఉంది"
              r"|மேற்படிப்பு|(?:மேல|மேலே|தொடர்ந்து) படிக்க|படிக்கணும்|படிக்க ஆசை|ಮುಂದೆ ಓದ|ಓದಬೇಕು|ಓದುವ ಆಸೆ"
              r"|തുടർന്ന് പഠി|പഠിക്കണം|പഠിക്കാൻ ആഗ്രഹ",
              r"\bfees\b|फीस|ఫీజు|கட்டணம்|ಶುಲ್ಕ|ഫീസ്"),
    # Saying that someone is ill, or names an operation, is asking even without asking words.
    ("health", r"ayushman|आयुष्मान|ఆయుష్మాన్|ஆயுஷ்மான்|ಆಯುಷ್ಮಾನ್|ആയുഷ്മാൻ"
               r"|\b(?:heart|kidney|liver|brain|eye|knee|hip|cancer|bypass) (?:surgery|operation|treatment)\b"
               r"|(?<!పురుగు )(?<!పురుగుల )మందుల(?:కు|కే|కి)? ?(?:డబ్బు|ఖర్చు)|\bdialysis\b|\b(?:is|am|are|i'm|im) (?:very |seriously |so )?(?:sick|ill)\b(?! of\b)"
               r"|बीमार|दिल का (?:ऑपरेशन|इलाज)|అనారోగ్య|ఆరోగ్యం బాగ(?:ా)? ?లే|గుండె (?:ఆపరేషన్|జబ్బు)"
               r"|உடம்பு சரியில்ல|இதய (?:அறுவை|ஆபரேஷன்|நோய்)|ಅನಾರೋಗ್ಯ|ಹುಷಾರಿಲ್ಲ|ಹೃದಯ(?:ದ)? (?:ಶಸ್ತ್ರ|ಆಪರೇಷನ್|ಚಿಕಿತ್ಸೆ)"
               r"|അസുഖ|ഹൃദയ (?:ശസ്ത്രക്രിയ|ഓപ്പറേഷൻ|ചികിത്സ)",
               r"medicines?\b(?! (?:shop|store))|(?<!कीटनाशक )दवा(?!ई? (?:की )?दुकान)"
               r"|(?<!పురుగు )(?<!పురుగుల )మందుల(?! (?:షాప్|షాపు|దుకాణం|కొట్టు))"
               r"|(?<!பூச்சி )மருந்து(?!க்? ?கடை)|ಔಷಧ(?!ಿ? ಅಂಗಡಿ)|മരുന്ന്(?! കട)|hospital|treatment|operation|surgery|medical(?! (?:shop|store))|health|arogya|इलाज|अस्पताल|ऑपरेशन|सर्जरी|వైద్య|ఆపరేషన్"
               r"|చికిత్స|ఆసుపత్రి|ఆస్పత్రి|சிகிச்சை|மருத்துவ|ஆபரேஷன்|ಚಿಕಿತ್ಸೆ|ಆಸ್ಪತ್ರೆ|ಆಪರೇಷನ್"
               r"|ചികിത്സ|ആശുപത്രി|ശസ്ത്രക്രിയ|ഓപ്പറേഷൻ|\b(?:ilaj|ilaaj)\b"),
    # Cooking on wood, or having no gas, asks for the gas scheme.
    ("gas", r"\bcook(?:s|ing)?\b[^.,;!?]{0,20}?\b(?:fire ?wood|wood|chulha|dung)\b|\bno gas (?:at home|connection|cylinder|stove)\b"
            r"|\b(?:don't|dont|do not) have (?:a )?gas\b|(?:लकडी|उपल)[^.,;!?]{0,20}?(?:खाना|रोटी|चूल्ह)|गैस (?:का )?(?:कनेक्शन )?नहीं(?! बन)"
            r"|కట్టెల (?:పొయ్యి|మీద)|గ్యాస్ (?:కనెక్షన్ )?లేదు|விறகு அடுப்பு|கேஸ் (?:இணைப்பு )?இல்ல|ಸೌದೆ ಒಲೆ"
            r"|ಗ್ಯಾಸ್ (?:ಕನೆಕ್ಷನ್ )?ಇಲ್ಲ|വിറക് അടുപ്പ്|ഗ്യാസ് (?:കണക്ഷൻ )?ഇല്ല",
            r"\bgas\b|cylinder|गैस|सिलेंडर|గ్యాస్|సిలిండర్|சிலிண்டர்|எரிவாயு|ಗ್ಯಾಸ್|ಸಿಲಿಂಡರ್|ഗ്യാസ്"),
    ("house", r"आवास|\bawaa?s\b|\bhomeless\b|\bno (?:own )?(?:house|home)\b"  # having none is asking
              r"|\b(?:don'?t|do not) (?:have|own) (?:a |any |my |our )?(?:own )?(?:house|home)\b"
              r"|घर नहीं|मकान नहीं|बेघर|ఇల్లు లేదు|வீடு இல்ல|ಮನೆ ಇಲ್ಲ(?![\u0cbf-\u0ccd])|വീട് ഇല്ല|വീടില്ല"
              # so is a house that has come down; not somebody who fell at home
              # A person or another thing named in between means something else fell.
              r"|\b(?:house|home|hut|roof)\b(?:(?!\b(?:i|he|she|they|we|father|mother|son|daughter|wife|husband"
              r"|brother|sister|child|gas|water|food|phone|and|then)\b)[^.,;!?]){0,25}?"
              r"\b(?:fell(?! (?:ill|sick)\b)|fallen|collapsed|destroyed|damaged|washed away|burnt down|burned down)\b"
              r"|\b(?:house|home|hut) (?:is |got |has )?broken\b|\broof\b[^.,;!?]{0,20}?\bleak"
              r"|\btree fell on (?:my|our|the) (?:house|home|hut)\b|\b(?:house|hut|roof|wall)(?: has| had| also)? came down\b"
              r"|\brepair(?:ing)? (?:the |our |my )?(?:house|roof|home)\b(?! appliance)"
              r"|(?:घर|मकान|झोपडी)(?: भी| पूरा| पूरी तरह| आधा| अब| तो| बारिश में| की दीवार| की छत)* (?:गिर|ढह|टूट)"
              r"|छत(?: भी| पूरी| अब| तो| बारिश में)* (?:गिर|टूट|टपक)|छत से पानी (?:टपक|आ)"
              r"|(?:ఇల్లు|ఇళ్లు|ఇళ్ళు|గుడిసె|పైకప్పు|ఇంటి(?= గోడ| పైకప్పు))(?: కూడా| పూర్తిగా| మొత్తం| వర్షానికి| వర్షంలో| గోడ)*"
              r" (?:కూలిపో|కూలింది|పడిపో|దెబ్బతిన|పాడైపో|కారుతో|కారుతుంది)"
              r"|(?:வீடு|குடிசை|கூரை)(?: கூட| முழுசா| மழையில| மழையால| சுவர்)* (?:இடிஞ்|இடிந்|விழுந்|சேதம|உடைஞ்)"
              r"|(?:ಮನೆ|ಗುಡಿಸಲು|ಸೂರು|ಛಾವಣಿ)(?: ಕೂಡ| ಪೂರ್ತಿ| ಮಳೆಗೆ| ಮಳೆಯಲ್ಲಿ| ಗೋಡೆ)* (?:ಬಿದ್ದ|ಕುಸಿ|ಹಾಳಾ|ಮುರಿ)"
              r"|(?:വീട്|കൂര|കുടിൽ)(?: കൂടി| മുഴുവൻ| മഴയിൽ| ചുമര്)* (?:ഇടിഞ്ഞ|തകർന്ന|വീണു|പൊളിഞ്ഞ)",
              r"\bhouse\b(?! ?wi(?:fe|ves))|\bhome\b(?! ?makers?\b)|\bhousing\b|घर(?!वाल)|मकान|ఇల్లు|ఇళ్ల|ఇంటి|வீடு"
              r"|வீட்டு(?!க்கார)|ಮನೆ(?!ಯವ)|വീട(?!്ടുകാ)"
              r"|\b(?:ghar|makaan|illu|veedu|mane)\b"),
    ("food", r"(?:अनाज|राशन)[^.?!]{0,20}?नहीं मिल|\bstruggl\w* (?:even )?(?:for|to (?:get|buy|afford)) (?:food|rice)\b"
             r"|\bfor (?:food|rice)\b[^.,;!?]{0,20}?\bstruggl|\bno (?:food|rice) (?:at home|to eat)\b", r"\bration\b|राशन|రేషన్|ரேஷன்|ರೇಷನ್|റേഷൻ"),
    ("insurance", r"\binsurance\b|बीमा|బీమా|இன்சூரன்ஸ்|காப்பீடு|ವಿಮೆ|ഇൻഷുറൻസ്|\bbima\b", None),
    ("loan", r"\bloans?\b|लोन|ऋण|कर्ज|रुण|రుణ|లోన్|అప్పు(?!డ)|கடன்|லோன்|ಸಾಲ(?![\u0cbe-\u0ccd])|ಲೋನ್|വായ്പ|ലോൺ|\bkarz",
             r"business|व्यापार|धंधा|వ్యాపారం|வியாபாரம்|ವ್ಯಾಪಾರ|വ്യാപാരം|ബിസിനസ്"
             r"|\b(?:start|open|set ?up|expand|grow)\b[^.,;!?]{0,30}?\b(?:shop|store|unit|stall)\b|दुकान (?:खोल|लगा|शुरू|डाल)"
             r"|(?:షాప్|దుకాణం|కొట్టు) (?:పెట్ట|తెరవ)|கடை (?:வைக்க|திறக்க|போட)|ಅಂಗಡಿ (?:ಹಾಕ|ಶುರು|ತೆರೆ|ಇಡ)|കട (?:തുടങ്ങ|ഇട)"),
    ("farm", None, r"\bfor farmers\b|\bseeds?\b|fertili[sz]er|\bbore ?well\b|बोरवेल|खाद(?![्ीा])|बीज(?!ेप)|విత్తన|ఎరువు"
             r"|போர்வெல்|விதை|உரம்|ಬೋರ್\u200c? ?ವೆಲ್|ಗೊಬ್ಬರ|ಬೀಜ|കുഴൽക്കിണർ|വിത്ത്|വളം"
             r"|\bpesticide|कीटनाशक|పురుగు(?:ల)? ?మందు|பூச்சி(?:க்)? ?(?:கொல்லி|மருந்து)"),
    # money every month is a pension, unless something more particular was asked for
    ("pension", None,
                r"(?<!pay )(?<!paying )(?<!paid )\bmonthly (?:money|help|assistance)\b|\b(?:money|help) (?:every|each) month\b"
                r"|(?:महीने[- ]महीने|हर महीने)[^.?]{0,20}?(?:पैस[ाे]|रुपय[ेा]|मदद)(?! (?:दे|भर|चुका|लग|खर्च))"
                r"|(?:ప్రతి నెల|నెలనెలా)[^.?]{0,20}?(?:డబ్బు|సాయం|సహాయం)"
                r"|(?:மாசா ?மாசம்|மாதா ?மாதம்|ஒவ்வொரு மாதமும்)[^.?]{0,20}?(?:பணம்|உதவி)"
                r"|(?:ತಿಂಗಳಿಗೆ|ಪ್ರತಿ ತಿಂಗಳು)[^.?]{0,20}?(?:ದುಡ್ಡು|ಹಣ|ಸಹಾಯ)"
                r"|(?:മാസം തോറും|എല്ലാ മാസവും|മാസാമാസം)[^.?]{0,20}?(?:പണം|സഹായം)"),
    ("bus", None, r"\bbus\b|बस(?![\u0900-\u097f])|బస్సు|பஸ்|பேருந்து|ಬಸ್|ബസ്"),
))


def need(sentence):
    """What the sentence asks for ("loan", "pension" and so on), or None."""
    text = fold(sentence)
    if _NOT_ASKING.search(text):
        return None
    asking = bool(_ASKING.search(text)) or len(text.split()) <= 2
    said = _own_clause(text, PREGNANT)
    not_pregnant = bool(said and NEGATION.search(said))
    return next((name for name, by_itself, when_asked in NEEDS
                 if not (name == "maternity" and not_pregnant)
                 and ((by_itself and by_itself.search(text)) or (asking and when_asked and when_asked.search(text)))), None)


def unlisted_work(sentence):
    """Whether the sentence names work that none of the options covers."""
    return bool(_speaker_says(fold(sentence), UNLISTED_WORK))


def _without_their_job(match):
    """For THEIR_JOB.sub: blanks a job that is someone else's, and leaves the rest alone."""
    before = match.string[:match.start()]
    theirs = THEIRS.search(before) or POSSESSED.match(match[0])
    return " " if theirs and not TOGETHER.search(before) else match[0]


def understand(sentence, states, pending=None):
    """What the sentence says, as profile fields. `pending` is the question on screen."""
    text = _number_words(fold(sentence), pending in ("age", "land_acres"))
    found = {}

    rest = NOT_FARMER.sub(" ", text)
    not_farmer = rest != text
    # Work on other people's land is not farming: no crop insurance or farm loan comes with it.
    labourer = _speaker_says(rest, FARM_LABOUR)
    rest = FARM_LABOUR.sub(" ", rest)
    rest = THEIR_JOB.sub(_without_their_job, rest)
    rest = OF_A_FARMER.sub(" ", rest)
    # A farmer's child who is studying is asking as a student.
    if _speaker_says(text, STUDENT) or AGE_AND_STUDYING.search(text):
        found["occupation"] = "student"
    elif not not_farmer and FARMER.search(rest):
        found["occupation"] = "farmer"
    elif ARTISAN.search(rest):
        found["occupation"] = "artisan"
    elif VENDOR.search(rest):
        found["occupation"] = "vendor"
    elif (_speaker_says(rest, OTHER_WORK) or _speaker_says(rest, HOMEMAKER)
          or JOB_GONE.search(rest)):
        found["occupation"] = "other"
    elif not_farmer or labourer:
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

    state = find_state(text, states, pending) or _short_state(sentence, text, pending)
    if state:
        found["state"] = state

    for field, pattern in (("pays_tax", TAX), ("bpl", BPL)):
        clause = _clause_about(text, pattern, _STATEMENT)
        if clause and not UNSURE.search(clause):
            found[field] = not NEGATION.search(clause)

    found.update(_personal(text, age))

    if pending and pending not in found:
        _short_reply(text, pending, found)
    # The acres question asks for land in their own name, so a figure answers both.
    if pending == "land_acres" and "land_acres" in found and "land_owned" not in found:
        found["land_owned"] = found["land_acres"] > 0
    return found
