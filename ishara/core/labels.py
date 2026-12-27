"""What pressing something would do, going by what it is called, in three languages.

Buttons are rarely called just "Send". It is "Send (Ctrl-Enter)", "भेजें (Ctrl-Enter)",
"Pay ₹499 securely" or "બધા માટે ડિલીટ કરો". So single words are looked for, and for
Hindi and Gujarati the beginnings of words, because their endings change.
"""

from __future__ import annotations

import re
import unicodedata

from ..language.text import normalize, to_devanagari


def _script(word: str) -> str:
    """Gujarati as Devanagari, without the dots that people write in two ways."""
    return unicodedata.normalize("NFD", to_devanagari(word)).replace("\u093c", "").replace("\u0901", "\u0902")


def words_of(text: str) -> tuple[str, ...]:
    """The words of a label in a form that can be compared."""
    return tuple(_script(word) for word in normalize(text).split())


def _phrases(text: str) -> list[list[tuple[str, bool]]]:
    """ "भेज*, जमा कर*": phrases, and for each word whether anything may follow it."""
    return [[(_script(w.rstrip("*")), w.endswith("*")) for w in phrase.split()] for phrase in text.split(",") if phrase.strip()]


def _english(pattern: str) -> re.Pattern[str]:
    return re.compile(rf"(?<!\w)(?:{pattern})(?!\w)", re.I)


# (what to ask, English, Hindi and Gujarati). The first that fits is used.
_RISKS: list[tuple[str, re.Pattern[str], list[list[tuple[str, bool]]]]] = [
    ("ask_lose_work", _english(
        r"don'?t save|do not save|discard(?: changes| draft)?|replace|overwrite|reset|restore defaults|revert|factory reset|format|"
        r"end task|sign out everywhere|(?:close|exit|quit|leave) (?:without saving|anyway)|leave (?:page|site)|"
        r"cancel (?:my |your |this )?(?:order|booking|subscription|ticket|tickets|transaction|appointment|membership|plan|reservation)"),
     _phrases("सहेजें नहीं, न सहेजें, नहीं सहेजें, सेव न, सेव मत, सेव नहीं, त्याग*, रीसेट, बदल दें, ऑर्डर रद्द, टिकट रद्द, बुकिंग रद्द, "
              "સાચવશો નહીં, સાચવવું નહીં, સેવ ન, સેવ કરશો નહીં, સેવ નહીં, રીસેટ, બદલી નાખો, ખારિજ, ઓર્ડર રદ, ટિકિટ રદ, બુકિંગ રદ")),
    ("ask_pay", _english(
        r"pay|buy|purchase|place (?:your |an )?(?:order|bid)|order now|checkout|check out|proceed to (?:pay|buy|checkout)|"
        r"(?:make|continue to|proceed to|complete|confirm) (?:a |the )?payment|transfer|send money|donate|add money|"
        r"confirm (?:order|booking|purchase|transfer)|book now|book(?: \w+)? tickets?|recharge|rent|top ?up|start .*trial"),
     _phrases("भुगतान, पेमेंट कर*, पे करें, पे कर*, खरीद*, ऑर्डर कर*, ऑर्डर दें, ऑर्डर प्लेस, रिचार्ज, ट्रांसफर, पैसे भेज*, अभी बुक, टिकट बुक, दान कर*, "
              "ચૂકવ*, ચુકવ*, પેમેન્ટ કર*, પે કરો, ખરીદ*, ઓર્ડર કર*, ઓર્ડર આપો, રિચાર્જ, ટ્રાન્સફર, પૈસા મોકલ*, હમણાં બુક, ટિકિટ બુક, દાન કર*")),
    ("ask_press_delete", _english(
        r"delete(?: all| forever| permanently| account| for everyone| for me)?|permanently delete|remove(?: all)?|erase(?: all)?|"
        r"empty (?:the )?(?:recycle bin|trash|bin|spam|folder)|clear (?:the )?(?:chat|chats|all chats|history|data|browsing data|now)|uninstall|"
        r"move to (?:the )?(?:trash|bin)|deactivate account|unfriend|block|(?:exit|leave) (?:the )?(?:group|channel|server|team)|wipe"),
     _phrases("हटा*, डिलीट, मिटा*, अनइंस्टॉल, ग्रुप से बाहर, ग्रुप छोड़*, ब्लॉक, रीसायकल बिन खाली, "
              "કાઢી નાખ*, દૂર કર*, ડિલીટ, ભૂંસ*, હટાવ*, અનઇન્સ્ટોલ, ગ્રુપમાંથી બહાર, ગ્રુપ છોડ*, બ્લૉક, બ્લોક, રિસાયકલ બિન ખાલી")),
    ("ask_send", _english(
        r"send|send (?:now|message|email|invitation|invite|anyway)|reply all|post|publish|tweet|submit|share now|schedule send|comment|turn in|hand in|unsend"),
     _phrases("भेज*, सेंड, अभी शेयर, सबमिट, जमा कर*, पोस्ट, प्रकाशित, पब्लिश, ट्वीट, टिप्पणी कर*, टिप्पणी, "
              "મોકલ*, સેન્ડ, હમણાં શેર, સબમિટ, જમા કર*, પોસ્ટ, પ્રકાશિત, પબ્લિશ, ટ્વીટ, ટિપ્પણી કર*, ટિપ્પણી")),
    ("ask_press_power", _english(r"shut ?down|restart(?: now)?|reboot|power off|hibernate"),
     _phrases("शट डाउन, शटडाउन, पुनरारंभ, पुनः आरंभ, रीस्टार्ट, रिस्टार्ट, शट डाउन कर*, શટ ડાઉન, શટડાઉન, પુનઃપ્રારંભ, ફરી શરૂ, રીસ્ટાર્ટ")),
    ("ask_agree", _english(
        r"i agree|agree(?: and continue)?|accept(?: all)?|i accept|allow(?: access)?|grant(?: access)?|give access|install(?: now)?|"
        r"(?:run|install|open|proceed|continue|keep|download) anyway|yes,? i'?m sure|enable (?:content|editing|macros)|trust|always trust|"
        r"authori[sz]e|sign in with .+|continue as .+|make default|share (?:your |my |the )?(?:entire )?screen|subscribe"),
     _phrases("सहमत, स्वीकार, अनुमति, इंस्टॉल, स्थापित, फिर भी, स्क्रीन शेयर, सब्सक्राइब, "
              "સહમત, સ્વીકાર*, પરવાનગી, મંજૂરી આપ*, મંજૂરી, ઇન્સ્ટોલ, ઇન્સ્ટૉલ, તેમ છતાં, સ્ક્રીન શેર, સબ્સ્ક્રાઇબ")),
]  # fmt: skip
_SIGN_OUT = (_english(r"sign ?out|log ?(?:off|out)"), _phrases("साइन आउट, लॉग आउट, लॉगआउट, સાઇન આઉટ, લૉગ આઉટ, લોગ આઉટ, લોગઆઉટ"))
_RUN = (_english(r"run"), _phrases("चलाएं, चलाएँ, ચલાવો"))
_MONEY = re.compile(r"(?:₹|\brs\.?|\binr|\$|€|£)\s?\d", re.I)

# "New post", "View order": these begin something or show something, and nothing is sent or paid yet.
_HARMLESS_START = re.compile(
    r"^(?:new|create|compose|write|start a|add a|view|see|show|hide|next|previous|read|learn|how|why|undo|search|filter|sort|scheduled|"
    r"my|your|all|recent|about)\b", re.I)
_NEGATION = re.compile(r"^(?:don'?t|do not|never|not now|no\b|cancel$|stop )", re.I)
_HARMLESS_START_INDIC = {_script(w) for w in ["नई", "नया", "नए", "मेरे", "मेरा", "मेरी", "सभी", "देखें", "देखो", "खोजें", "नવી", "નવું", "નવો", "મારા", "મારી", "મારું", "બધા", "બધી", "જુઓ", "શોધો"]}
_NEGATION_INDIC = {_script(w) for w in ["न", "नहीं", "मत", "ના", "નહીં", "નહિ", "ન"]}

# Names of files, people and pages also contain such words. There, only the word by itself counts.
_CONTENT = {"list item", "tree item", "row", "text", "image", "tab", "document", "text box", "dropdown", "group", "pane", "window", "custom"}


def _find(words: tuple[str, ...], phrases: list[list[tuple[str, bool]]]) -> bool:
    return any(
        all(word.startswith(start) if open_ended else word == start for word, (start, open_ended) in zip(words[at:], phrase, strict=False))
        for phrase in phrases for at in range(len(words) - len(phrase) + 1))


def label_risk(label: str, role: str = "button", *, from_ai: bool = False, in_windows: bool = False, in_dialog: bool = False) -> str:
    """The question to ask before pressing it, as a key of ishara.language.replies. Empty if there is none.

    role "sentence" is for the text of a dialog, in which every word counts.
    """
    # Invisible signs could split a word for this check and not for the eye.
    plain = " ".join(re.sub(r"[\u00ad\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff&]", "", unicodedata.normalize("NFKC", label)).split())
    if not plain:
        return ""
    words = words_of(plain)
    sentence = role == "sentence"
    room = 10_000 if sentence or role in ("button", "split button", "menu item", "checkbox", "radio button") else 4 if role in _CONTENT else 24
    joined = re.search(r"\band\b|&|,|और|અને", label, re.I)
    begins = not sentence and not joined and bool(_HARMLESS_START.match(plain) or (words and words[0] in _HARMLESS_START_INDIC))
    negated = not sentence and bool(_NEGATION.match(plain) or set(words) & _NEGATION_INDIC)

    def found(english: re.Pattern[str], indic: list[list[tuple[str, bool]]]) -> bool:
        match = english.search(plain)
        if match and len(plain) - len(match.group()) <= room:
            return True
        return bool(words) and _find(words, indic) and (room > 100 or len(words) <= (2 if role in _CONTENT else 5))

    for reason, english, indic in _RISKS:
        if not found(english, indic):
            continue
        if reason != "ask_lose_work" and negated:
            continue  # "Don't allow", "डिलीट न करें"
        if reason in ("ask_send", "ask_pay", "ask_agree") and begins:
            continue
        return reason
    if role in ("button", "split button") and _MONEY.search(plain) and not begins:
        return "ask_pay"
    if not negated:
        # Signing out of a website takes a moment to repair. Signing out of Windows closes everything.
        if (from_ai or in_windows) and found(*_SIGN_OUT):
            return "ask_press_power"
        # "Run" starts a program in Windows' own questions. In an editor it is an everyday button.
        if (from_ai or in_dialog) and len(words) <= 2 and found(*_RUN):
            return "ask_agree"
    return ""
