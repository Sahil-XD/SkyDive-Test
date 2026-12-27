"""The words Ishara understands, grouped by meaning.

Each group lists English phrases first, then Hindi and Gujarati ones. A Hindi or
Gujarati word needs writing only once in any script: खोलो, ખોલો and kholo are the
same to the matcher. It is still spelled in each script here where the two
languages differ, so that people who read them can check the lists.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from .patterns import Words
from .text import to_latin


def _join(stem: str, ending: str) -> list[str]:
    """Attach an ending to a verb stem, in the ways people pronounce it.

    The weak "a" before the last letter drops out when a vowel follows, so
    mokal + i is said "mokli". Both spellings are kept.
    """
    stem = to_latin(stem)
    forms = [stem + ending]
    if ending[:1] in tuple("aeiou") and re.search(r"[aeiou][^aeiou]+a[^aeiou]+$", stem):
        forms.append(re.sub(r"a([^aeiou]+)$", r"\1", stem) + ending)
    return forms


def verb(hindi: str = "", gujarati: str = "") -> list[str]:
    """All the ways a verb is said as a request, from its stem.

    "khol" gives kholo, kholna, kholiye, khol do... and kholjo, kholi nakho...
    """
    forms: list[str] = []
    for stem in hindi.split():
        for ending in ("", "o", "na", "iye", "ie", "en", "iyega"):
            forms += _join(stem, ending)
        forms += [f"{to_latin(stem)} {helper}" for helper in
                  ("do", "de", "dena", "dijiye", "dijie", "den", "lo", "le", "lena", "dijiyega", "do na")]
    for stem in gujarati.split():
        for ending in ("", "o", "jo", "sho", "vu", "vun", "vanu", "ne"):
            forms += _join(stem, ending)
        for helper in ("do", "de", "dejo", "deje", "nakho", "nakh", "nakhjo", "aapo", "apo", "aap", "lo", "le",
                       "devu", "dyo"):
            forms += [f"{form} {helper}" for form in _join(stem, "i")]
    return forms


def every_gender(*stems: str) -> list[str]:
    """Adjectives change with what they describe: chhota, chhoti, chhote, નાનું, નાનો, નાની."""
    return [to_latin(stem) + ending for stem in stems for ending in ("a", "i", "e", "u", "un", "o")]


DO = [
    *"karo kar karna kariye karie kijiye kijie karen karein kardo karde karoge karega".split(),
    *(f"kar {h}" for h in ("do", "de", "dena", "dijiye", "dijie", "den", "lo", "le", "ke do", "do na")),
    *"karjo karsho karvu karvanu karne".split(),
    *(f"kari {h}" for h in ("do", "de", "dejo", "nakho", "nakh", "aapo", "apo", "aap", "lo", "dyo")),
]
HIT = ["maro", "maaro", "mar", "mar do", "maro na", "mari do", "maari do", "lagao", "laga do"]


def with_do(*nouns: str, also: Iterable[str] = ()) -> list[str]:
    """Phrases such as "band karo" or "click kar do"."""
    return [f"{noun} {do}" for noun in nouns for do in (*DO, *also)]


GROUPS: dict[str, Words] = {
    # Joining words -----------------------------------------------------------
    "and": Words("and, also, &", ["और", "અને", "ane", "aur", "tatha", "ne pachi"]),
    "then": Words(
        "then, and then, after that, and after that, afterwards",
        ["फिर", "और फिर", "उसके बाद", "और उसके बाद", "इसके बाद", "बाद में", "phir", "fir", "aur fir",
         "પછી", "અને પછી", "ત્યાર પછી", "ત્યારબાદ", "ત્યાર બાદ", "પછીથી", "એ પછી", "pachhi", "pachi"],
    ),
    # Small words around a name -------------------------------------------------
    "ko": Words("", ["को", "ને", "ko", "ne", "nu", "नु", "નું", "નો", "ની"]),
    "ka": Words("", ["का", "की", "के", "નું", "નો", "ની", "ના", "ka", "ki", "ke", "nu", "no", "ni", "na"]),
    "on": Words("on, at, in, inside, over", ["पर", "पे", "में", "પર", "માં", "ઉપર", "par", "pe", "mein", "me",
                                             "ma", "maa", "ke andar", "के अंदर", "ની અંદર", "પે"]),
    "from": Words("from", ["से", "से लेकर", "માંથી", "થી", "se", "mathi", "thi"]),
    "to": Words("to, into, as", ["में", "को", "માં", "ને", "par", "पर", "પર"]),
    "named": Words(
        "called, named, with the name, by the name of, titled, name",
        ["नाम का", "नाम की", "नाम के", "नाम से", "naam ka", "naam se", "naam ki", "nam ka",
         "નામનું", "નામનો", "નામની", "નામ નું", "નામથી", "નામ થી", "નામે", "naamnu", "namnu"],
    ),
    "a": Words("a, an, the, my, this, that, new, one", ["एक", "नया", "नयी", "नई", "એક", "નવું", "નવો", "નવી",
                                                         "यह", "ये", "આ"]),
    "new": Words("new, another", ["नया", "नयी", "नई", "નવું", "નવો", "નવી", "naya", "nayi", "navu", "navo",
                                  "navi", "ek aur", "ek naya", "એક નવું", "એક નવો", "બીજું"]),
    "percent": Words("percent, %, per cent, percentage", ["प्रतिशत", "फीसदी", "परसेंट", "ટકા", "પરસેન્ટ", "taka"]),
    # Things people do ------------------------------------------------------------
    "do": Words("", DO),
    "open": Words(
        "open, launch, start, run, open up, bring up, start up, fire up",
        verb("khol", "khol") + verb("खोल", "ખોલ")
        + with_do("open", "ओपन", "ઓપન", "start", "स्टार्ट", "સ્ટાર્ટ", "launch", "लॉन्च", "chalu", "चालू",
                  "ચાલુ", "shuru", "शुरू", "શરૂ")
        + ["चालू", "shuru"],
    ),
    "goto": Words("go to, take me to, navigate to, visit, bring me to", []),
    "close": Words(
        "close, quit, exit, kill, shut, close down",
        with_do("band", "बंद", "બંધ", "close", "क्लोज", "ક્લોઝ", "bandh"),
    ),
    "switch": Words("switch to, switch over to, go to, change to, show me, focus, focus on, jump to",
                    ["पर जाओ", "पे जाओ", "पर चलो", "पर ले जाओ", "સામે લાવો", "પર જાઓ", "પર જાવ", "પર લઈ જાઓ",
                     "par jao", "pe jao", "par chalo", "par java", "me jao", "में जाओ", "માં જાઓ", "માં જાવ",
                     "सामने लाओ", "samne lao", "दिखाओ", "બતાવો"]),
    "go": Words("go", verb("ja", "") + ["जाओ", "जा", "चलो", "જાઓ", "જાવ", "જા", "ચાલો", "jaao", "jao",
                                         "javo", "le jao", "ले जाओ", "લઈ જાઓ"]),
    "minimize": Words("minimize, minimise, hide",
                      with_do("minimize", "मिनिमाइज", "મિનિમાઇઝ", "minimise", "hide", *every_gender("छोट", "નાન"))),
    "maximize": Words("maximize, maximise, make big, make full screen, enlarge",
                      with_do("maximize", "मैक्सिमाइज", "મેક્સિમાઇઝ", "maximise", "full size",
                              *every_gender("बड", "મોટ", "पूर"))),
    "restore": Words("restore, unmaximize, make normal", with_do("restore", "रिस्टोर", "રિસ્ટોર", "normal")),
    "click": Words(
        "click, click on, tap, tap on, press, press on, select, choose, hit, push, pick, activate",
        with_do("click", "क्लिक", "ક્લિક", "select", "सिलेक्ट", "સિલેક્ટ", "tap", "टैप", "ટેપ", "पसंद",
                "પસંદ", "press", "प्रेस", "પ્રેસ", also=HIT)
        + verb("daba chun", "dabav dab") + verb("दबा चुन", "દબાવ દબ"),
    ),
    "double": Words("double click, double click on, double tap, double-click, double-click on",
                    with_do("double click", "डबल क्लिक", "ડબલ ક્લિક", also=HIT)),
    "rightclick": Words("right click, right click on, right-click, right-click on",
                        with_do("right click", "राइट क्लिक", "રાઇટ ક્લિક", also=HIT)),
    "press": Words(
        "press, hit, push, tap, press the",
        verb("daba", "dabav dab") + verb("दबा", "દબાવ દબ") + with_do("press", "प्रेस", "પ્રેસ") + HIT,
    ),
    "type": Words(
        "type, write, type in, write down, type out, input, enter the text, key in",
        verb("likh", "lakh") + verb("लिख", "લખ") + with_do("type", "टाइप", "ટાઇપ", "enter", "लिखाई"),
    ),
    "scroll": Words("scroll, page, move, go", with_do("scroll", "स्क्रोल", "સ્ક્રોલ", "स्क्रॉल") + ["स्क्रोल", "સ્ક્રોલ"]
                    + ["जाओ", "જાઓ", "જાવ", "jao", "javo", "चलो", "करो", "કરો", "karo", "kar do", "ले जाओ",
                       "લઈ જાઓ", "खिसकाओ", "ખસેડો"]),
    "search": Words(
        "search, search for, look up, look for, google, find, find me, search about",
        verb("dhoondh dhund khoj", "shodh") + verb("ढूंढ ढूँढ खोज", "શોધ")
        + with_do("search", "सर्च", "સર્ચ", "find", "खोज", "શોધ", "talash", "तलाश"),
    ),
    "play": Words("play, play me, put on",
                  verb("chala baja", "vagad chalav") + verb("चला बजा", "વગાડ ચલાવ")
                  + with_do("play", "प्ले", "પ્લે", "chalu", "चालू", "ચાલુ") + ["लगाओ", "lagao", "સંભળાવો", "सुनाओ"]),
    "look": Words("show, show me, see, check, watch", verb("dekh dikha", "batav jo") + verb("देख दिखा", "બતાવ જો")),
    "take": Words("take, capture, grab, get",
                  ["लो", "ले लो", "लेना", "लीजिए", "खींचो", "खींच लो", "निकालो", "લો", "લઈ લો", "પાડો", "પાડી લો",
                   "lo", "le lo", "khincho", "pado", "nikalo"] + with_do("capture", "लो")),
    "make": Words("create, make, make me, add", verb("bana", "banav") + verb("बना", "બનાવ") + with_do("create", "क्रिएट")),
    "delete": Words(
        "delete, remove, erase, trash, get rid of, throw away",
        verb("hata mita", "kadh bhuns") + verb("हटा मिटा", "કાઢ ભૂંસ દૂર કર")
        + with_do("delete", "डिलीट", "ડિલીટ", "remove", "રિમૂવ", "રદ", "દૂર", "रिमूव"),
    ),
    "rename": Words("rename, change the name of", with_do("rename", "रीनेम", "રીનેમ")),
    "move": Words("move, shift, put, transfer",
                  verb("dal daal bhej le ja rakh", "khased muk nakh") + verb("डाल भेज रख", "ખસેડ મૂક નાખ મોકલ")
                  + with_do("move", "मूव", "મૂવ")),
    "clear": Words("clear, empty, erase, wipe",
                   with_do("clear", "क्लियर", "ક્લિયર", "saaf", "साफ", "સાફ", "khali", "खाली", "ખાલી")
                   + ["sab mitao", "सब मिटाओ", "બધું ભૂંસી નાખો", "sab hatao"]),
    "save": Words("save, save it, save this, save the file, save file, save changes",
                  with_do("save", "सेव", "સેવ", "file save", "फाइल सेव", "ફાઇલ સેવ")
                  + ["सहेजो", "सहेज लो", "સાચવો", "સાચવી લો", "sachvo"]),
    "send": Words("send, send it, send this", verb("bhej", "mokal") + verb("भेज", "મોકલ") + with_do("send", "सेंड", "સેન્ડ")),
    "turn": Words("turn, switch, set, put", []),
    "set": Words("set, make, change, put, turn, keep, set the",
                 with_do("set", "सेट", "સેટ") + DO + verb("rakh", "rakh") + verb("रख", "રાખ") + ["ले जाओ"]),
    "enable": Words("turn on, switch on, enable, activate, start",
                    with_do("on", "ऑन", "ઓન", "chalu", "चालू", "ચાલુ", "shuru", "शुरू", "શરૂ", "enable", "लागू")
                    + ["on", "चालू", "ચાલુ", "lagao", "लगाओ"]),
    "disable": Words("turn off, switch off, disable, deactivate, stop",
                     with_do("off", "ऑफ", "ઓફ", "band", "बंद", "બંધ", "bandh", "disable") + ["off", "हटाओ"]),
    "stop": Words("stop, end, finish", with_do("band", "बंद", "બંધ", "stop", "khatam", "खत्म", "પૂરું", "bandh")
                  + verb("rok", "rok") + verb("रोक", "રોક")),
    # Amounts and directions ---------------------------------------------------------
    "more": Words(
        "up, increase, raise, higher, louder, more, turn up, brighter, boost, bump up",
        verb("badha", "vadhar") + verb("बढ़ा", "વધાર")
        + with_do("zyada", "ज्यादा", "tez", "तेज", "વધારે", "વધુ", "up", "अप", "increase",
                  *every_gender("ऊंच", "મોટ")) + ["zyada", "ज्यादा", "વધારે", "વધુ", "tez", "तेज", "up"],
    ),
    "less": Words(
        "down, decrease, lower, reduce, quieter, less, turn down, dimmer, dim, softer",
        verb("ghata", "ghatad") + verb("घटा", "ઘટાડ")
        + with_do("kam", "कम", "down", "डाउन", "neeche", "नीचे", "decrease", "धीरे",
                  *every_gender("धीम", "ઓછ", "हल्क"))
        + ["kam", "कम", "dheere", "धीरे", "down", *every_gender("ઓછ", "धीम")],
    ),
    "little": Words("a little, a bit, slightly, little, a little bit, bit, some",
                    ["थोड़ा", "थोड़ी", "थोडा सा", "थोड़ा सा", "जरा", "ज़रा", "થોડું", "થોડો", "થોડી", "જરા", "thoda",
                     "thodi", "thodu", "thoda aur", "थोड़ा और", "और थोड़ा", "થોડું વધારે"]),
    "lot": Words("a lot, a lot more, much, way, far, fast, more", ["बहुत", "ज्यादा", "और", "ખૂબ", "ઘણું", "bahut", "aur", "વધારે"]),
    "up": Words("up, upward, upwards", ["ऊपर", "ऊपर की तरफ", "ऊपर की ओर", "ઉપર", "ઉપરની તરફ", "upar", "oopar", "uper"]),
    "down": Words("down, downward, downwards",
                  ["नीचे", "नीचे की तरफ", "नीचे की ओर", "નીચે", "નીચેની તરફ", "neeche", "niche", "nichhe"]),
    "left": Words("left, to the left, on the left, left side, to the left side, on the left side",
                  ["बाएं", "बायीं तरफ", "बाईं ओर", "बाईं तरफ", "बायें", "ડાબે", "ડાબી બાજુ", "ડાબી તરફ", "left", "लेफ्ट",
                   "લેફ્ટ", "left side", "लेफ्ट साइड", "લેફ્ટ સાઇડ", "left me", "left side me", "baaye", "baayi taraf",
                   "dabi baju", "ડાબી બાજુએ", "लेफ्ट में", "left taraf"]),
    "right": Words("right, to the right, on the right, right side, to the right side, on the right side",
                   ["दाएं", "दायीं तरफ", "दाईं ओर", "दाईं तरफ", "दायें", "જમણે", "જમણી બાજુ", "જમણી તરફ", "right", "राइट",
                    "રાઇટ", "right side", "राइट साइड", "રાઇટ સાઇડ", "right me", "right side me", "daaye", "daayi taraf",
                    "jamni baju", "જમણી બાજુએ", "राइट में", "right taraf"]),
    "top": Words("top, to the top, to top, the top, the beginning, to the start, all the way up, to the beginning",
                 ["सबसे ऊपर", "एकदम ऊपर", "बिल्कुल ऊपर", "शुरू में", "સૌથી ઉપર", "છેક ઉપર", "એકદમ ઉપર", "શરૂઆતમાં", "sabse upar",
                  "sauthi upar", "ekdam upar"]),
    "bottom": Words("bottom, to the bottom, to bottom, the bottom, the end, to the end, all the way down",
                    ["सबसे नीचे", "एकदम नीचे", "बिल्कुल नीचे", "आखिर में", "સૌથી નીચે", "છેક નીચે", "એકદમ નીચે", "અંતમાં",
                     "sabse neeche", "sauthi niche", "ekdam niche"]),
    "full": Words("full, maximum, max, highest, fully, all the way, to the max",
                  ["पूरा", "पूरी", "फुल", "मैक्सिमम", "પૂરું", "પૂરો", "પૂરી", "ફુલ", "full", "sabse zyada", "સૌથી વધારે"]),
    "half": Words("half, halfway, to half", ["आधा", "आधी", "અડધું", "અડધો", "અડધી", "aadha", "adhu", "hoaf", "हाफ"]),
    "least": Words("minimum, min, lowest", ["सबसे कम", "मिनिमम", "સૌથી ઓછું", "સૌથી ઓછો", "minimum"]),
    # Nouns ------------------------------------------------------------------------------
    "volume": Words("volume, sound, the volume, the sound, audio, speaker volume, sound level, volume level",
                    ["आवाज", "आवाज़", "वॉल्यूम", "वोल्यूम", "साउंड", "ध्वनि", "અવાજ", "વોલ્યુમ", "સાઉન્ડ", "volume", "sound",
                     "awaaz", "awaj", "aawaj", "volume ko", "आवाज को", "અવાજને"]),
    "brightness": Words("brightness, the brightness, screen brightness, display brightness, the screen brightness",
                        ["ब्राइटनेस", "रोशनी", "चमक", "બ્રાઇટનેસ", "બ્રાઈટનેસ", "પ્રકાશ", "ચમક", "brightness", "roshni",
                         "स्क्रीन की ब्राइटनेस", "स्क्रीन की रोशनी", "સ્ક્રીનની બ્રાઇટનેસ", "screen ki brightness",
                         "brightness ko"]),
    "window": Words("window, the window, this window, this, it, current window, the current window, this app",
                    ["विंडो", "विन्डो", "यह विंडो", "ये विंडो", "इस विंडो", "इसे", "यह", "ये", "વિન્ડો", "આ વિન્ડો", "આને",
                     "આ", "isko", "is", "yeh window", "is window", "window"]),
    "everything": Words("everything, all windows, all the windows, all, every window, all apps",
                        ["सब", "सब कुछ", "सारी विंडो", "सभी विंडो", "બધું", "બધી વિન્ડો", "બધું જ", "sab kuch", "sab",
                         "sari window", "badhu"]),
    "computer": Words("computer, the computer, my computer, pc, the pc, my pc, laptop, the laptop, my laptop, system, "
                      "the system, windows, this computer, this pc, this laptop",
                      ["कंप्यूटर", "कम्प्यूटर", "पीसी", "लैपटॉप", "सिस्टम", "કમ્પ્યુટર", "કોમ્પ્યુટર", "પીસી", "લેપટોપ",
                       "સિસ્ટમ", "computer", "laptop", "pc"]),
    "screen": Words("screen, the screen, my screen, this screen, display", ["स्क्रीन", "સ્ક્રીન", "screen", "डिस्प्ले", "ડિસ્પ્લે"]),
    "tab": Words("tab, the tab, this tab, browser tab", ["टैब", "ટેબ", "tab", "यह टैब", "આ ટેબ", "ye tab"]),
    "song": Words("song, track, music, video, the song, the music, the video, the track",
                  ["गाना", "गाने", "गीत", "म्यूजिक", "वीडियो", "संगीत", "ગીત", "ગાયન", "મ્યુઝિક", "વિડિયો", "સંગીત", "ગીતો",
                   "gaana", "gana", "gane", "geet", "music", "video", "ગાનું", "ગાના"]),
    "next": Words("next, following", ["अगला", "अगली", "अगले", "આગલું", "આગળનું", "આગલો", "આગળનો", "પછીનું", "પછીનો", "પછીની",
                                       "agla", "agli", "agle", "aaglu", "pachhinu", "next", "नेक्स्ट", "નેક્સ્ટ"]),
    "previous": Words("previous, last, prior", ["पिछला", "पिछली", "पिछले", "પાછલું", "પાછલો", "પાછલી", "પહેલાનું", "પહેલાનો",
                                                 "pichhla", "pichla", "pichhli", "pachhlu", "previous", "पहले वाला"]),
    "back": Words("back, go back, previous page, the previous page, backwards",
                  ["पीछे", "वापस", "पिछला पेज", "પાછળ", "પાછા", "પાછું", "peeche", "piche", "wapas", "vapas", "pachal",
                   "pacha", "back", "बैक", "બેક"]),
    "forward": Words("forward, go forward, next page, the next page", ["आगे", "अगला पेज", "આગળ", "aage", "aagal", "forward"]),
    "folder": Words("folder, the folder, directory", ["फोल्डर", "फ़ोल्डर", "ફોલ્ડર", "folder"]),
    "file": Words("file, the file, document, the document, a file", ["फाइल", "फ़ाइल", "ફાઇલ", "ફાઈલ", "file", "document"]),
    "settings": Words("settings, setting, the settings, options, preferences",
                      ["सेटिंग", "सेटिंग्स", "સેટિંગ", "સેટિંગ્સ", "setting", "settings"]),
    "number": Words("number, option, item, choice", ["नंबर", "नम्बर", "નંબર", "number", "nambar"]),
    "numbers": Words("numbers, labels, hints, number labels, the numbers", ["नंबर", "नम्बर", "નંબર", "number", "nambar", "numbers"]),
    "routine": Words("routine, a routine, the routine, shortcut, macro, workflow, my routine",
                     ["रूटीन", "रुटीन", "રૂટિન", "રૂટીન", "routine", "रूटीन को"]),
    "step": Words("step, steps, action, actions, things, thing", ["कदम", "स्टेप", "स्टेप्स", "પગલાં", "પગલું", "સ્ટેપ", "steps", "step", "kaam"]),
    "recording": Words("recording, recording a routine, recording routine, recording steps",
                       ["रिकॉर्डिंग", "रिकॉर्ड", "રેકોર્ડિંગ", "રેકોર્ડ", "recording", "record"]),
    "darkmode": Words("dark mode, dark theme, night mode, the dark mode",
                      ["डार्क मोड", "डार्क थीम", "ડાર્ક મોડ", "ડાર્ક થીમ", "dark mode", "नाइट मोड"]),
    "lightmode": Words("light mode, light theme, day mode", ["लाइट मोड", "લાઇટ મોડ", "light mode", "लाइट थीम"]),
    "screenshot": Words("screenshot, a screenshot, screen shot, a screen shot, the screenshot, picture of the screen, "
                        "a picture of the screen, screen capture",
                        ["स्क्रीनशॉट", "स्क्रीन शॉट", "સ્ક્રીનશોટ", "સ્ક્રીન શોટ", "screenshot", "ek screenshot", "एक स्क्रीनशॉट",
                         "એક સ્ક્રીનશોટ", "screen ka photo", "स्क्रीन का फोटो", "સ્ક્રીનનો ફોટો"]),
    "dictation": Words("dictation, dictation mode, typing mode, voice typing",
                       ["डिक्टेशन", "ડિક્ટેશન", "dictation", "बोलकर लिखना", "voice typing", "वॉइस टाइपिंग", "વૉઇસ ટાઇપિંગ"]),
    "desktop": Words("desktop, the desktop, my desktop", ["डेस्कटॉप", "ડેસ્કટોપ", "desktop"]),
    # Asking how ---------------------------------------------------------------------------
    "howto": Words(
        "teach me, teach me how to, teach me to, show me how to, show me how i can, how do i, how do you, how to, how can i, "
        "guide me to, help me learn to, help me learn how to, explain how to, tell me how to, "
        "i want to learn how to, i want to learn to, walk me through, guide me on how to, how should i",
        ["मुझे सिखाओ कि", "मुझे सिखाओ", "मुझे बताओ कि", "मुझे बताओ", "मुझे दिखाओ कि", "મને શીખવાડો કે", "મને શીખવો કે",
         "મને શીખવાડો", "મને બતાવો કે"],
    ),
    "how": Words("", ["कैसे", "किस तरह", "કેવી રીતે", "કેમ", "kaise", "kese", "kevi rite", "kem"]),
    "howafter": Words(
        "how",
        ["कैसे करें", "कैसे करे", "कैसे करते हैं", "कैसे करू", "कैसे करूं", "कैसे करना है", "कैसे", "कैसे खोलें", "कैसे होता है",
         "करना सिखाओ", "करना सिखा दो", "सिखाओ", "सिखा दो", "kaise kare", "kaise karen", "kaise karte hain", "kaise karu",
         "kaise karna hai", "kaise", "karna sikhao", "sikhao", "sikha do", "kaise karte hai", "kaise kiya jata hai",
         "કેવી રીતે કરવું", "કેવી રીતે કરાય", "કેવી રીતે કરું", "કેમ કરવું", "કેમ કરાય", "કેવી રીતે", "શીખવાડો", "શીખવો", "કરતા શીખવાડો",
         "કરતાં શીખવાડો", "kevi rite karvu", "kevi rite karay", "kem karvu", "kem karay", "kevi rite", "shikhvado"],
    ),
    "me": Words("me, us", ["मुझे", "हमें", "મને", "અમને", "mujhe", "muje", "mane"]),
    # Politeness and hesitation, ignored wherever it is safe to ----------------------------------
    "filler": Words(
        "please, hey, ok, okay, now, just, can you, could you, would you, will you, can you please, could you please, "
        "i want you to, i want to, i would like to, i'd like to, i need to, i need you to, let's, lets, um, uh, hmm, er, "
        "for me, right now, quickly, so, well, alright, kindly, thanks, thank you",
        ["जरा", "ज़रा", "कृपया", "प्लीज", "अरे", "भाई", "यार", "अभी", "जल्दी", "जल्दी से", "अब", "मेरे लिए", "अच्छा", "सुनो", "जी",
         "મહેરબાની કરીને", "પ્લીઝ", "ભાઈ", "અરે", "જલદી", "હવે", "હમણાં", "મારા માટે", "જરા", "કૃપા કરીને", "સાંભળો",
         "zara", "jara", "please", "bhai", "yaar", "abhi", "jaldi", "jaldi se", "ab", "arre", "are", "na", "to",
         "mere liye", "mara mate", "have", "suno"],
    ),
}
