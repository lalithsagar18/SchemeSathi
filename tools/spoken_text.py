"""Turns a line from the screen into words a voice model can say.

The models only know the letters of their own script, so numbers, rupee signs, percentages
and English abbreviations are written out first. Used by record_voice.py.
"""
import re

LANGS = ("hi", "te", "ta", "kn", "ml")

LOW = {
    "hi": ("शून्य एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस बीस "
           "इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस "
           "सैंतीस अड़तीस उनतालीस चालीस इकतालीस बयालीस तैंतालीस चवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास पचास "
           "इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ साठ इकसठ बासठ तिरसठ चौंसठ पैंसठ छियासठ सड़सठ "
           "अड़सठ उनहत्तर सत्तर इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर उनासी अस्सी इक्यासी "
           "बयासी तिरासी चौरासी पचासी छियासी सत्तासी अट्ठासी नवासी नब्बे इक्यानवे बानवे तिरानवे चौरानवे पचानवे "
           "छियानवे सत्तानवे अट्ठानवे निन्यानवे").split(),
    "te": ("సున్నా ఒకటి రెండు మూడు నాలుగు ఐదు ఆరు ఏడు ఎనిమిది తొమ్మిది పది పదకొండు పన్నెండు పదమూడు పద్నాలుగు "
           "పదిహేను పదహారు పదిహేడు పద్దెనిమిది పంతొమ్మిది").split(),
    "ta": ("பூஜ்ஜியம் ஒன்று இரண்டு மூன்று நான்கு ஐந்து ஆறு ஏழு எட்டு ஒன்பது பத்து பதினொன்று பன்னிரண்டு பதிமூன்று "
           "பதினான்கு பதினைந்து பதினாறு பதினேழு பதினெட்டு பத்தொன்பது").split(),
    "kn": ("ಸೊನ್ನೆ ಒಂದು ಎರಡು ಮೂರು ನಾಲ್ಕು ಐದು ಆರು ಏಳು ಎಂಟು ಒಂಬತ್ತು ಹತ್ತು ಹನ್ನೊಂದು ಹನ್ನೆರಡು ಹದಿಮೂರು ಹದಿನಾಲ್ಕು "
           "ಹದಿನೈದು ಹದಿನಾರು ಹದಿನೇಳು ಹದಿನೆಂಟು ಹತ್ತೊಂಬತ್ತು").split(),
    "ml": ("പൂജ്യം ഒന്ന് രണ്ട് മൂന്ന് നാല് അഞ്ച് ആറ് ഏഴ് എട്ട് ഒൻപത് പത്ത് പതിനൊന്ന് പന്ത്രണ്ട് പതിമൂന്ന് പതിനാല് "
           "പതിനഞ്ച് പതിനാറ് പതിനേഴ് പതിനെട്ട് പത്തൊൻപത്").split(),
}
TENS = {
    "te": "ఇరవై ముప్పై నలభై యాభై అరవై డెబ్బై ఎనభై తొంభై".split(),
    "ta": "இருபது முப்பது நாற்பது ஐம்பது அறுபது எழுபது எண்பது தொண்ணூறு".split(),
    "kn": "ಇಪ್ಪತ್ತು ಮೂವತ್ತು ನಲವತ್ತು ಐವತ್ತು ಅರವತ್ತು ಎಪ್ಪತ್ತು ಎಂಬತ್ತು ತೊಂಬತ್ತು".split(),
    "ml": "ഇരുപത് മുപ്പത് നാൽപ്പത് അൻപത് അറുപത് എഴുപത് എൺപത് തൊണ്ണൂറ്".split(),
}
# The joining form of the tens, used before a unit: twenty-one.
JOINED_TENS = {
    "te": TENS["te"],
    "ta": "இருபத்து முப்பத்து நாற்பத்து ஐம்பத்து அறுபத்து எழுபத்து எண்பத்து தொண்ணூற்று".split(),
    "kn": TENS["kn"],
    "ml": "ഇരുപത്തി മുപ്പത്തി നാൽപ്പത്തി അൻപത്തി അറുപത്തി എഴുപത്തി എൺപത്തി തൊണ്ണൂറ്റി".split(),
}
HUNDREDS = {
    "ta": "நூறு இருநூறு முந்நூறு நானூறு ஐநூறு அறுநூறு எழுநூறு எண்ணூறு தொள்ளாயிரம்".split(),
    "kn": "ನೂರು ಇನ್ನೂರು ಮುನ್ನೂರು ನಾನೂರು ಐನೂರು ಆರುನೂರು ಏಳುನೂರು ಎಂಟುನೂರು ಒಂಬೈನೂರು".split(),
    "ml": "നൂറ് ഇരുനൂറ് മുന്നൂറ് നാനൂറ് അഞ്ഞൂറ് അറുനൂറ് എഴുനൂറ് എണ്ണൂറ് തൊള്ളായിരം".split(),
}
JOINED_HUNDREDS = {
    "ta": "நூற்று இருநூற்று முந்நூற்று நானூற்று ஐநூற்று அறுநூற்று எழுநூற்று எண்ணூற்று தொள்ளாயிரத்து".split(),
    "kn": "ನೂರ ಇನ್ನೂರ ಮುನ್ನೂರ ನಾನೂರ ಐನೂರ ಆರುನೂರ ಏಳುನೂರ ಎಂಟುನೂರ ಒಂಬೈನೂರ".split(),
    "ml": "നൂറ്റി ഇരുനൂറ്റി മുന്നൂറ്റി നാനൂറ്റി അഞ്ഞൂറ്റി അറുനൂറ്റി എഴുനൂറ്റി എണ്ണൂറ്റി തൊള്ളായിരത്തി".split(),
}
THOUSANDS = {
    "ta": {1: "ஆயிரம்", 2: "இரண்டாயிரம்", 3: "மூவாயிரம்", 4: "நான்காயிரம்", 5: "ஐந்தாயிரம்", 6: "ஆறாயிரம்",
           7: "ஏழாயிரம்", 8: "எட்டாயிரம்", 9: "ஒன்பதாயிரம்", 10: "பத்தாயிரம்", 12: "பன்னிரண்டாயிரம்",
           15: "பதினைந்தாயிரம்", 20: "இருபதாயிரம்", 25: "இருபத்தைந்தாயிரம்", 50: "ஐம்பதாயிரம்"},
    "ml": {1: "ആയിരം", 2: "രണ്ടായിരം", 3: "മൂവായിരം", 4: "നാലായിരം", 5: "അയ്യായിരം", 6: "ആറായിരം",
           7: "ഏഴായിരം", 8: "എണ്ണായിരം", 9: "ഒൻപതിനായിരം", 10: "പതിനായിരം", 12: "പന്ത്രണ്ടായിരം",
           15: "പതിനയ്യായിരം", 20: "ഇരുപതിനായിരം", 25: "ഇരുപത്തയ്യായിരം", 50: "അൻപതിനായിരം"},
}

RUPEES = {"hi": "रुपये", "te": "రూపాయలు", "ta": "ரூபாய்", "kn": "ರೂಪಾಯಿ", "ml": "രൂപ"}
PERCENT = {"hi": "प्रतिशत", "te": "శాతం", "ta": "சதவீதம்", "kn": "ಶೇಕಡಾ", "ml": "ശതമാനം"}
POINT = {"hi": "दशमलव", "te": "పాయింట్", "ta": "புள்ளி", "kn": "ಪಾಯಿಂಟ್", "ml": "പോയിന്റ്"}
TO = {"hi": "से", "te": "నుంచి", "ta": "முதல்", "kn": "ರಿಂದ", "ml": "മുതൽ"}
OR = {"hi": "या", "te": "లేదా", "ta": "அல்லது", "kn": "ಅಥವಾ", "ml": "അല്ലെങ്കിൽ"}
DOT = {"hi": "डॉट", "te": "డాట్", "ta": "டாட்", "kn": "ಡಾಟ್", "ml": "ഡോട്ട്"}
REST = r"[^\s.,;:()?!।]*"
BIG = rf"(?:लाख|करोड़|లక్ష{REST}|కోట్{REST}|కోటి{REST}|லட்ச{REST}|கோடி{REST}|ಲಕ್ಷ{REST}|ಕೋಟಿ{REST}|ലക്ഷ{REST}|കോടി{REST})"
MONTHS = {
    "hi": "जनवरी फ़रवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्टूबर नवंबर दिसंबर".split(),
    "te": "జనవరి ఫిబ్రవరి మార్చి ఏప్రిల్ మే జూన్ జులై ఆగస్టు సెప్టెంబర్ అక్టోబర్ నవంబర్ డిసెంబర్".split(),
    "ta": "ஜனவரி பிப்ரவரி மார்ச் ஏப்ரல் மே ஜூன் ஜூலை ஆகஸ்ட் செப்டம்பர் அக்டோபர் நவம்பர் டிசம்பர்".split(),
    "kn": "ಜನವರಿ ಫೆಬ್ರವರಿ ಮಾರ್ಚ್ ಏಪ್ರಿಲ್ ಮೇ ಜೂನ್ ಜುಲೈ ಆಗಸ್ಟ್ ಸೆಪ್ಟೆಂಬರ್ ಅಕ್ಟೋಬರ್ ನವೆಂಬರ್ ಡಿಸೆಂಬರ್".split(),
    "ml": "ജനുവരി ഫെബ്രുവരി മാർച്ച് ഏപ്രിൽ മേയ് ജൂൺ ജൂലൈ ഓഗസ്റ്റ് സെപ്റ്റംബർ ഒക്ടോബർ നവംബർ ഡിസംബർ".split(),
}

LETTERS = {
    "hi": "ए बी सी डी ई एफ़ जी एच आई जे के एल एम एन ओ पी क्यू आर एस टी यू वी डब्ल्यू एक्स वाई ज़ेड".split(),
    "te": "ఏ బీ సీ డీ ఈ ఎఫ్ జీ హెచ్ ఐ జే కే ఎల్ ఎం ఎన్ ఓ పీ క్యూ ఆర్ ఎస్ టీ యూ వీ డబ్ల్యూ ఎక్స్ వై జెడ్".split(),
    "ta": "ஏ பி சி டி ஈ எஃப் ஜி ஹெச் ஐ ஜே கே எல் எம் என் ஓ பீ க்யூ ஆர் எஸ் டீ யூ வீ டபிள்யூ எக்ஸ் வை ஜெட்".split(),
    "kn": "ಎ ಬಿ ಸಿ ಡಿ ಇ ಎಫ್ ಜಿ ಎಚ್ ಐ ಜೆ ಕೆ ಎಲ್ ಎಂ ಎನ್ ಒ ಪಿ ಕ್ಯೂ ಆರ್ ಎಸ್ ಟಿ ಯು ವಿ ಡಬ್ಲ್ಯೂ ಎಕ್ಸ್ ವೈ ಝೆಡ್".split(),
    "ml": "എ ബി സി ഡി ഇ എഫ് ജി എച്ച് ഐ ജെ കെ എൽ എം എൻ ഒ പി ക്യു ആർ എസ് ടി യു വി ഡബ്ല്യു എക്സ് വൈ ഇസഡ്".split(),
}
# Names that are said as words, in the order of LANGS. Anything else is spelled letter by letter.
WORDS = {
    "kisan": "किसान కిసాన్ கிசான் ಕಿಸಾನ್ കിസാൻ", "jay": "जय జే ஜெய் ಜೇ ജയ്",
    "sadarem": "सदरम సదరం சதரம் ಸದರಂ സദരം", "umang": "उमंग ఉమంగ్ உமங் ಉಮಂಗ್ ഉമംഗ്",
    "arjun": "अर्जुन అర్జున్ அர்ஜுன் ಅರ್ಜುನ್ അർജുൻ", "alimco": "एलिम्को అలిమ్కో அலிம்கோ ಅಲಿಮ್ಕೊ അലിംകോ",
    "yasasvi": "यशस्वी యశస్వి யசஸ்வி ಯಶಸ್ವಿ യശസ്വി", "svanidhi": "स्वनिधि స్వనిధి ஸ்வநிதி ಸ್ವನಿಧಿ സ്വനിധി",
    "meeseva": "मीसेवा మీసేవ மீசேவா ಮೀಸೇವಾ മീസേവ", "jansamarth": "जन समर्थ జన్ సమర్థ్ ஜன் சமர்த் ಜನ್ ಸಮರ್ಥ್ ജൻ സമർത്ഥ്",
    "bharati": "भारती భారతి பாரதி ಭಾರತಿ ഭാരതി", "bhu": "भू భూ பூ ಭೂ ഭൂ", "epass": "ई पास ఈ పాస్ இ பாஸ் ಇ ಪಾಸ್ ഇ പാസ്",
    "farmer": "फ़ार्मर ఫార్మర్ ஃபார்மர் ಫಾರ್ಮರ್ ഫാർമർ", "registration": "रजिस्ट्रेशन రిజిస్ట్రేషన్ ரிஜிஸ்ட்ரேஷன் ರಿಜಿಸ್ಟ್ರೇಶನ್ രജിസ്ട്രേഷൻ",
    "crop": "क्रॉप క్రాప్ க்ராப் ಕ್ರಾಪ್ ക്രോപ്", "insurance": "इंश्योरेंस ఇన్సూరెన్స్ இன்சூரன்ஸ் ಇನ್ಶೂರೆನ್ಸ್ ഇൻഷുറൻസ്",
    "know": "नो నో நோ ನೋ നോ", "your": "योर యువర్ யுவர் ಯುವರ್ യുവർ", "status": "स्टेटस స్టేటస్ ஸ்டேட்டஸ் ಸ್ಟೇಟಸ್ സ്റ്റാറ്റസ്",
    "new": "न्यू న్యూ நியூ ನ್ಯೂ ന്യൂ", "group": "ग्रुप గ్రూప్ குரூப் ಗ್ರೂಪ್ ഗ്രൂപ്പ്", "mera": "मेरा మేరా மேரா ಮೇರಾ മേരാ",
    "ration": "राशन రేషన్ ரேஷன் ರೇಷನ್ റേഷൻ", "gramin": "ग्रामीण గ్రామీణ్ கிராமின் ಗ್ರಾಮೀಣ ഗ്രാമീൺ",
    "urban": "अर्बन అర్బన్ அர்பன் ಅರ್ಬನ್ അർബൻ", "ujjwala": "उज्ज्वला ఉజ్జ్వల உஜ்வலா ಉಜ್ವಲ ഉജ്ജ്വല",
    "aadhaar": "आधार ఆధార్ ஆதார் ಆಧಾರ್ ആധാർ", "portal": "पोर्टल పోర్టల్ போர்ட்டல் ಪೋರ್ಟಲ್ പോർട്ടൽ",
    "gov": "गव గవ్ கவ் ಗವ್ ഗവ്", "in": "इन ఇన్ இன் ಇನ್ ഇൻ", "nic": "निक నిక్ நிக் ನಿಕ್ നിക്",
    "beneficiary": "बेनिफ़िशियरी బెనిఫిషియరీ பெனிஃபிஷியரி ಬೆನಿಫಿಷಿಯರಿ ബെനിഫിഷ്യറി",
    "scholarships": "स्कॉलरशिप्स స్కాలర్‌షిప్స్ ஸ்காலர்ஷிப்ஸ் ಸ್ಕಾಲರ್‌ಶಿಪ್ಸ್ സ്കോളർഷിപ്സ്",
    "asha": "आशा ఆశా ஆஷா ಆಶಾ ആശ", "anganwadi": "आंगनवाड़ी అంగన్‌వాడీ அங்கன்வாடி ಅಂಗನವಾಡಿ അങ്കണവാടി",
    "digilocker": "डिजिलॉकर డిజిలాకర్ டிஜிலாக்கர் ಡಿಜಿಲಾಕರ್ ഡിജിലോക്കർ",
}
# Words that hold other words inside them.
SPLIT = {"pmkisan": "pm kisan", "pmsvanidhi": "pm svanidhi", "pmuy": "pm uy", "pmay": "pm ay",
         "pmaymis": "pm ay mis"}
# Entries that are two words in some language break the column split, so they are listed whole.
PHRASES = {
    "epass": ("ई पास", "ఈ పాస్", "இ பாஸ்", "ಇ ಪಾಸ್", "ഇ പാസ്"),
    "jansamarth": ("जन समर्थ", "జన్ సమర్థ్", "ஜன் சமர்த்", "ಜನ್ ಸಮರ್ಥ್", "ജൻ സമർത്ഥ്"),
}


def number(n, lang):
    """A whole number below a hundred crore, in words."""
    if n < 0:
        return ""
    if lang == "hi" and n < 100:
        return LOW["hi"][n]
    if n < 20:
        return LOW[lang][n]
    if n < 100:
        tens, unit = divmod(n, 10)
        if not unit:
            return TENS[lang][tens - 2]
        return f"{JOINED_TENS[lang][tens - 2]} {LOW[lang][unit]}"
    for size in (10_000_000, 100_000, 1000, 100):
        if n >= size:
            count, rest = divmod(n, size)
            return _group(count, size, rest, lang)
    return ""


def _group(count, size, rest, lang):
    tail = f" {number(rest, lang)}" if rest else ""
    if lang == "hi":
        unit = {100: "सौ", 1000: "हज़ार", 100_000: "लाख", 10_000_000: "करोड़"}[size]
        return f"{number(count, lang)} {unit}{tail}"
    if lang == "te":
        if size == 100:
            if count == 1:
                return f"నూట{tail}" if rest else "వంద"
            return f"{number(count, lang)} {'వందల' if rest else 'వందలు'}{tail}"
        if size == 1000:
            if count == 1:
                return f"వెయ్యి{tail}"
            return f"{number(count, lang)} {'వేల' if rest else 'వేలు'}{tail}"
        if size == 100_000:
            if count == 1:
                return f"లక్ష{tail}"
            return f"{number(count, lang)} {'లక్షల' if rest else 'లక్షలు'}{tail}"
        return f"కోటి{tail}" if count == 1 else f"{number(count, lang)} {'కోట్ల' if rest else 'కోట్లు'}{tail}"
    if size == 100:
        return (JOINED_HUNDREDS if rest else HUNDREDS)[lang][count - 1] + tail
    if size == 1000:
        if lang == "kn":
            head = "ಸಾವಿರ" if count == 1 else f"{number(count, lang)} ಸಾವಿರ"
            return f"{head}ದ{tail}" if rest else head
        head = THOUSANDS[lang].get(count) or f"{number(count, lang)} {THOUSANDS[lang][1]}"
        if rest:
            head = head[:-2] + "த்து" if lang == "ta" else head[:-1] + "ത്തി"
        return head + tail
    one = {"ta": "ஒரு", "kn": "ಒಂದು", "ml": "ഒരു"}[lang] if count == 1 else number(count, lang)
    if size == 100_000:
        unit = {"ta": "லட்சத்து" if rest else "லட்சம்", "kn": "ಲಕ್ಷ", "ml": "ലക്ഷത്തി" if rest else "ലക്ഷം"}[lang]
    else:
        unit = {"ta": "கோடி", "kn": "ಕೋಟಿ", "ml": "കോടി"}[lang]
    return f"{one} {unit}{tail}"


def _digits(text, lang):
    return " ".join(number(int(c), lang) for c in text if c.isdigit())


def _decimal(text, lang):
    whole, _, part = text.replace(",", "").partition(".")
    words = number(int(whole), lang)
    if part:
        words += f" {POINT[lang]} {_digits(part, lang)}"
    return words


def _rupees(match, lang):
    amount, big, suffix = _decimal(match["amount"], lang), match["big"], match["suffix"] or ""
    if big:
        return f"{amount} {big} {RUPEES[lang]}{suffix}"
    if lang == "te":
        amount = re.sub(r"(వేలు|వందలు|లక్షలు|కోట్లు)$", lambda m: m[1][:-1] if m[1] != "కోట్లు" else "కోట్ల", amount)
        word = "రూపాయల" if suffix else RUPEES[lang]
    else:
        word = RUPEES[lang]
    joint = " " if lang == "hi" and suffix else ""
    return f"{amount} {word}{joint}{suffix}"


def _latin(word, lang):
    column = LANGS.index(lang)
    out = []
    for piece in re.split(r"[-+]", word):
        if not piece:
            continue
        key = piece.lower()
        if key in SPLIT:
            out.append(" ".join(_latin(p, lang) for p in SPLIT[key].split()))
        elif key in PHRASES:
            out.append(PHRASES[key][column])
        elif key in WORDS:
            out.append(WORDS[key].split()[column])
        else:
            out.append(" ".join(LETTERS[lang][ord(c) - ord("a")] for c in key if "a" <= c <= "z"))
    return " ".join(out)


def plain(text, lang):
    """The whole line with everything spelled out, punctuation kept for the pauses."""
    text = re.sub(r"\{\w+\}", "", text)
    text = re.sub(r"\b(\d{1,2})[-/](\d{1,2})[-/](20\d\d)\b",
                  lambda m: f"{int(m[1])} {MONTHS[lang][int(m[2]) - 1]} {m[3]}" if 0 < int(m[2]) < 13 else m[0], text)
    # Web addresses, then helpline numbers, which are read digit by digit.
    text = re.sub(r"\b(?:[a-z0-9-]+\.)+(?:gov\.in|nic\.in|in|org|com)\b",
                  lambda m: f" {DOT[lang]} ".join(_latin(p, lang) for p in m[0].split(".")), text)
    text = re.sub(r"\b1800[- ]\d{2,4}[- ]\d{3,4}\b|\b14\d{3}\b|\b(?:104|1967)(?!\d|,\d)",
                  lambda m: _digits(m[0], lang), text)
    text = re.sub(r"₹\s?(?P<amount>\d[\d,]*(?:\.\d+)?)(?:\s?(?P<big>" + BIG + r"))?"
                  r"(?:-?(?P<suffix>(?!\d)[^\W\d_a-zA-Z][^\s.,;:()?!।]*))?",
                  lambda m: _rupees(m, lang), text)
    text = re.sub(r"(\d+(?:\.\d+)?)\s?%",
                  lambda m: (f"{PERCENT[lang]} {_decimal(m[1], lang)}" if lang == "kn"
                             else f"{_decimal(m[1], lang)} {PERCENT[lang]}"), text)
    text = re.sub(r"(?<=\d)\s?[–—]\s?(?=₹?\d)", f" {TO[lang]} ", text)
    text = re.sub(r"(?<=\d)-(?=\d)", " ", text)
    text = re.sub(r"\d[\d,]*(?:\.\d+)?(?<!,)", lambda m: f" {_decimal(m[0], lang)} ", text)
    text = re.sub(r"[A-Za-z]+(?:[-+][A-Za-z]+)*", lambda m: f" {_latin(m[0], lang)} ", text)
    text = text.replace("/", f" {OR[lang]} ").replace("&", " ")
    return re.sub(r"\s+", " ", text).strip()


def segments(text, lang):
    """(words, seconds of silence after them) for each stretch between punctuation marks."""
    pieces = re.split(r"([.?!।]+|[,;:()–—]+)", plain(text, lang))
    result = []
    for index in range(0, len(pieces), 2):
        words = pieces[index].replace("-", " ").strip(" '\"")
        mark = pieces[index + 1] if index + 1 < len(pieces) else ""
        if words:
            result.append((words, 0.35 if mark[:1] in ".?!।" else 0.18))
    return result or [("", 0.2)]
