"""The words Ishara understands, grouped by meaning.

Each group lists English phrases first, then Hindi and Gujarati ones. A Hindi or
Gujarati word needs writing only once in any script: खोलो, ખોલો and kholo are the
same to the matcher. Words are given in the script of the language they belong
to, so that people who read it can check the list.
"""

from __future__ import annotations

from collections.abc import Iterable

from .patterns import Words
from .text import attach, script_of, to_latin


class Form(str):
    """A phrase put together by rule. It remembers whose language it is, so that
    speech recognition expects Hindi endings in Hindi and Gujarati ones in Gujarati."""

    languages: frozenset[str]

    @classmethod
    def many(cls, languages: str, phrases: Iterable[str]) -> list[str]:
        made = []
        for phrase in phrases:
            form = cls(phrase)
            form.languages = frozenset(languages.split())
            made.append(form)
        return made


# "kholkar" and "ખોલીને" mean "having opened": another instruction follows.
_HI_ENDINGS = ("", "o", "na", "ne", "iye", "ie", "e", "en", "iyega", "iyo", "oge", "enge", "o na", "kar", "akar", "ke", "ake", "karke", "na hai", "ni hai",
               "te jao", "te raho", "ne ki kripa karen", "va do", "va dijiye", "va dena")
_HI_HELPERS = ("do", "de", "dena", "dijiye", "dijie", "den", "do na", "de na", "diyo", "dijo", "dalo", "daliye", "lo", "le", "lena", "lijiye", "liyo", "dijiyega", "doge", "denge",
               "ke", "kar", "karke", "kar do", "ke do", "ke de", "sakte ho", "sakte ho kya", "sakte hain", "sakte hain kya")
_GU_ENDINGS = ("", "o", "je", "jo", "sho", "ne", "o ne", "vu", "vun", "va", "vanu", "vanu che", "ine", "vu che", "vi che", "vo che", "ta raho", "avo", "avi do", "avjo")
_GU_HELPERS = ("do", "de", "dejo", "deje", "desho", "devu", "dyo", "do ne", "de ne", "nakho", "nakh", "nakhjo", "nakhje", "aapo", "apo", "aap", "aapjo", "aapje", "aapsho",
               "lo", "le", "lejo", "leje", "rakho", "rakh", "rakhjo", "rakhje", "muko", "muk", "shaksho", "ne")


def verb(hindi: str = "", gujarati: str = "") -> list[str]:
    """All the ways a verb is said as a request, from its stem.

    "khol" gives kholo, kholna, kholiye, khol do... and kholjo, kholi nakho...
    """
    forms: list[str] = []
    for stem in hindi.split():
        for ending in _HI_ENDINGS:
            forms += Form.many("hi", attach(stem, ending))
        forms += Form.many("hi", (f"{to_latin(stem)} {helper}" for helper in _HI_HELPERS))
    for stem in gujarati.split():
        for ending in _GU_ENDINGS:
            forms += Form.many("gu", attach(stem, ending))
        forms += Form.many("gu", (f"{form} {helper}" for form in attach(stem, "i") for helper in _GU_HELPERS))
    return forms


def every_gender(*stems: str) -> list[str]:
    """Adjectives change with what they describe: chhota, chhoti, chhote, નાનું, નાનો, નાની."""
    return [form for stem in stems for ending in ("a", "i", "e", "u", "un", "o")
            for form in Form.many(script_of(stem), attach(stem, ending))]


DO = [
    *Form.many("hi gu", ["karo", "kar"]),
    *Form.many("hi", ["karna", "karne", "kariye", "karie", "kijiye", "kijie", "karen", "karein", "kardo", "karde", "karoge", "karega", "karke", "karni",
                      "kariyo", "karoge", "karenge", "karo na", "karate", "karva do", "karva dijiye", "karne ki kripa karen", "karte jao", "karte raho",
                      *(f"kar {h}" for h in _HI_HELPERS), "karna hai", "karni hai", "kar ke"]),
    *Form.many("gu", ["karje", "karo ne", "kar ne", "karavo", "karavi do", "karvanu che", "karjo", "karsho", "karvu", "karvi", "karvo", "karvanu", "karine", "karvu che", "karvi che", "karvo che",
                      *(f"kari {h}" for h in _GU_HELPERS)]),
]
HIT = [*Form.many("hi gu", ["maro", "maaro"]), *Form.many("hi", ["mar", "mar do", "mar de", "mar dijiye", "maro na", "marke", "lagao", "laga do"]),
       *Form.many("gu", ["mari do", "maari do", "marine"])]


KEEP = verb("रख", "રાખ")


def with_do(*nouns: str, also: Iterable[str] = (), verbs: Iterable[str] = DO) -> list[str]:
    """Phrases such as "band karo" or "click kar do". A Hindi noun with a Gujarati verb
    is understood too, but belongs to neither language."""
    made: list[str] = []
    for noun in nouns:
        owners = {"hi", "gu"} & (getattr(noun, "languages", None) or {script_of(noun)} - {"en"} or {"hi", "gu"})
        for do in (*verbs, *also):
            made += Form.many(" ".join(owners & getattr(do, "languages", {"hi", "gu"})), [f"{noun} {do}"])
    return made


GROUPS: dict[str, Words] = {
    # Joining words -----------------------------------------------------------
    "and": Words("and, also, &", ["और", "तथा", "एवं", "અને", "તથા", "ને", "ane", "or", "nd", "ne", "साथ में", "और साथ में", "સાથે"]),
    "then": Words(
        "then, and then, after that, and after that, afterwards, and also, once done, when done",
        ["फिर", "और फिर", "उसके बाद", "और उसके बाद", "इसके बाद", "बाद में", "fir", "પછી", "અને પછી", "ત્યાર પછી", "ત્યારબાદ",
         "ત્યાર બાદ", "પછીથી", "એ પછી", "ને પછી", "pachi", "ane pachi", "aur phir", "uske baad"],
    ),
    # Small words around a name -------------------------------------------------
    "ko": Words("", ["को", "ने", "ને", "નું", "નો", "ની"]),
    "ka": Words("", ["का", "की", "के", "નું", "નો", "ની", "ના", "વાળું", "વાળો", "વાળી", "वाला", "वाली", "वाले"]),
    "on": Words("on, at, in, inside, over, using, with",
                ["पर", "पे", "में", "के अंदर", "के ऊपर", "પર", "માં", "ઉપર", "પે", "ની અંદર", "me", "mai", "ma", "maa"]),
    "from": Words("from, off", ["से", "में से", "પરથી", "માંથી", "થી", "me se"]),
    "to": Words("to, into, as", ["में", "को", "पर", "માં", "ને", "પર", "me"]),
    "named": Words(
        "called, named, with the name, by the name of, titled, name, with name",
        ["नामे", "નામે", "નામ થી", "नाम का", "नाम की", "नाम के", "नाम से", "नामक", "નામનું", "નામનો", "નામની", "નામ નું", "નામથી", "નામ થી", "નામે", "nam ka"],
    ),
    "a": Words("a, an, the, my, this, that, new, one, some, any",
               ["एक", "नया", "नई", "नयी", "यह", "ये", "इस", "वो", "कोई", "એક", "નવું", "નવો", "નવી", "આ", "પેલું", "કોઈ", "is"]),
    "new": Words("new, another, one more", [*every_gender("नय", "નવ"), "नई", "एक और", "एक नया", "એક નવું", "એક નવો", "એક નવી", "બીજું"]),
    "percent": Words("percent, %, per cent, percentage", ["प्रतिशत", "फीसदी", "परसेंट", "ટકા", "પરસેન્ટ", "percent"]),
    "do": Words("", DO),
    # Things people do ------------------------------------------------------------
    "open": Words(
        "open, launch, start, run, open up, bring up, start up, fire up",
        verb("खोल खुल", "ખોલ ઉઘાડ") + ["खुलवा दो", "खुलवा दीजिए", "खुलवाओ", "खुलवा देना", "खुलवाइए", "ખોલાવો", "ખોલાવી દો"] + with_do("open", "ओपन", "ઓપન", "start", "स्टार्ट", "સ્ટાર્ટ", "launch", "लॉन्च", "चालू", "ચાલુ", "शुरू", "શરૂ")
        + ["चालू", "शुरू"],
    ),
    "goto": Words("go to, take me to, navigate to, visit, bring me to, go on, let's go to", []),
    "close": Words("close, quit, exit, kill, close down", verb("काट", "") + with_do("बंद", "બંધ", "close", "क्लोज", "ક્લોઝ")),
    "switch": Words(
        "switch to, switch over to, go to, change to, show me, focus, focus on, jump to",
        ["पर जाओ", "पे जाओ", "पर चलो", "पर ले जाओ", "में जाओ", "पर वापस जाओ", "में वापस जाओ", "पर वापस जाइए", "पर ले चलो", "में ले चलो", "में जाना है", "पर जाना है", "માં જવું છે", "પર જવું છે", "માં જઈને", "પર જઈને", "में जाकर", "पर जाकर",
         "માં લઈ જાઓ", "માં લઈ જાવ", "સામે લાવ", "આગળ લાવ", "ઉપર લાવો", "ઉપર લાવ", "सामने ले आओ", "आगे लाओ", "ऊपर लाओ", "सामने लाओ", "सामने लाओ", "दिखाओ", "दिखा दो", "પર જાઓ", "પર જાવ",
         "પર લઈ જાઓ", "માં જાઓ", "માં જાવ", "પર પાછા જાઓ", "માં પાછા જાઓ", "સામે લાવો", "આગળ લાવો", "બતાવો", "બતાવી દો", "par jaana hai", "ma pacha jao",
         "par pacha jao"]),
    "loudly": Words("loudly, out loud, aloud", ["ज़ोर से", "मोटी आवाज़ में", "મોટા અવાજે", "જોરથી", "mota avaje", "zor se", "jor thi"]),
    "comma": Words(),
    "wait": Words("wait", ["रुको", "रुकिए", "रुक जाओ", "रहकर", "रुककर", "प्रतीक्षा करो", "इंतज़ार करो", "રાહ જુઓ", "રહીને", "થોભો", "ruko", "rahine", "ruk ke"]),
    "change": Words("change", verb("बदल", "બદલ") + ["बदलने वाली", "बदलने की", "બદલવાની", "બદલવાનું"]),
    "now": Words("now", ["अभी", "अब", "હવે", "હમણાં", "ab", "have"]),
    "inside": Words("in it, in there, inside it", ["यहाँ पर", "यहां पर", "वहाँ पर", "અહીંયા", "અહીં યા", "ત્યાં", "उसमें", "इसमें", "उस में", "वहां", "यहां", "એમાં", "તેમાં", "આમાં", "ત્યાં", "અહીં", "usme", "isme", "tema", "ema", "ama"]),
    "teachme": Words("teach me, show me, explain", verb("सिखा समझा", "શીખવ શીખવાડ સમજાવ")),
    "front": Words("to the front, to front, in front, forward, up front", ["सामने", "आगे", "ऊपर", "સામે", "આગળ", "ઉપર"]),
    "bring": Words("bring, get", verb("ला", "લાવ") + ["ले आओ", "ले आ", "ले आना", "ले आइए", "લઈ આવો", "લઈ આવ", "લેતા આવો"]),
    "go": Words("go, move", [*verb("जा"), "चलो", "ले जाओ", "ले चलो", "જાઓ", "જાવ", "જા", "જાઓ ને", "ચાલો", "લઈ જાઓ", "લઈ જાવ", "jaao", "jav"]),
    "minimize": Words("minimize, minimise, hide",
                      with_do("minimize", "मिनिमाइज", "મિનિમાઇઝ", "minimise", "hide", *every_gender("छोट", "નાન"))),
    "maximize": Words("maximize, maximise, make big, make full screen, enlarge",
                      with_do("maximize", "मैक्सिमाइज", "મેક્સિમાઇઝ", "maximise", "full size", *every_gender("बड", "મોટ", "पूर"), "फुल", "ફુલ", "full", "पूरी स्क्रीन पर", "પૂરી સ્ક્રીન પર", "આખી સ્ક્રીન પર", "फुल स्क्रीन", "ફુલ સ્ક્રીન") + verb("फैला", "")),
    "restore": Words("restore, unmaximize, make normal, bring back to normal, back to normal size, normal size",
                     with_do("restore", "रिस्टोर", "રિસ્ટોર", "normal", "नॉर्मल", "નોર્મલ")),
    "arrange": Words("put, move, snap, place, dock, send, push, keep, set, arrange",
                     DO + verb("रख लगा भेज डाल चिपका ला", "રાખ ગોઠવ મૂક ખસેડ લાવ ચોંટાડ") + ["ले जाओ", "લઈ જાઓ", *with_do("set", "सेट", "સેટ", "move", "snap")]),
    "click": Words(
        "click, click on, tap, tap on, press, press on, select, choose, hit, push, pick, activate, click the",
        with_do("click", "क्लिक", "ક્લિક", "select", "सिलेक्ट", "સિલેક્ટ", "tap", "टैप", "ટેપ", "पसंद", "પસંદ", "press", "प्रेस", "પ્રેસ",
                "clik", "klick", also=HIT) + verb("दबा चुन", "દબાવ દબ"),
    ),
    "double": Words("double click, double click on, double tap, double-click, double-click on",
                    with_do("double click", "डबल क्लिक", "ડબલ ક્લિક", also=HIT)),
    "rightclick": Words("right click, right click on, right-click, right-click on",
                        with_do("right click", "राइट क्लिक", "રાઇટ ક્લિક", also=HIT)),
    "press": Words("press, hit, push, tap, press the", verb("दबा", "દબાવ દબ") + with_do("press", "प्रेस", "પ્રેસ") + HIT),
    "type": Words(
        "type, write, type in, write down, type out, input, key in, note down",
        verb("लिख", "લખ") + with_do("type", "टाइप", "ટાઇપ", "note", "नोट", "નોટ"),
    ),
    "fill": Words("fill, fill in, enter, put, insert, add",
                  verb("डाल भर", "નાખ ભર") + with_do("enter", "एंटर", "એન્ટર", "fill", "add")),
    "scroll": Words("scroll, page, move, go",
                    [*verb("चल", ""), "ले चलिए", "ले चलो", "चले जाओ", "चले जाइए", "ले आओ", "ले आइए", "जाते रहो", "जाते जाओ", "करते जाओ", "जाने दो", "લઈ જાવ", "લઈ જા", "લઈ જજો", "લઈ જજે", "જતા રહો", "જજો", "જવા દો", "જવા દે", "થવા દો", *with_do("scroll", "स्क्रोल", "स्क्रॉल", "સ્ક્રોલ"), "स्क्रोल", "સ્ક્રોલ", *verb("जा"), "चलो", "ले जाओ", "ले चलो", *DO, "खिसकाओ",
                     "જાઓ", "જાવ", "જા", "લઈ જાઓ", "ખસેડો", "લો", "લઈ લો"]),
    "search": Words(
        "search, search for, look up, look for, google, find, find me, search about, do a search for, find out about",
        verb("ढूंढ ढूँढ खोज", "શોધ ગોત") + with_do("search", "सर्च", "સર્ચ", "find", "खोज", "શોધ", "तलाश", "पता", "google", "गूगल", "ગૂગલ")
        + ["ढूंढकर बताओ", "खोजकर बताओ", "ढूंढ कर दो", "શોધી કાઢો", "શોધીને આપો"],
    ),
    "play": Words(
        "play, play me, put on, play some",
        verb("चला बजा लगा सुना", "વગાડ ચલાવ લગાવ લગાડ સંભળાવ") + with_do("play", "प्ले", "પ્લે", "चालू", "ચાલુ")
        + ["सुनना है", "સાંભળવું છે", "સાંભળવા છે"]),
    "look": Words("show, show me, see, check, watch", verb("देख दिखा दिखला", "બતાવ જો દેખાડ બતાડ") + ["જુઓ", "देखना है", "देखनी है", "देखने हैं", "જોવું છે", "જોવી છે", "જોવો છે", "જોવા છે"]),
    # "calculator nikalo": take something out in order to use it.
    "takeout": Words("take out, pull out, get me", verb("निकाल ला", "કાઢ લાવ")),
    "tell": Words("tell me, tell", verb("बता", "જણાવ બતાવ") + ["કહો", "કહે", "કહેજો", "કહેજે", "કહી દો", "કહી દે", "બોલો", "bolo"]),
    "talk": Words("speak, talk, reply, answer", verb("बोल", "બોલ") + with_do("बात", "વાત") + [f"{answer} {give}" for answer, gives in (("जवाब", ("दो", "दीजिए", "देना", "दे", "दिया करो")), ("જવાબ", ("આપો", "આપ", "આપજો", "આપજે"))) for give in gives]),
    "take": Words("take, capture, grab, get",
                  [*verb("ले खींच खिंच निकाल", "લ પાડ ખેંચ કાઢ"), "ले लो", "लो", "લો", "લઈ લો", "લેજો", *with_do("capture")]),
    "make": Words("create, make, make me, add", verb("बना", "બનાવ") + with_do("create", "क्रिएट", "ક્રિએટ")),
    "delete": Words(
        "delete, remove, erase, trash, get rid of, throw away",
        verb("हटा मिटा", "કાઢ ભૂંસ હટાવ મિટાવ")
        + with_do("delete", "डिलीट", "ડિલીટ", "remove", "रिमूव", "રિમૂવ", "રદ", "દૂર", "दूर", also=HIT) + verb("उड़ा", "ઉડાડ ઉડાવ"),
    ),
    "rename": Words("rename, change the name of", with_do("rename", "रीनेम", "રીનેમ")),
    "move": Words("move, shift, put, transfer, bring",
                  verb("डाल भेज रख", "ખસેડ મૂક નાખ મોકલ") + with_do("move", "मूव", "મૂવ", "shift", "शिफ्ट", "स्थानांतरित", "ટ્રાન્સફર", "transfer") + ["ले जाओ", "લઈ જાઓ"]),
    "clear": Words("clear, empty, erase, wipe", with_do("clear", "क्लियर", "ક્લિયર", "साफ", "સાફ", "खाली", "ખાલી")),
    "save": Words("save, save it, save this, save changes, save the changes",
                  with_do("save", "सेव", "સેવ") + verb("सहेज", "સાચવ") + ["याद कर लो", "याद रख लो", "याद रखना", "યાદ રાખી લો", "યાદ રાખજો"]),
    "copy": Words("copy", with_do("copy", "कॉपी", "કોપી", "नकल") + ["copy", "कॉपी", "કોપી"]),
    "cut": Words("cut", with_do("cut", "कट", "કટ")),
    "paste": Words("paste", with_do("paste", "पेस्ट", "પેસ્ટ") + ["paste", "पेस्ट", "પેસ્ટ"]),
    "send": Words("send, send it, send this", verb("भेज", "મોકલ") + with_do("send", "सेंड", "સેન્ડ")),
    "set": Words("set, make, change, put, turn, keep, set the",
                 with_do("set", "सेट", "સેટ") + DO + verb("रख ला", "રાખ લાવ") + ["ले जाओ", "લઈ જાઓ", "पर रखो", "પર રાખો", "ले आओ", "લઈ આવો", "લઈ આવ", "લઈ જાવ"]),
    "enable": Words("turn on, switch on, enable, activate, start",
                    with_do("start", "स्टार्ट", "સ્ટાર્ટ", "on", "ऑन", "ઓન", "चालू", "ચાલુ", "शुरू", "શરૂ", "enable", "लागू", "connect", "कनेक्ट", "કનેક્ટ")
                    + ["on", "चालू", "ચાલુ", *verb("लगा जोड़", "લગાવ જોડ")]),
    "disable": Words("turn off, switch off, disable, deactivate, stop, get rid of, remove",
                     with_do("off", "ऑफ", "ઓફ", "बंद", "બંધ", "disable", "disconnect") + ["off", *verb("हटा", "હટાવ કાઢ")]),
    "stop": Words("stop, end, finish",
                  with_do("बंद", "બંધ", "stop", "खत्म", "પૂરું", "खतम") + verb("रोक", "રોક અટકાવ થોભાવ")
                  + ["ઊભો રાખો", "ઊભું રાખો", "ઉભો રાખો", "ઉભું રાખો", "ઊભી રાખો"]),
    "use": Words("use, check, see, work on, work in, work with, read, look at",
                 [f"{where} {what}" for where in ("पर", "में", "પર", "માં")
                  for what in ("काम करना है", "लिखना है", "કામ કરવું છે", "લખવું છે", "કામ કરવાનું છે")]
                 + ["देखना है", "देखनी है", "चाहिए", "यूज करना है", "इस्तेमाल करना है", "चेक करना है", "જોવું છે", "જોઈએ છે", "જોઈએ", "વાપરવું છે",
                    "ચેક કરવું છે", "चेक करो", "ચેક કરો"]),
    # Amounts and directions ---------------------------------------------------------
    "more": Words(
        "up, increase, raise, higher, louder, more, turn up, brighter, boost, bump up",
        verb("बढ़ा", "વધાર") + with_do("ज्यादा", "ज़्यादा", "तेज", "વધારે", "વધુ", "up", "अप", "increase", *every_gender("ऊंच", "મોટ", "ઊંચ"))
        + ["ज्यादा", "વધારે", "વધુ", "तेज", "up", "अप", "ઓર"] + with_do("ज्यादा", "तेज", "વધારે", "વધુ", verbs=KEEP),
    ),
    "less": Words(
        "down, decrease, lower, reduce, quieter, less, turn down, dimmer, dim, softer",
        verb("घटा", "ઘટાડ") + with_do("कम", "down", "डाउन", "ડાઉન", "नीचे", "decrease", "धीरे", "reduce", *every_gender("धीम", "ઓછ", "हल्क"))
        + ["कम", "धीरे", "down", "डाउन", *every_gender("ઓછ", "धीम")] + with_do("कम", *every_gender("ઓછ", "धीम"), verbs=KEEP),
    ),
    "little": Words("a little, a bit, slightly, little, a little bit, bit, some, little bit",
                    [*every_gender("थोड़", "થોડ"), "ज़रा सा", "ज़रा सी", "थोड़ी सी", "थोड़े से", "જરાક", "થોડુંક", "थोड़ा सा", "थोड़ी सी", "थोड़ा और", "और थोड़ा", "जरा", "ज़रा सा", "થોડુંક", "થોડોક", "થોડીક", "જરાક", "સહેજ", "જરા"]),
    "dim": Words("dim, darken", with_do(*every_gender("धुंधल", "ઝાંખ", "ડીમ"), "मंद", "डिम", "ડિમ", "dim")),
    "lot": Words("a lot, a lot more, much, way, far, fast, more", ["बहुत", "ज्यादा", "और", "काफी", "ખૂબ", "ઘણું", "વધારે"]),
    "up": Words("up, upward, upwards", ["ऊपर", "ऊपर की तरफ", "ऊपर की ओर", "ઉપર", "ઉપરની તરફ", "ઉપરની બાજુ", "upar", "uper"]),
    "down": Words("down, downward, downwards", ["નીચેની સાઇડ", "નીચે ની બાજુ", "नीचे", "नीचे की तरफ", "नीचे की ओर", "નીચે", "નીચેની તરફ", "નીચેની બાજુ", "niche", "nichhe"]),
    "left": Words("left, left side, left half, to the left, on the left, to the left side, on the left side, left hand side",
                  ["ડાબી સાઇડ", "dabi side", "dabi baju", "ડાબે", "બાજુ ડાબી", "बाईं साइड", "बाएं", "बायें", "बायीं तरफ", "बाईं तरफ", "बाईं ओर", "लेफ्ट", "लेफ्ट साइड", "लेफ्ट में", "ડાબે", "ડાબી બાજુ", "ડાબી તરફ", "ડાબી બાજુએ", "લેફ્ટ", "લેફ્ટ સાઇડ",
                   "left", "left side", "left me", "left side me", "left taraf"]),
    "right": Words("right, right side, right half, to the right, on the right, to the right side, on the right side, right hand side",
                   ["જમણી સાઇડ", "jamni side", "jamni baju", "જમણે", "दाहिनी तरफ", "दाहिने", "दाहिनी ओर", "दाईं साइड", "दाएं", "दायें", "दायीं तरफ", "दाईं तरफ", "दाईं ओर", "राइट", "राइट साइड", "राइट में", "જમણે", "જમણી બાજુ", "જમણી તરફ", "જમણી બાજુએ", "રાઇટ", "રાઇટ સાઇડ",
                    "right", "right side", "right me", "right side me", "right taraf"]),
    "top": Words("top, to the top, to top, the top, the beginning, to the start, all the way up, to the beginning, very top, to the very top",
                 [f"{much} {up}" for much in ("सबसे", "एकदम", "बिल्कुल", "સૌથી", "છેક", "એકદમ", "સાવ") for up in ("ऊपर", "ઉપર")]
                 + ["शुरू में", "शुरुआत में", "आरंभ में", "શરૂઆતમાં", "शुरुआत", "ऊपर तक", "ઉપર સુધી", "ઉપરના છેડે", "top par", "top pe"]),
    "bottom": Words("bottom, to the bottom, to bottom, the bottom, the end, to the end, all the way down, very bottom, to the very bottom, very end",
                    [f"{much} {down}" for much in ("सबसे", "एकदम", "बिल्कुल", "સૌથી", "છેક", "એકદમ", "સાવ") for down in ("नीचे", "નીચે")]
                    + ["आखिर में", "आखिर तक", "आखिर", "નીચે સુધી", "नीचे तक", "છેડે", "છેડા સુધી", "નીચેના છેડે", "अंत में", "एंड में", "અંતમાં", "તળિયે", "છેલ્લે", "last me", "end me"]),
    "full": Words("full, maximum, max, highest, fully, all the way, to the max",
                  [*every_gender("पूर"), "फुल", "मैक्सिमम", "सबसे ज्यादा", "ફુલ", "સૌથી વધારે", "સૌથી વધુ", "full"]),
    "half": Words("half, halfway, to half", [*every_gender("आध", "અડધ"), "हाफ", "હાફ", "half"]),
    "least": Words("minimum, min, lowest, the lowest", ["सबसे कम", "मिनिमम", "સૌથી ઓછું", "સૌથી ઓછો", "સૌથી ઓછી", "મિનિમમ", "minimum"]),
    # Nouns ------------------------------------------------------------------------------
    "volume": Words("volume, sound, the volume, the sound, audio, speaker volume, sound level, volume level, speaker, music volume",
                    ["आवाज़", "वॉल्यूम", "वोल्यूम", "साउंड", "ध्वनि", "स्पीकर", "અવાજ", "વોલ્યુમ", "વૉલ્યુમ", "સાઉન્ડ", "સ્પીકર", "volume", "sound", "speaker"]),
    "brightness": Words("brightness, the brightness, screen brightness, display brightness, the screen brightness, screen light",
                        ["ब्राइटनेस", "रोशनी", "चमक", "स्क्रीन की लाइट", "लाइट", "સ્ક્રીનની લાઇટ", "સ્ક્રીન ની લાઇટ", "લાઇટ", "स्क्रीन की ब्राइटनेस", "स्क्रीन की रोशनी", "स्क्रीन की चमक", "બ્રાઇટનેસ", "બ્રાઈટનેસ", "પ્રકાશ", "ચમક", "સ્ક્રીનની બ્રાઇટનેસ",
                         "સ્ક્રીન ની બ્રાઇટનેસ", "સ્ક્રીન બ્રાઇટનેસ", "સ્ક્રીનનો પ્રકાશ", "brightness", "screen ki light"]),
    "window": Words("window, the window, this window, this, it, current window, the current window, this app, this one",
                    ["खिड़की", "यह खिड़की", "બારી", "उसको", "उसे", "इसको", "એને", "તેને", "ये जो खुला है", "ये जो खुला है इसको", "जो खुला है", "ये वाला जो खुला है ना इसको", "ये वाला", "ये वाली",
                     "આ જે ખુલ્લું છે", "આ જે ખુલ્લું છે એને", "આ જે સામે ખુલ્લું છે એને", "જે ખુલ્લું છે", "विंडो", "विन्डो", "यह विंडो", "ये विंडो", "इस विंडो", "इसे", "यह", "ये", "વિન્ડો", "આ વિન્ડો", "આને", "આ", "isko", "ise", "is", "window"]),
    "everything": Words("everything, all windows, all the windows, all, every window, all apps, all open windows, all of them, all programs",
                        ["ये सब", "यह सब", "सारी खिड़कियाँ", "सारी की सारी खिड़कियाँ", "सारी की सारी", "सब खिड़कियाँ", "બધુંય", "આ બધું", "બધેબધું", "બધી બારીઓ", "ye sab", "सब", "सब कुछ", "सारी विंडो", "सभी विंडो", "सारे", "सारी", "सभी", "सब विंडो", "બધું", "બધું જ", "બધા", "બધી", "બધી વિન્ડો", "સબ", "sab window"]),
    "computer": Words("computer, the computer, my computer, pc, the pc, my pc, laptop, the laptop, my laptop, system, the system, "
                      "windows, this computer, this pc, this laptop",
                      ["मशीन", "મશીન", "कंप्यूटर", "कम्प्यूटर", "पीसी", "लैपटॉप", "सिस्टम", "કમ્પ્યુટર", "કોમ્પ્યુટર", "પીસી", "લેપટોપ", "સિસ્ટમ", "computer", "laptop", "pc"]),
    "screen": Words("screen, the screen, my screen, this screen, display", ["स्क्रीन", "સ્ક્રીન", "screen", "डिस्प्ले", "ડિસ્પ્લે"]),
    "page": Words("page, the page, this page, screen, the screen, document, website, web page, this website",
                  ["पेज", "इस पेज", "पृष्ठ", "इस पृष्ठ", "स्क्रीन", "वेबसाइट", "પેજ", "આ પેજ", "સ્ક્રીન", "વેબસાઇટ", "page"]),
    "button": Words("button, the button, icon, option, key", ["बटन", "आइकन", "ऑप्शन", "विकल्प", "બટન", "આઇકન", "ઓપ્શન", "વિકલ્પ", "button", "icon", "option", "batan"]),
    "box": Words("box, field, bar, area, text box, column, line", ["बॉक्स", "फील्ड", "खाने", "खाना", "कॉलम", "બોક્સ", "ફીલ્ડ", "ખાના", "ખાનું", "ખાને", "કૉલમ", "box", "field", "bar"]),
    "tab": Words("tab, the tab, this tab, browser tab", ["ये वाला टैब", "यह वाला टैब", "ये टैब", "આ વાળી ટેબ", "આ વાળો ટેબ", "टैब", "यह टैब", "इस टैब", "ટેબ", "આ ટેબ", "tab", "ye tab"]),
    "song": Words("song, track, music, video, the song, the music, the video, the track, songs, this song, this video",
                  ["गाना", "गाने", "गीत", "म्यूजिक", "वीडियो", "संगीत", "ગીત", "ગીતો", "ગાયન", "ગાનું", "ગાના", "મ્યુઝિક", "વિડિયો", "વીડિયો", "સંગીત", "song", "gana", "gane", "music", "video"]),
    "next": Words("next, following", ["अगला", "अगली", "अगले", *every_gender("આગલ"), "આગળનું", "આગળનો", "આગળની", "પછીનું", "પછીનો", "પછીની", "next", "नेक्स्ट", "નેક્સ્ટ"]),
    "previous": Words("previous, last, prior, earlier",
                      ["पिछला", "पिछली", "पिछले", "पहले वाला", "पहले वाली", *every_gender("પાછલ"), "પાછળનું", "પાછળનો", "પાછળની", "પાછળના", "પહેલાનું", "પહેલાનો", "પહેલાનું", "પહેલાંવાળી",
                       "પહેલાંવાળું", "પહેલાવાળી", "previous", "pichla"]),
    "back": Words("back, backwards", ["पीछे", "वापस", "बैक", "પાછળ", "પાછા", "પાછું", "બેક", "back", "piche", "vapas"]),
    "forward": Words("forward", ["आगे", "આગળ", "forward"]),
    "folder": Words("folder, the folder, directory", ["फोल्डर", "ફોલ્ડર", "folder"]),
    "file": Words("file, the file, document, the document, a file, work", ["फाइल", "डॉक्यूमेंट", "काम", "ફાઇલ", "ફાઈલ", "ડોક્યુમેન્ટ", "કામ", "file", "document"]),
    "website": Words("website, web site, site, the website, webpage, official website, portal", ["वेबसाइट", "साइट", "વેબસાઇટ", "સાઇટ", "website", "site"]),
    "settings": Words("settings, setting, the settings, options, preferences", ["सेटिंग", "सेटिंग्स", "સેટિંગ", "સેટિંગ્સ", "setting", "settings"]),
    "number": Words("number, item, choice", ["नंबर", "नम्बर", "નંબર", "number", "nambar"]),
    "numbers": Words("numbers, labels, hints, number labels, the numbers, number", ["नंबर", "नम्बर", "નંબર", "number", "numbers"]),
    "routine": Words("routine, a routine, the routine, macro, workflow, my routine", ["रूटीन", "રૂટિન", "રૂટીન", "routine", "routines"]),
    "step": Words("step, steps, action, actions, things, thing, commands", ["कदम", "स्टेप", "स्टेप्स", "काम", "સ્ટેપને", "સ્ટેપ્સ", "પગલાં", "પગલું", "સ્ટેપ", "કામ", "steps", "step"]),
    "recording": Words("recording, recording a routine, recording routine, recording steps",
                       ["रिकॉर्डिंग", "रिकॉर्ड", "રેકોર્ડિંગ", "રેકોર્ડ", "recording", "record"]),
    "slide": Words("slide, the slide, slides", ["स्लाइड", "સ્લાઇડ", "slide"]),
    "slideshow": Words("slideshow, slide show, the slideshow, presentation, the presentation", ["स्लाइडशो", "स्लाइड शो", "प्रेजेंटेशन", "સ્લાઇડશો", "સ્લાઇડ શો", "પ્રેઝન્ટેશન", "slideshow", "presentation"]),
    "select": Words("select, choose, mark", with_do("select", "सिलेक्ट", "सेलेक्ट", "સિલેક્ટ", "સેલેક્ટ", "पसंद", "પસંદ") + verb("चुन", "")),
    "locked": Words("lock", with_do("lock", "लॉक", "લોક", "લૉક", also=HIT) + ["लॉक", "લોક", "lock"]),
    "print": Words("print, print out, printout", ["प्रिंट", "प्रिंट आउट", "प्रिंटआउट", "પ્રિન્ટ", "પ્રિન્ટ આઉટ", "પ્રિન્ટઆઉટ", "print", "printout"]),
    "history": Words("history, activity, activity log", ["हिस्ट्री", "इतिहास", "सूची", "लिस्ट", "હિસ્ટ્રી", "ઇતિહાસ", "યાદી", "લિસ્ટ", "history", "list"]),
    "restart": Words("restart, reboot, start again", with_do("restart", "रीस्टार्ट", "रिस्टार्ट", "રીસ્ટાર્ટ", "reboot", "पुनः आरंभ", "पुनः प्रारंभ", "पुनः चालू", "फिर से चालू", "दोबारा चालू",
                                                                "ફરી ચાલુ", "ફરીથી ચાલુ", also=HIT) + ["रीस्टार्ट", "રીસ્ટાર્ટ", "restart"]),
    "tosleep": Words("sleep", with_do("sleep", "स्लीप", "સ્લીપ") + verb("सुला", "સુવડાવ") + ["सोने दो", "સૂવા દો", "स्लीप मोड में डालो", "sleep me dalo"]),
    "darkmode": Words("dark mode, dark theme, night mode, the dark mode", ["डार्क मोड", "डार्क थीम", "नाइट मोड", "ડાર્ક મોડ", "ડાર્ક થીમ", "dark mode"]),
    "lightmode": Words("light mode, light theme, day mode", ["लाइट मोड", "लाइट थीम", "લાઇટ મોડ", "light mode"]),
    "screenshot": Words("screenshot, a screenshot, screen shot, a screen shot, the screenshot, picture of the screen, a picture of the screen, "
                        "screen capture, screenshot of this, photo of the screen, a photo of the screen",
                        ["स्क्रीनशॉट", "एक स्क्रीनशॉट", "स्क्रीन का फोटो", "स्क्रीन की फोटो", "સ્ક્રીનશોટ", "સ્ક્રીનશૉટ", "એક સ્ક્રીનશોટ", "સ્ક્રીનનો ફોટો", "સ્ક્રીન નો ફોટો",
                         "screenshot", "ss", "screen ka photo", "screen no photo"]),
    "dictation": Words("dictation, dictation mode, typing mode, voice typing",
                       ["डिक्टेशन", "वॉइस टाइपिंग", "ડિક્ટેશન", "વૉઇસ ટાઇપિંગ", "dictation", "voice typing"]),
    "desktop": Words("desktop, the desktop, my desktop", ["डेस्कटॉप", "ડેસ્કટોપ", "desktop"]),
    "battery": Words("battery, my battery, the battery, charge, battery level", ["बैटरी", "चार्जिंग", "चार्ज", "બેટરી", "ચાર્જિંગ", "ચાર્જ", "battery", "charging"]),
    # Asking how ---------------------------------------------------------------------------
    "howto": Words(
        "teach me, teach me how to, teach me to, show me how to, show me how i can, how do i, how do you, how to, how can i, "
        "guide me to, help me learn to, help me learn how to, explain how to, tell me how to, "
        "i want to learn how to, i want to learn to, i want to learn, walk me through, guide me on how to, how should i, "
        "i don't know how to, what is the way to, tell me the steps to",
        ["मुझे सिखाओ कि", "मुझे सिखाओ", "मुझे बताओ कि", "मुझे दिखाओ कि", "મને શીખવાડો કે", "મને શીખવો કે", "મને શીખવાડો", "મને બતાવો કે"],
    ),
    "how": Words("", ["कैसे", "किस तरह", "કેવી રીતે", "કઈ રીતે", "કેમ", "kaise", "kem"]),
    "howafter": Words(
        "how",
        ["कैसे करें", "कैसे करते हैं", "कैसे करूं", "कैसे करना है", "कैसे", "कैसे होता है", "करना सिखाओ", "करना सिखा दो", "सिखाओ", "सिखा दो",
         "का तरीका बताओ", "करने का तरीका बताओ", "का तरीका", "kaise kiya jata hai",
         "કેવી રીતે કરવું", "કેવી રીતે કરાય", "કેવી રીતે કરું", "કેમ કરવું", "કેમ કરાય", "કેવી રીતે", "કેમ કરું", "શીખવાડો", "શીખવો", "શીખવી દો",
         "કરતા શીખવાડો", "કરતાં શીખવાડો", "કરવાની રીત બતાવો", "ની રીત બતાવો", "રીત બતાવો", "kaise kare", "kevi rite"],
    ),
    "me": Words("me, us", ["मुझे", "हमें", "મને", "અમને", "મારે"]),
    # Whole phrases with a fixed meaning -----------------------------------------------------
    "notworking": Words(
        "not working, is not working, isn't working, does not work, doesn't work, not connecting, is not connecting, isn't connecting, "
        "won't connect, not coming, is not coming, has stopped working, has a problem",
        ["नहीं चल रहा", "नहीं चल रही", "कनेक्ट नहीं हो रहा", "नहीं आ रहा", "नहीं आ रही", "नहीं हो रहा", "बंद हो गया", "काम नहीं कर रहा", "काम नहीं कर रही",
         "ચાલતું નથી", "ચાલતો નથી", "ચાલતી નથી", "કનેક્ટ થતું નથી", "આવતું નથી", "આવતો નથી", "આવતી નથી", "કામ કરતું નથી", "બંધ થઈ ગયું", "connect nahi ho raha"]),
    "written": Words("what i wrote, what is written, what i typed, the writing, all the text, the text, text, what i have written",
                     ["जो लिखा है", "जो लिखा है वो", "जो लिखा है वह", "लिखा हुआ", "यह लिखा हुआ", "सारा टेक्स्ट", "टेक्स्ट", "જે લખ્યું છે", "જે લખ્યું છે તે", "લખેલું", "આ લખેલું",
                      "લખાણ", "આ લખાણ", "ટેક્સ્ટ", "text", "jo likha hai wo", "lakhelu"]),
    "asitwas": Words(
        "the way it was, how it was, like it was, as it was, like before, as before, the way it was before, how it was before",
        ["पहले जैसा", "पहले जैसे", "जैसा पहले था वैसा", "जैसा था वैसा", "जैसे पहले था वैसे", "પહેલા જેવું", "પહેલાં જેવું", "હતું એવું", "હતું તેવું", "પાછું હતું એવું",
         "પાછું હતું તેવું", "પહેલા હતું એવું", "જેવું હતું તેવું", "જેમ હતું તેમ", "હતું એમ"]),
    "same": Words("the same thing, the same, that, it, the last thing, the last step, what i said, the last command, the previous command, same thing",
                  ["वही चीज़", "वही चीज", "એ જ વસ્તુ", "એ જ કામ", "वही", "वही काम", "यही", "जो अभी किया", "जो अभी किया वो", "अभी जो किया", "अभी जो किया वो", "હમણાં જે કર્યું", "હમણાં જે કર્યું એ", "હમણાં જે કર્યું તે",
                   "જે કર્યું એ", "એ જ", "તે જ", "છેલ્લું કામ", "હમણાં કર્યું એ"]),
    "again": Words("again, once more, one more time, another time, over again",
                   ["फिर से", "दोबारा", "एक बार और", "एक बार फिर", "एक बार फिर से", "ફરીથી", "ફરી", "ફરી વાર", "ફરી એક વાર", "બીજી વાર", "dobara", "farithi"]),
    # Said before the real request, to explain it.
    "whatsapp": Words("whatsapp, whats app, wp, watsapp, whatsap", ["व्हाट्सएप", "व्हाट्सऐप", "वाट्सएप", "व्हाट्सप्प", "वॉट्सऐप", "વોટ્સએપ", "વ્હોટ્સએપ", "વોટસએપ", "વોટ્સેપ", "whatsapp", "wp", "watsapp", "whatsap"]),
    "message": Words("message, msg, text message, whatsapp message, text", ["मैसेज", "मेसेज", "संदेश", "મેસેજ", "સંદેશો", "સંદેશ", "message", "msg", "masej"]),
    "saying": Words("saying, that, saying that, that says, which says, with the text", ["कि", "કે", "ki", "ke", "लिखकर", "લખીને"]),
    "remind": Words(
        "remind me, remind me to, remind me that, remind me about, give me a reminder, set a reminder, set a reminder to, set a reminder for, add a reminder, add a reminder to, "
        "set me a reminder, set me a reminder to",
        [f"{word} {form}" for word, forms in (("याद", verb("दिला करा करवा")), ("યાદ", verb("", "કરાવ અપાવ દેવડાવ"))) for form in forms]
        + with_do("रिमाइंड", "રિમાઇન્ડ", "remind") + ["रिमाइंडर लगाओ", "रिमाइंडर लगा दो", "रिमाइंडर सेट करो", "रिमाइंडर लगाना", "રિમાઇન્ડર મૂકો", "રિમાઇન્ડર સેટ કરો", "રિમાઇન્ડર મૂકી દો",
                                                      "reminder lagao", "reminder set karo", "reminder muko"]),
    "reminder": Words("reminder, reminders, all reminders, my reminders, the reminder", ["रिमाइंडर", "રિમાઇન્ડર", "રીમાઇન્ડર", "reminder", "reminders"]),
    "timer": Words("timer, a timer, countdown, the timer", ["टाइमर", "ટાઇમર", "ટાઈમર", "timer"]),
    "alarm": Words("alarm, an alarm, the alarm", ["अलार्म", "એલાર્મ", "અલાર્મ", "alarm"]),
    "wake": Words("wake me, wake me up", verb("जगा उठा", "જગાડ ઉઠાડ")),
    "setup": Words("set, set up, start, put, make, create, begin", ["लगाओ", "लगा दो", "लगाना", "लगा देना", "लगाइए", "रखो", "रख दो", "मुको", "મૂકો", "મૂકી દો", "મૂકજો", "લગાવો", "લગાવી દો", "રાખો",
                                                                  "રાખજો", "lagao", "laga do", "muko", "muki do", "rakho", "lagavo"]
                   + with_do("set", "सेट", "સેટ", "start", "स्टार्ट", "સ્ટાર્ટ", "चालू", "ચાલુ", "शुरू", "શરૂ")),
    "after": Words("in, after", ["बाद", "के बाद", "में", "પછી", "માં", "બાદ", "baad", "ke baad", "bad", "pachi", "pachhi", "me", "ma"]),
    "cancel": Words("cancel, stop, delete, remove, clear, turn off", with_do("cancel", "कैंसिल", "કેન્સલ", "रद्द", "રદ", "बंद", "બંધ", "stop") + verb("हटा", "હટાવ કાઢ") + ["કાઢી નાખો", "kadhi nakho"]),
    "install": Words("install, get, download and install", with_do("install", "इंस्टॉल", "ઇન્સ્ટોલ", "ઇન્સ્ટૉલ", "इन्स्टॉल")),
    "download": Words("download", with_do("download", "डाउनलोड", "ડાઉનલોડ")),
    "appword": Words("app, application, software, game, the app, program", ["ऐप", "एप", "एप्लीकेशन", "सॉफ्टवेयर", "गेम", "એપ", "એપ્લિકેશન", "સોફ્ટવેર", "ગેમ", "app", "software", "game"]),
    "bin": Words("recycle bin, the recycle bin, bin, trash, the trash, dustbin", ["रीसायकल बिन", "रिसाइकल बिन", "रिसायकल बिन", "રિસાયકલ બિન", "રીસાયકલ બિન", "कचरा पेटी", "કચરાપેટી", "recycle bin"]),
    "howmuch": Words("how much, how many", [*every_gender("कितन", "કેટલ"), "kitna", "kitne", "kitni", "ketla", "ketlu", "ketli", "क्या", "શું", "kya", "shu"]),
    "makes": Words("is, are, equals, makes, equal to, is equal to", ["होता है", "होते हैं", "होगा", "होंगे", "हुआ", "हुए", "है", "हैं", "बनता है", "થાય", "થાય છે", "થશે", "થયા", "થયું", "છે", "hota hai", "hote hain",
                                                                  "hoga", "hai", "thay", "thay che", "thase", "thaya", "che"]),
    "newest": Words("latest, newest, last, most recent, recent, last downloaded, latest downloaded, recently downloaded, newly downloaded",
                    [*every_gender("सबसे नय", "સૌથી નવ", "છેલ્લ"), "सबसे नई", "लेटेस्ट", "आखिरी", "लास्ट", "अभी वाली", "अभी डाउनलोड की हुई", "आखिरी डाउनलोड की हुई", "લેટેસ્ટ", "છેલ્લે ડાઉનલોડ કરેલી", "છેલ્લી ડાઉનલોડ કરેલી",
                     "હમણાં ડાઉનલોડ કરેલી", "latest", "last", "sabse nayi", "aakhri", "chelli", "chhelli"]),
    "private": Words("incognito, private, inprivate, incognito mode, private browsing, private mode", ["इनकॉग्निटो", "इनकॉग्निटो मोड", "प्राइवेट", "ઇન્કોગ્નિટો", "ઇનકોગ્નિટો", "પ્રાઇવેટ", "incognito", "private"]),
    "translate": Words("translate", with_do("translate", "ट्रांसलेट", "ટ્રાન્સલેટ", "अनुवाद", "અનુવાદ", "ભાષાંતર")),
    "readout": Words("read, read out, read aloud, read out loud, read to me, read me", verb("पढ़ सुना", "વાંચ સંભળાવ") + ["पढ़कर सुनाओ", "पढ़ के सुनाओ", "पढ़कर बताओ", "વાંચીને સંભળાવો", "વાંચી સંભળાવો",
                                                                                                "padhkar sunao", "padh ke sunao", "vanchi sambhlavo", "vanchine sambhlavo"]),
    "remark": Words(
        "oops, sorry, wrong, that was wrong, my mistake, not this, not that, no not that, that's wrong, no no, oh no",
        ["गलती हो गई", "गलत हो गया", "अरे नहीं", "ये नहीं", "यह नहीं", "नहीं नहीं", "ये नहीं चाहिए", "सॉरी", "ભૂલ થઈ ગઈ", "ભૂલ થઈ", "ખોટું થઈ ગયું", "આ નહીં", "ના ના",
         "આ નથી જોઈતું", "સોરી", "galti ho gayi", "bhul thai gai"]),
    # Small words that add nothing to a command, wherever in it they turn up.
    "soft": Words(
        "please, just, also, too, as well, again, properly, once, kindly, right now, for me",
        ["ज़रा", "ज़रा सा", "ज़रा सी", "एकदम", "जल्दी जल्दी", "जरूर", "બિલકુલ", "એકદમ", "ekdum", "ekdam", "જરાક", "ઘડીક", "प्लीज", "भाई", "यार", "अभी", "जल्दी", "जल्दी से", "भी", "एक बार", "बिल्कुल", "पूरी तरह", "पूरी तरह से", "फिर से", "कृपया", "ही", "तो", "वाला", "वाली", "वाले",
         "और थोड़ा सा", "अभी भी", "હજી", "હજુ", "હજી પણ", "haji", "haju", "still", "further",
         "જરા", "પ્લીઝ", "ભાઈ", "હવે", "હમણાં", "જલદી", "જલ્દી", "પણ", "એક વાર", "એકવાર", "સાવ", "પાછું", "પાછો", "પાછી", "ફરીથી", "તો", "જ", "please", "ek bar"]),
    # Politeness and hesitation at the start or end.
    "filler": Words(
        "please, hey, ok, okay, now, just, can you, could you, would you, will you, can you please, could you please, "
        "i want you to, i want to, i would like to, i'd like to, i need to, i need you to, i have to, let me, let's, um, uh, hmm, er, "
        "for me, right now, quickly, so, well, alright, kindly, thanks, thank you, first, first of all, again, hi, hello, sir, bro, "
        "help me, help me to, i need, i want, do one thing, hey ishara, ok ishara, ishara, hey computer, ok computer, can we, buddy, dear, madam",
        ["ज़रा", "कृपया", "प्लीज", "अरे", "भाई", "भैया", "यार", "अभी", "जल्दी", "जल्दी से", "अब", "मेरे लिए", "अच्छा", "सुनो", "देखो", "जी", "ठीक है", "हां", "मुझे", "हमें", "पहले",
         "सबसे पहले", "एक बार", "फिर से", "भी", "ना", "तो", "सर", "मैडम", "बेटा", "एक काम करो", "इशारा", "सुनो इशारा", "हे इशारा", "देखो तो", "देखिए", "सुनिए", "फिर", "जल्दी जल्दी",
         "બેટા", "દીકરા", "એક કામ કરો", "ઇશારા", "ઈશારા", "હે ઇશારા", "સાંભળ", "જો ને", "સાહેબ", "chal", "चल", "चलो", "सुन", "सुन ना", "सुनो ना", "अजी", "ओए", "ओ", "साहब", "मैडम जी", "एक मिनट", "एक मिनट के लिए", "थोड़ी देर", "थोड़ी देर के लिए", "मेरे को", "मेरेको", "हमको",
         "અલ્યા", "હાલો", "હાલો ને", "સાંભળો ને", "સાંભળ ને", "બસ", "થોડી વાર", "ઘડીક", "ઘડીક વાર", "એક મિનિટ", "આપણે", "અમારે",
         "મહેરબાની કરીને", "કૃપા કરીને", "પ્લીઝ", "ભાઈ", "બેન", "અરે", "જલદી", "જલ્દી", "હવે", "હમણાં", "મારા માટે", "જરા", "સાંભળો", "જુઓ", "ઠીક છે", "હા", "મારે", "મને", "પહેલા", "પહેલાં",
         "સૌથી પહેલા", "સૌ પ્રથમ", "એક વાર", "ફરીથી", "પણ", "ને", "તો", "please", "suno", "are", "yar"],
    ),
}
GROUPS["comma"].english[","] = [(",",)]  # a pause, which cannot be written as a word above
