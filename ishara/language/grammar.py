"""The commands Ishara understands without any AI.

Each rule lists the ways to say something and returns the actions to run. The
examples are shown in the app's help page and are also run as tests, so what
the help promises is what works.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from ..core.actions import Action
from . import amounts, names
from .labels import translations
from .numbers import parse_number, parse_ordinal
from .patterns import Pattern
from .text import Token, normalize
from .words import GROUPS


@dataclass
class Rule:
    name: str
    build: Callable[..., list[Action] | None]
    patterns: list[Pattern]
    examples: tuple[str, ...]
    topic: str
    # Decides between two rules that match equally well.
    priority: int
    # "type hello and press enter": may this rule follow "and" after free text?
    # Kept to actions people really chain, so "type salt and pepper" stays whole.
    after_text: bool


RULES: list[Rule] = []
_topic = ""


def topic(name: str) -> None:
    """Group the rules that follow under a heading in the help page."""
    global _topic
    _topic = name


def rule(*patterns: str, examples: Sequence[str] = (), priority: int = 0, after_text: bool = False
         ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    def add(build: Callable[..., Any]) -> Callable[..., Any]:
        compiled = [Pattern(p, GROUPS) for p in patterns]
        RULES.append(Rule(build.__name__, build, compiled, tuple(examples), _topic, priority, after_text))
        return build

    return add


# --- Turning the words in a slot into a value -------------------------------------------

_LEADING = re.compile(
    r"^(?:the|a|an|my|this|that|our|vo|wo|वो|वह|उस|પેલું|પેલી|પેલો|એ|mera|meri|mere|मेरा|मेरी|मेरे|મારું|મારો|મારી|yeh|ye|यह|ये|આ|ek|एक|એક|अपना|अपनी)\s+",
    re.I)
_APP_WORDS = re.compile(
    r"\s+(?:app|application|software|program|ऐप|एप|एप्लीकेशन|एप्लिकेशन|એપ|એપ્લિકેશન|सॉफ्टवेयर|સોફ્ટવેર)$", re.I)


# "chhoti wali file", "સવાર વાળું રૂટિન": the last word only means "the one that is".
_TRAILING = re.compile(r"(?:(?<=\S)|\s+)(?:वाला|वाली|वाले|વાળું|વાળો|વાળી|વાળા)$|\s+(?:wala|wali|wale|vala|vali|vale|valu|valo)$", re.I)


def tidy(name: str) -> str:
    """Drop words that surround a name without being part of it."""
    name = name.strip(" \"'")
    while (shorter := _TRAILING.sub("", _LEADING.sub("", name))) != name:
        name = shorter
    return name


# "word wali window", "ક્રોમની વિન્ડો": the window is meant by its program.
_WINDOW_WORDS = re.compile(r"\s*(?:वाली|વાળી|wali|wadi|vali|की|ની|ki|ni)?\s+(?:विंडो|विन्डो|વિન્ડો|window)$", re.I)


def _is_all_verb(name: str) -> bool:
    from .parser import is_all_verb

    return is_all_verb(name)


def _holds_a_verb(name: str) -> bool:
    """True when what should be a name contains an instruction or a statement, so
    that more than the name was caught: "desktop batav recycle bin"."""
    from .parser import holds_a_verb

    return holds_a_verb(name, True)


# Gujarati writes "of", "in" and "to" as part of the word: વાઇફાઇનું, ડાઉનલોડ્સમાં.
_CASE_ENDING = re.compile(r"(?<=..)(?:નું|નો|ની|ના|નાં|ને|માં|પર|થી|એ)$|(?<=[a-z]{3})(?:nu|ni|no|na|ne|ma)$")


def _known(find: Callable[[str], Any], name: str) -> Any:
    """Look a name up, and if nobody has heard of it, once more without its ending."""
    return find(name) or (find(shorter) if (shorter := _CASE_ENDING.sub("", name)) != name else None)


# "After closing everything" is a condition. A name that seems to contain one is a misreading.
_NOT_IN_NAMES = {"after", "before", "if", "when", "until", "unless", "अगर", "यदि", "जब", "જો", "જ્યારે", "agar"}


def convert(kind: str, tokens: Sequence[Token], source: str, language: str) -> Any:
    """Read the words of a {slot:kind}. None means they do not fit."""
    raw = source[tokens[0].start:tokens[-1].end]
    if kind == "text":
        return None if tokens[0].is_break else raw
    if kind == "sum":  # "12,500 + 300": here a comma belongs to a number
        return amounts.read_sum(raw, language) if len(tokens) <= 16 else None
    if any(t.is_break for t in tokens):
        return None
    if kind == "number":
        return parse_number(tokens, language)
    if kind == "duration":
        return amounts.read_duration(tokens, language)
    if kind == "clock":
        return amounts.read_clock(tokens, language)
    if kind in ("who", "one"):
        return _person(tokens, raw) if len(tokens) <= (1 if kind == "one" else 4) else None
    if kind == "tongue":
        return _TONGUES.get(normalize(raw))
    if kind == "filename":
        name = tidy(raw)
        return name if names.is_file_name(name) and len(tokens) <= 8 else None
    if kind == "ordinal":
        return parse_ordinal(tokens[0]) if len(tokens) == 1 else None
    if kind == "keys":
        return names.parse_keys(tokens)
    if kind == "howverb":
        return raw if _asks_how(tokens) else None
    if len(tokens) > 8 or any(t.text in _NOT_IN_NAMES for t in tokens) or all(t.text in _SMALL and t.text not in _POINTING for t in tokens):
        return None
    if kind == "title":  # a name being given, so every word of it counts
        return raw.strip(" \"'") or None
    name = tidy(raw)
    if len(tokens) <= 3 and _is_all_verb(raw) and not translations(name):
        return None  # "खोल के" sounds like "calc". But "भेजो" can be the name of a button
    if kind == "name":
        return name or None
    if kind == "folder":
        return _known(names.find_folder, name)
    if kind == "site":
        return _known(names.find_search_site, name)
    if kind == "page":
        return _known(names.find_settings_page, name)
    if kind == "known":
        return name if is_known(name) else None
    if kind == "field":
        return name if normalize(name) in _FIELDS else None
    if kind == "language":
        return _LANGUAGES.get(normalize(name))
    raise ValueError(f"unknown slot kind {kind}")


_NOT_IN_PEOPLE = {"i", "i'm", "i'll", "we", "you", "he", "she", "it", "am", "is", "are", "have", "has", "will", "was", "that", "saying", "to", "and", "at", "in", "on",
                  "मैं", "हम", "कि", "હું", "અમે", "કે", "main", "hum", "hu", "ki", "message", "मैसेज", "મેસેજ", "whatsapp"}


def _person(tokens: Sequence[Token], raw: str) -> str | None:
    """Somebody to write to: "my brother", "राहुल भाई"."""
    name = tidy(raw)
    if any(t.text in _NOT_IN_PEOPLE for t in tokens):
        return None  # "mummy i have reached" is a name and the beginning of what to write
    if not name or is_known(name) or _holds_a_verb(raw) or _is_all_verb(raw) or all(t.text in _SMALL or t.text in _POINTING for t in tokens):
        return None
    return name


# Languages that Google Translate knows, by what people here call them.
_TONGUES = {word: code for code, words in {
    "en": "english angrezi अंग्रेजी अंग्रेज़ी इंग्लिश અંગ્રેજી ઇંગ્લિશ", "hi": "hindi हिंदी हिन्दी હિન્દી હિંદી", "gu": "gujarati गुजराती ગુજરાતી",
    "mr": "marathi मराठी મરાઠી", "sa": "sanskrit संस्कृत સંસ્કૃત", "pa": "punjabi पंजाबी પંજાબી", "bn": "bengali बंगाली બંગાળી", "ta": "tamil तमिल તમિલ",
    "te": "telugu तेलुगु તેલુગુ", "ur": "urdu उर्दू ઉર્દૂ", "fr": "french फ्रेंच ફ્રેન્ચ", "de": "german जर्मन જર્મન", "es": "spanish स्पेनिश સ્પેનિશ",
    "ja": "japanese जापानी જાપાની", "ar": "arabic अरबी અરબી"}.items() for word in words.split()}


def _asks_how(tokens: Sequence[Token]) -> bool:
    """Tell "screenshot kaise lete hain" from the greeting "kaise ho" and from an
    order that merely contains the word, such as "kaise ho likho"."""
    first, last = tokens[0].roman, tokens[-1].roman
    if len(tokens) > 4 or first in ("ho", "he", "hen", "co", "ce"):
        return False
    return last == "ho" or not last.endswith("o") or last.endswith("vo")


_LANGUAGES = {word: code for code, words in {
    "en": "english angrezi अंग्रेजी इंग्लिश अंग्रेज़ी અંગ્રેજી ઇંગ્લિશ inglish",
    "hi": "hindi हिंदी हिन्दी હિન્દી હિંદી",
    "gu": "gujarati गुजराती ગુજરાતી gujrati",
}.items() for word in words.split()}


# Boxes that forms commonly have, which people name without saying "box".
_FIELDS = {normalize(f) for f in ["to", " cc", " bcc", " subject", " username", " user name", " user id", " name", " first name", " last name", " full name", " password", " email", " email id", " phone", " phone number", " mobile", " mobile number", " address", " city", " pin code", " pincode", " message", " search", " search bar", " amount", " date", " otp", " comment", " address bar", " url bar", " नाम", " यूज़रनेम", " यूजरनेम", " पासवर्ड", " ईमेल", " फोन नंबर", " मोबाइल नंबर", " पता", " विषय", " संदेश", " सर्च", " શોધ", " નામ", " યુઝરનેમ", " પાસવર્ડ", " ઈમેલ", " ઇમેઇલ", " ફોન નંબર", " મોબાઇલ નંબર", " સરનામું", " વિષય", " સંદેશ", " સર્ચ", " પિનકોડ", " पिनकोड"]}


def _several(name: str) -> list[str] | None:
    """Split "chrome and notepad" into two names.

    Gives up unless every part is something Ishara knows, because "notepad and
    write a letter" is not two names.
    """
    name = re.sub(r"\s+(?:both|दोनों|બેય|બંને|બન્ને|dono|bey|banne)$", "", name, flags=re.I)
    parts = [tidy(p) for p in re.split(r"\s+(?:and|aur|और|અને|ane|ને|ne)\s+", name)]
    if len(parts) > 1 and not all(p and is_known(p) for p in parts):
        return None
    return parts


def is_known(name: str) -> bool:
    return bool(names.find_app(name) or names.find_site(name) or names.find_folder(name) or names.web_address(name))


# --- Opening things -----------------------------------------------------------------------
topic("open")


def open_target(name: str) -> Action:
    """Decide what "open X" means when the name alone makes it clear."""
    plain = _APP_WORDS.sub("", name)
    if address := names.web_address(name):
        return Action("open_url", {"url": address})
    if names.is_file_name(name):
        return Action("open_file", {"name": name})
    if app := names.find_app(plain):
        if app == "settings":
            return Action("open_settings", {"page": "home"})
        return Action("open_app", {"name": app})
    if folder := names.find_folder(name):
        return Action("open_folder", {"name": folder})
    if site := names.find_site(name):
        return Action("open_url", {"url": names.SITES[site][0]})
    if plain != name:
        return Action("open_app", {"name": plain})
    return Action("open", {"name": name})


@rule("{x:known} (<folder>|<website>) (<ko>) <look>", examples=["downloads folder dikhao", "डाउनलोड्स फोल्डर दिखाओ", "ડાઉનલોડ્સ ફોલ્ડર બતાવો"], priority=0)
def show_known(x: str) -> list[Action] | None:
    return None if names.find_folder(x) == "desktop" else [open_target(x)]  # that means: minimize everything


@rule("<open> {x}", "{x} (<ka>) (<ko>) <open>", "<goto> {x}",
      examples=["open notepad", "क्रोम खोलो", "કેલ્ક્યુલેટર ખોલો", "whatsapp kholo", "open youtube"])
def open_something(x: str) -> list[Action] | None:
    if (parts := _several(x)) is None:
        return None
    return [open_target(name) for name in parts]


@rule("<new> <tab> <on> {x} (<ko>) <open>", "<open> {x} <on> (<a>) <new> <tab>",
      examples=["open wikipedia in a new tab", "नए टैब में यूट्यूब खोलो", "નવા ટેબમાં વિકિપીડિયા ખોલો"], priority=3)
def open_in_new_tab(x: str) -> list[Action]:
    return [open_target(x)]  # a browser opens every address in a new tab


@rule("<use> {x:known}", "{x:known} (<on>) <use>", "{x:known}", "{x:known} (<ko>) [<takeout>|<bring>]", "[<takeout>|<bring>] {x:known}", "{x:known} (<ko>) (<on>) <play>", examples=["i want to use excel", "मुझे वर्ड में काम करना है", "મારે એક્સેલમાં કામ કરવું છે"], priority=-1)
def use_known(x: str) -> list[Action]:
    return [open_target(x)]


@rule("<open> (the) {x} <website>", "<open> (the) <website> (of|for) {x}", "{x} (<ka>) <website> (<ko>|<on>) (<open>|<look>|<go>|<switch>)", "<goto> (the) {x} <website>",
      examples=["open the amazon website", "फ्लिपकार्ट की वेबसाइट खोलो", "ફ્લિપકાર્ટની વેબસાઇટ ખોલો"], priority=2)
def open_website(x: str) -> list[Action]:
    if site := names.find_site(x):
        return [Action("open_url", {"url": names.SITES[site][0]})]
    if address := names.web_address(x):
        return [Action("open_url", {"url": address})]
    # Guessing an address could lead to a fake copy of a bank or office. Search instead.
    return [Action("web_search", {"query": f"{x} official website"})]


@rule("<open> (the) {x} [menu|मेनू|मेन्यू|મેનુ|મેનૂ]", "{x} [menu|मेनू|मेन्यू|મેનુ|મેનૂ] (<ko>) <open>",
      examples=["open the file menu", "फाइल मेनू खोलो", "ફાઇલ મેનુ ખોલો"], priority=3)
def open_menu(x: str) -> list[Action]:
    return [Action("click", {"target": f"{x} menu"})]


@rule("<open> {page:page} <settings>", "<goto> {page:page} <settings>", "{page:page} (<ka>) (<change>) <settings> (<on>|<ko>) (<open>|<go>|<switch>|<look>|<scroll>)",
      "<settings> (<on>) {page:page} <open>", "<enable> {page:page}", "{page:page} (<ko>) <enable>",
      "<disable> {page:page}", "{page:page} (<ko>) <disable>", "turn {page:page} [on|off]", "connect (to) (the) {page:page}", "check (for) {page:page}",
      "{page:page} (connect|कनेक्ट|કનેક્ટ) <notworking> (<settings>) (<open>)", "(the) {page:page} <notworking>", "{page:page} (<ko>) <use>",
      examples=["open wifi settings", "ब्लूटूथ सेटिंग खोलो", "વાઇફાઇ સેટિંગ ખોલો", "turn on bluetooth"], priority=2)
def open_settings_page(page: str) -> list[Action]:
    return [Action("open_settings", {"page": page})]


@rule("{x} (<ka>) [pdf|पीडीएफ|પીડીએફ|ppt|sheet|शीट|શીટ] <open>", "<open> (the) {x} [pdf|ppt|sheet]", "<open> (<a>) <file> (<named>) {x}", "<open> {x} <file>", "(<page> <from>) {x} (<named>) (<ka>) <file> (<ko>) <open>",
      "<file> {x} <open>", examples=["open the file resume", "रिज्यूमे फाइल खोलो", "બાયોડેટા ફાઇલ ખોલો"], priority=2)
def open_file(x: str) -> list[Action]:
    return [Action("open_file", {"name": x})]


@rule("<open> {x} <folder>", "<open> (<a>) <folder> (<named>) {x}", "{x} (<named>) (<ka>) <folder> (<ko>) [<open>|<look>]",
      examples=["open the college folder", "कॉलेज फोल्डर खोलो", "કૉલેજ ફોલ્ડર ખોલો", "downloads folder kholo"], priority=2)
def open_folder(x: str) -> list[Action]:
    return [Action("open_folder", {"name": names.find_folder(x) or names.find_folder(f"{x} folder") or x})]


# --- Windows ---------------------------------------------------------------------------------
topic("windows")


@rule("<close> {x}", "{x} (<ko>) <close>", examples=["close notepad", "क्रोम बंद करो", "નોટપેડ બંધ કરો"])
def close_named(x: str) -> list[Action] | None:
    if (parts := _several(x)) is None:
        return None
    return [Action("close_window", {"name": names.find_app(_APP_WORDS.sub("", n)) or n}) for n in parts]


@rule("<close> (<window>)", "<window> (<ko>) <close>", "[विंडो|विन्डो|વિન્ડો|window|यह विंडो|ये विंडो|આ વિન્ડો|this window|ye window|aa window] (<ko>) <delete>",
      examples=["close this window", "यह विंडो बंद करो", "આ વિન્ડો બંધ કરો"], priority=2)
def close_current() -> list[Action]:
    return [Action("close_window")]


@rule("<close> <everything>", "<everything> (<ko>) <close>", examples=["close all windows", "सब बंद करो", "બધું બંધ કરો"], priority=4)
def close_everything() -> list[Action]:
    return [Action("close_window", {"name": "all"})]


@rule("<switch> {x}", "(go) back to {x}", "{x} <switch>", "{x} <on> <go>", "{x:known} <go>", "[bring|get] {x} <front>", "{x} (<ko>) <front> <bring>",
      examples=["switch to chrome", "क्रोम पर जाओ", "ક્રોમ પર જાઓ"], priority=-1)
def switch_window(x: str) -> list[Action] | None:
    x = _WINDOW_WORDS.sub("", x) or x
    app = names.find_app(_APP_WORDS.sub("", x))
    if not app and (len(x.split()) > 3 or normalize(x) in _SMALL or _holds_a_verb(x)):
        return None  # "let's talk later" is not a window
    if names.web_address(x) or names.find_folder(x) or (not app and names.find_site(x)):
        return [open_target(x)]
    return [Action("switch_to", {"name": app or x})]


@rule("<minimize> (<window>)", "<window> (<ko>) <minimize> (<down>)", "make <window> small",
      examples=["minimize this window", "विंडो छोटी करो", "વિન્ડો નાની કરો"], priority=2)
def minimize() -> list[Action]:
    return [Action("window_state", {"state": "minimize"})]


@rule("<minimize> {x}", "{x} (<ko>) <minimize>", examples=["minimize chrome", "क्रोम मिनिमाइज करो", "ક્રોમ નાનું કરો"])
def minimize_named(x: str) -> list[Action]:
    return [Action("window_state", {"state": "minimize", "name": names.find_app(x) or x})]


@rule("<maximize> (<window>)", "<window> (<ko>) <maximize>", "make (<window>) [full screen|bigger|fullscreen|big]",
      "[full screen|fullscreen|फुल स्क्रीन|ફુલ સ્ક્રીન] (<do>)",
      examples=["maximize", "विंडो बड़ी करो", "વિન્ડો મોટી કરો"], priority=2)
def maximize() -> list[Action]:
    return [Action("window_state", {"state": "maximize"})]


@rule("<maximize> {x}", "{x} (<ko>) <maximize>", examples=["maximize notepad", "नोटपैड बड़ा करो", "નોટપેડ મોટું કરો"])
def maximize_named(x: str) -> list[Action]:
    return [Action("window_state", {"state": "maximize", "name": names.find_app(x) or x})]


@rule("<restore> (<window>)", "<window> (<ko>) <restore>", "make <window> (back) (to) <restore>", examples=["restore window", "विंडो नॉर्मल करो", "વિન્ડો નોર્મલ કરો"], priority=2)
def restore() -> list[Action]:
    return [Action("window_state", {"state": "restore"})]


def _half(side: str, name: str | None) -> list[Action]:
    return [Action("window_state", {"state": side, **({"name": names.find_app(name) or name} if name else {})})]


@rule("<arrange> (<window>) (<on>|<to>) <left> (of) (the) (<screen>)", "<window> (<ko>) (<screen> (<ka>)) <left> (<arrange>|<go>)", "<left> <arrange>", "left snap",
      "<arrange> {x} (<on>|<to>) <left> (of) (the) (<screen>)", "{x} (<ko>) (<screen> (<ka>)) <left> <arrange>",
      examples=["snap left", "put word on the left side", "विंडो बाईं तरफ करो", "વિન્ડો ડાબી બાજુ કરો"], priority=3)
def snap_left(x: str = "") -> list[Action]:
    return _half("left", x)


@rule("<arrange> (<window>) (<on>|<to>) <right> (of) (the) (<screen>)", "<window> (<ko>) (<screen> (<ka>)) <right> (<arrange>|<go>)", "<right> <arrange>", "right snap",
      "<arrange> {x} (<on>|<to>) <right> (of) (the) (<screen>)", "{x} (<ko>) (<screen> (<ka>)) <right> <arrange>",
      examples=["snap right", "क्रोम दाईं तरफ रखो", "વિન્ડો જમણી બાજુ કરો"], priority=3)
def snap_right(x: str = "") -> list[Action]:
    return _half("right", x)


@rule("(<arrange>) {x} (<ko>) (<on>|<to>) <left> (of) (the) (<screen>) (<arrange>) (<comma>) (<and>) (<arrange>) {y} (<ko>) (<on>|<to>) <right> (of) (the) (<screen>) (<arrange>)",
      examples=["put word on the left and chrome on the right", "वर्ड बाईं तरफ और क्रोम दाईं तरफ रखो", "નોટપેડ ડાબી બાજુ અને ક્રોમ જમણી બાજુ ગોઠવો"], priority=4)
def side_by_side(x: str, y: str, swapped: bool = False) -> list[Action]:
    this = {normalize(w) for w in ("window", "this window", "is window", "इस विंडो", "यह विंडो", "विंडो", "આ વિન્ડો", "વિન્ડો", "this", "ise", "इसे")}
    left, right = _half("left", None if normalize(x) in this else x), _half("right", None if normalize(y) in this else y)
    return [*right, *left] if swapped else [*left, *right]


@rule("(<arrange>) {y} (<ko>) (<on>|<to>) <right> (of) (the) (<screen>) (<arrange>) (<comma>) (<and>) (<arrange>) {x} (<ko>) (<on>|<to>) <left> (of) (the) (<screen>) (<arrange>)",
      examples=["chrome on the right and word on the left", "क्रोम दाईं तरफ और वर्ड बाईं तरफ रखो", "ક્રોમ જમણી બાજુ અને નોટપેડ ડાબી બાજુ ગોઠવો"], priority=4)
def side_by_side_swapped(x: str, y: str) -> list[Action]:
    return side_by_side(x, y, swapped=True)


@rule("<look> (me) <desktop>", "<goto> <desktop>", "<switch> <desktop>", "<desktop> [<look>|<switch>|<open>]",
      "<desktop> (<on>) <go>", "<desktop>", "<minimize> <everything>", "<everything> (<ko>) <minimize>",
      examples=["show desktop", "minimize all windows", "डेस्कटॉप दिखाओ", "ડેસ્કટોપ બતાવો"], priority=4)
def show_desktop() -> list[Action]:
    return [Action("show_desktop")]


@rule("(<switch>|<goto>) (the) [<next>|<previous>|other|last] window", "[<next>|<previous>|दूसरी|બીજી] <window> (<on>) (<back>) (<go>|<open>|<switch>)",
      "(<goto>|<switch>|<go>) (<back>) (to) (the) [<previous>|last|other] window", "(<go>) back to (the) window (that) i was (using|on|in) (before)",
      "[पीछे वाली|पिछली वाली|પાછળની|પાછળવાળી|peeche wali] <window> (<on>|<ko>) (<back>) (<go>|<open>|<switch>|<scroll>)", "(इससे|આની) [पहले|પહેલાં|પહેલા|pehle] (जो|જે|jo) (खुला|ખુલ્લું|khula) (था|હતું|tha|hatu) (उसपे|उस पर|उसमें|એમાં|તેમાં|uspe|ema) (<back>) (<go>|<switch>|<scroll>)", "switch [windows|window|apps|app]", "alt tab", examples=["switch window", "previous window", "दूसरी विंडो पर जाओ", "બીજી વિન્ડો પર જાઓ"], priority=3)
def next_window() -> list[Action]:
    return [Action("next_window")]


# --- Browser tabs and pages --------------------------------------------------------------------
topic("browser")


@rule("[બીજી|બીજો|બીજું|biji|bijo] <tab> <open>", "<open> (<a>) <new> <tab>", "<open> <tab>", "<make> (<a>) <new> <tab>", "(<a>) <new> <tab> (<open>|<make>)", "<tab> <open>",
      examples=["open a new tab", "नया टैब खोलो", "નવું ટેબ ખોલો"], priority=3)
def new_tab() -> list[Action]:
    return [Action("press_keys", {"keys": "ctrl+t"})]


@rule("[<close>|<delete>] (<a>) <tab>", "<tab> (<ko>) [<close>|<delete>]", examples=["close this tab", "टैब बंद करो", "ટેબ બંધ કરો"], priority=3)
def close_tab() -> list[Action]:
    return [Action("press_keys", {"keys": "ctrl+w"})]


@rule("(<switch>|<goto>|<go>) (to) (the) <next> <tab>", "<next> <tab> (<on>) (<go>|<open>|<switch>)",
      examples=["next tab", "अगला टैब", "પછીનું ટેબ"], priority=3)
def next_tab() -> list[Action]:
    return [Action("press_keys", {"keys": "ctrl+tab"})]


@rule("(<switch>|<goto>|<go>) (to) (the) <previous> <tab>", "<previous> <tab> (<on>) (<go>|<open>|<switch>)",
      examples=["previous tab", "पिछला टैब", "પાછલું ટેબ"], priority=3)
def previous_tab() -> list[Action]:
    return [Action("press_keys", {"keys": "ctrl+shift+tab"})]


@rule("(गलती से|ભૂલથી|galti se|bhulthi) <tab> (बंद हो गया|બંધ થઈ ગયો|બંધ થઈ ગયું|band ho gaya|bandh thai gayo) (वापस|પાછો|પાછું|wapas|pacho) (<open>|<bring>|<do>)", "[बंद किया हुआ|बंद हुआ|બંધ કરેલો|બંધ થયેલો] <tab> (<back>) <open>", "reopen (<a>) (closed|last) <tab>", "<open> (the) closed <tab>", examples=["reopen closed tab", "बंद हुआ टैब वापस खोलो", "ભૂલથી ટેબ બંધ થઈ ગયું પાછું ખોલો"], priority=4)
def reopen_tab() -> list[Action]:
    return [Action("press_keys", {"keys": "ctrl+shift+t"})]


@rule("<open> (<a>) <new> window", "(<a>) <new> <window> (<open>)", examples=["new window", "नई विंडो खोलो", "નવી વિન્ડો ખોલો"], priority=3)
def new_window() -> list[Action]:
    return [Action("press_keys", {"keys": "ctrl+n"})]


@rule("<go> <back>", "<back> (<go>)", "(<go>|<goto>|<open>) (<back>) (to) (the) <previous> [page|पेज|પેજ] (<on>) (<go>|<open>|<switch>)", examples=["go back", "पीछे जाओ", "પાછા જાઓ"], priority=3)
def go_back() -> list[Action]:
    return [Action("press_keys", {"keys": "alt+left"})]


@rule("<go> <forward>", "<forward> (<go>)", examples=["go forward", "आगे जाओ", "આગળ જાઓ"], priority=3)
def go_forward() -> list[Action]:
    return [Action("press_keys", {"keys": "alt+right"})]


@rule("(<page>) (<ko>) [refresh|रिफ्रेश|રિફ્રેશ|reload|रीलोड] <do>", "[refresh|reload] (<a>) (page|tab|website|site) (again)", "(page|पेज|પેજ) (<ko>) [refresh|reload|रिफ्रेश|रीफ्रेश|रीलोड|રિફ્રેશ] (<do>)",
      examples=["refresh the page", "रिफ्रेश करो", "રિફ્રેશ કરો"], priority=3)
def refresh() -> list[Action]:
    return [Action("press_keys", {"keys": "f5"})]


@rule("zoom (in) (<do>)", "(<little>) [zoom|ज़ूम|ઝૂમ] (<do>)", "zoom <more>", "make (<a>) [page|text] bigger", "[ज़ूम|ઝૂમ] [इन|ઇન|ઈન] (<do>)",
      examples=["zoom in", "ज़ूम इन करो", "ઝૂમ ઇન કરો"], priority=3)
def zoom_in() -> list[Action]:
    return [Action("press_keys", {"keys": "ctrl+=", "count": 2})]


@rule("zoom out (<do>)", "zoom <less>", "make (<a>) [page|text] smaller", "[ज़ूम|ઝૂમ] [आउट|આઉટ] (<do>)",
      examples=["zoom out", "ज़ूम आउट करो", "ઝૂમ આઉટ કરો"], priority=3)
def zoom_out() -> list[Action]:
    return [Action("press_keys", {"keys": "ctrl+-", "count": 2})]


@rule("[reset|normal] zoom", "zoom [reset|normal] (<do>)", examples=["reset zoom", "ज़ूम नॉर्मल करो", "ઝૂમ નોર્મલ કરો"], priority=3)
def zoom_reset() -> list[Action]:
    return [Action("press_keys", {"keys": "ctrl+0"})]


@rule("[find|search] (for) {q:text} [on|in] [this|the] [page|document|file]", "[इस|this|is|આ] [page|पेज|document|પેજ|ડોક્યુમેન્ટ] (<on>) {q:text} <search>",
      examples=["find invoice on this page", "इस पेज में नाम ढूंढो", "આ પેજમાં નામ શોધો"], priority=3)
def find_in_page(q: str) -> list[Action]:
    return [Action("press_keys", {"keys": "ctrl+f"}), Action("type_text", {"text": tidy_query(q)})]


# --- Searching ------------------------------------------------------------------------------------
topic("search")


def tidy_query(query: str) -> str:
    query = re.sub(r"^(?:for|about|ke baare me|के बारे में|koi|कोई|કોઈ|some|any|mujhe|मुझे|મને|મારે|मेरे लिए)\s+(?:(?:अच्छा|achha|acha|good|સારું|સારો) (?:सा |sa |ek )?)?", "",
                   query.strip(), flags=re.I)
    query = re.sub(r"\s+(?:ko|को|ને|के बारे में|ke bare me|ke baare mein|વિશે|vishe|के लिए|ke liye|માટે|ka|ke|ki|का|के|की)$", "", query, flags=re.I)
    query = query.strip(" \"',")
    return "" if normalize(query) in _SMALL else query


_POINTING = {"it", "this", "that", "them", "ये", "यह", "वो", "આ", "એ", "ye", "wo", "aa", "e"}
_SMALL = {"", "दो", "दे", "દો", "દે", "do", "de", "दीजिए", "ने", "ना", "ને", "ના", "ne", "na", "जी", "હા", "और", "फिर", "અને", "પછી", "and", "then", "aur", "phir", "ane", "करो", "karo", "કરો", "ये", "यह", "આ", "वो", "के", "ke", "भी", "पण", "अच्छा", "ठीक", "पर", "में", "है", "हैं", "को", "का", "की", "पे", "પર", "માં", "છે", "નું", "ની", "નો", "it", "this", "that", "me", "for", "on", "in", "the", "box", "bar", "par", "pe", "hai", "che"}


@rule("<search> {q:text}", "{q:text} <search>", "<search> (the) [web|internet|net|online] (for|about) {q:text}",
      "[internet|online|web|net|इंटरनेट|ઇન્ટરનેટ] (<on>) {q:text} <search>",
      examples=["search for cricket score", "मौसम सर्च करो", "હવામાન શોધો"])
def search_web(q: str) -> list[Action] | None:
    if re.match(r"(?:in|from|on) this |(?:इस|આ|is|aa)\s+\S+(?:\s*(?:में|માં|me|ma|से|થી))\s", q.strip(), re.I):
        return None  # it is about what is on the screen, not about the web
    return [Action("web_search", {"query": query})] if (query := tidy_query(q)) else None


@rule("<search> {q:text} [<on>|from] {site:site}", "<search> {site:site} (for|about) {q:text}",
      "{site:site} (<on>) {q:text} [<search>|<look>|<play>]", "{site:site} <on> {q:text} <open>", "{q:text} {site:site} (<on>) [<search>|<look>|<play>]",
      "[<open>|<goto>] {site:site} (<and>|<then>) [<search>|<play>] {q:text}", "[<play>|<look>] {q:text} <on> {site:site}",
      "{site:site} (<on>) (<ko>) [<search>|<look>] {q:text}", "{q:text} <search> {site:site} (<on>)", "<on> {site:site} [<search>|<play>|<look>] {q:text}",
      examples=["search for lofi music on youtube", "यूट्यूब पर अरिजीत सिंह के गाने चलाओ", "ગૂગલ પર હવામાન શોધો",
                "youtube par cricket highlights search karo"], priority=3)
def search_site(q: str, site: str) -> list[Action] | None:
    params = {"query": tidy_query(q)}
    if not params["query"]:
        return None
    if site != "google":
        params["site"] = site
    return [Action("web_search", params)]


@rule("<play> {q:text} (<song>)", "{q:text} <song> <play>", "<play> <song> {q:text}", "{q:text} <play>", "{q:text} [મૂકો|મૂક|મૂકી દો|muko]",
      examples=["play tum hi ho", "केसरिया गाना चलाओ", "ગરબા વગાડો", "कोई गरबा चला दो"], priority=-1)
def play_song(q: str) -> list[Action] | None:
    query = tidy_query(q)
    if not query or needs_writing(f"a {query}"):
        return None  # "tell me a joke" is for the AI
    if is_known(query):
        return [open_target(query)]  # "chrome chalao" runs Chrome
    return [Action("web_search", {"query": query, "site": "youtube"})]


@rule("[directions|route|way|the way|rasta|navigate] to {q:text}", "<look> (me) (the) [directions|route|way] to {q:text}",
      "{q:text} [का रास्ता|तक का रास्ता|जाने का रास्ता|નો રસ્તો|સુધીનો રસ્તો|જવાનો રસ્તો|ka rasta|jane ka rasta|no rasto|javano rasto] (<look>|<search>)",
      examples=["show me the way to the railway station", "अहमदाबाद स्टेशन का रास्ता दिखाओ", "સાબરમતી આશ્રમનો રસ્તો બતાવો"], priority=3)
def directions(q: str) -> list[Action]:
    return [Action("web_search", {"query": tidy_query(q), "site": "maps"})]


_PICTURES = "[pictures|photos|images|picture|photo|image|तस्वीर|तस्वीरें|फोटो|फोटोज|ફોટા|ફોટો|ફોટોઝ|ચિત્રો|tasveer|foto|photu]"


@rule(f"<look> (me) (some) {_PICTURES} of {{q:text}}", f"{{q:text}} (<ka>) {_PICTURES} [<look>|<search>]", f"<search> {_PICTURES} of {{q:text}}",
      examples=["show me pictures of the taj mahal", "ताजमहल की फोटो दिखाओ", "ગીરના સિંહના ફોટા બતાવો"], priority=2)
def search_pictures(q: str) -> list[Action]:
    return [Action("web_search", {"query": tidy_query(q), "site": "images"})]


# --- Clicking ----------------------------------------------------------------------------------------
topic("click")


def _click(x: str, **extra: Any) -> list[Action]:
    return [Action("click", {"target": x, **extra})]


@rule("[जहां|जहाँ|જ્યાં|jahan|jya] {x} [लिखा है|લખ્યું છે|likha hai|lakhyu che] (वहां|वहाँ|ત્યાં|wahan|tya) <click>", "click where it says {x}", "<click> {x}", "{x} (<on>) (<ko>) <click>", "{x} (<ka>) <button> (<on>) (<ko>) <click>", "<click> (the) {x} <button>",
      examples=["click save", "सेव बटन दबाओ", "સેવ બટન દબાવો", "file menu par click karo", "press the ok button"],
      after_text=True)
def click(x: str) -> list[Action]:
    return _click(x)


@rule("[<click>|<open>] (<a>) {n:ordinal} {x}", "{n:ordinal} {x} (<on>) (<ko>) [<click>|<open>|<play>]",
      examples=["click the second link", "दूसरा लिंक खोलो", "પહેલી લિંક ખોલો"], priority=3)
def click_nth(x: str, n: int) -> list[Action] | None:
    if is_known(x) or is_known(re.sub(r"\s+(?:folder|फोल्डर|ફોલ્ડર|app|ऐप|એપ)$", "", x)):
        return None  # "पहले डाउनलोड खोलो" is "first open Downloads"
    return _click(x, ordinal=n)


@rule("<click> (at|on) (the) (point|position|spot) {a:number} (,|and|by) {b:number}", examples=["click at 640 360"], priority=5)
def click_point(a: int, b: int) -> list[Action]:
    return [Action("click_at", {"x": a, "y": b})]


@rule("<double> (<a>) {n:ordinal} {x}", "{n:ordinal} {x} (<on>) (<ko>) <double>", examples=["double click the third photo", "तीसरी फोटो पर डबल क्लिक करो", "ત્રીજા ફોટા પર ડબલ ક્લિક કરો"], priority=4)
def double_click_nth(x: str, n: int) -> list[Action]:
    return _click(x, count=2, ordinal=n)


@rule("<double> {x}", "{x} (<on>) (<ko>) <double>",
      examples=["double click recycle bin", "फाइल पर डबल क्लिक करो", "ફાઇલ પર ડબલ ક્લિક કરો"], priority=3)
def double_click(x: str) -> list[Action]:
    return _click(x, count=2)


@rule("<rightclick> {x}", "{x} (<on>) (<ko>) <rightclick>",
      examples=["right click desktop", "फाइल पर राइट क्लिक करो", "ફાઇલ પર રાઇટ ક્લિક કરો"], priority=3)
def right_click(x: str) -> list[Action]:
    return _click(x, button="right")


@rule("(<click>) (<on>) <number> {n:number}", "<number> {n:number} (<on>) (<ko>) [<click>|<open>]", "<click> {n:number}",
      "{n:number} <number> (<on>) (<ko>) (<click>|<open>)", "{n:number} (<on>) <click>",
      examples=["number 5", "नंबर पांच दबाओ", "નંબર પાંચ દબાવો", "click 12"], priority=3)
def click_number(n: int) -> list[Action]:
    return _click(f"[{n}]")


@rule("[<look>|<enable>] (me) (<a>) <numbers> (<on> (the) [<screen>|<everything>|buttons])", "([<everything>|<screen>|बटनों|બટનો|buttons] (<button>) (<on>)) <numbers> [<look>|<enable>|<arrange>]",
      "<numbers> <on> [<everything>|<screen>]",
      examples=["show numbers", "नंबर दिखाओ", "નંબર બતાવો"], priority=4)
def show_numbers() -> list[Action]:
    return [Action("show_numbers")]


@rule("[hide|remove|<disable>] (<a>) <numbers> (<from> (the) <screen>)", "(<screen> <from>) (<a>) <numbers> [<disable>|<delete>|<close>] (<screen> <from>)",
      examples=["hide numbers", "नंबर हटाओ", "નંબર કાઢી નાખો"], priority=5)
def hide_numbers() -> list[Action]:
    return [Action("hide_numbers")]


@rule("[where is|where's|point to|point at|highlight|locate] {x}", "{x} (<ka>) (वाला|वाली|વાળું|wala) (<button>) [कहां है|कहाँ है|किधर है|कहां गया|kahan hai|kaha hai|kidhar hai|kidar hai|ક્યાં છે|ક્યાં ગયું|ક્યાં આવ્યું|ક્યાં આવેલું છે|kya che|kyan chhe|kyan che] (<tell>|<look>)",
      examples=["where is the save button", "सेव बटन कहां है", "સેવ બટન ક્યાં છે"], priority=3)
def where_is(x: str) -> list[Action]:
    return [Action("point_at", {"target": x})]


# --- Scrolling ------------------------------------------------------------------------------------------
topic("scroll")

_SCROLL_EXAMPLES = {
    "down": ["scroll down", "नीचे स्क्रोल करो", "નીચે જાઓ"], "up": ["scroll up", "ऊपर जाओ", "ઉપર સ્ક્રોલ કરો"],
    "left": ["scroll left", "बाईं तरफ स्क्रोल करो", "ડાબી બાજુ સ્ક્રોલ કરો"], "right": ["scroll right", "दाईं तरफ स्क्रोल करो", "જમણી બાજુ સ્ક્રોલ કરો"],
}


@rule("<scroll> <up> (by) {n:number} (times|lines|steps)", examples=["scroll up 5"], priority=3)
def scroll_up_by(n: int) -> list[Action]:
    return [Action("scroll", {"direction": "up", "amount": max(1, min(n, 100))})]


@rule("keep scrolling (down)", "keep going down", "<down> [जाते रहो|जाते जाओ|જતા રહો|jaate raho|jata raho]", examples=["keep scrolling down", "नीचे जाते रहो", "નીચે જતા રહો"], priority=4)
def scroll_on() -> list[Action]:
    return [Action("scroll", {"direction": "down", "amount": 25})]


@rule("<scroll> <down> (by) {n:number} (times|lines|steps)", examples=["scroll down 10"], priority=3)
def scroll_down_by(n: int) -> list[Action]:
    return [Action("scroll", {"direction": "down", "amount": max(1, min(n, 100))})]


def _add_scroll(direction: str) -> None:
    def build() -> list[Action]:
        return [Action("scroll", {"direction": direction})]

    def build_little() -> list[Action]:
        return [Action("scroll", {"direction": direction, "amount": 3})]

    build.__name__, build_little.__name__ = f"scroll_{direction}", f"scroll_{direction}_little"
    alone = (f"<{direction}>",) if direction in ("up", "down") else ()
    rule(f"<scroll> <{direction}>", f"(<page> (<ko>|<on>)) <{direction}> <scroll>", f"[और|aur|વધુ|વધારે|more|further] <{direction}> (<scroll>)",
         f"<scroll> <page> <{direction}>", f"<scroll> <{direction}> <page>", *alone,
         examples=_SCROLL_EXAMPLES[direction], priority=1)(build)
    rule(f"<scroll> (<page>) <{direction}> <little>", f"<scroll> (<page>) <little> <{direction}>", f"(<page> (<ko>|<on>)) <little> <{direction}> (<scroll>)",
         f"(<page> (<ko>|<on>)) <{direction}> <scroll> <little>",
         examples=["scroll down a little", "थोड़ा नीचे करो", "થોડું નીચે જાઓ"] if direction == "down" else [],
         priority=2)(build_little)


for _direction in ("down", "up", "left", "right"):
    _add_scroll(_direction)


@rule("[<scroll>|<goto>] <top> (of) (<page>)", "(<page> (<ko>|<on>|<ka>)) <top> (तक|સુધી|tak|sudhi) (<scroll>|<on> <scroll>)", examples=["scroll to the top", "सबसे ऊपर जाओ", "સૌથી ઉપર જાઓ"], priority=4)
def scroll_top() -> list[Action]:
    return [Action("scroll", {"direction": "top"})]


@rule("[<scroll>|<goto>] <bottom> (of) (<page>)", "(<page> (<ko>|<on>|<ka>)) <bottom> (तक|સુધી|tak|sudhi) (<scroll>|<on> <scroll>)", examples=["scroll to the bottom", "सबसे नीचे जाओ", "છેક નીચે જાઓ"], priority=4)
def scroll_bottom() -> list[Action]:
    return [Action("scroll", {"direction": "bottom"})]


# --- Typing and keys ------------------------------------------------------------------------------------------
topic("type")

_WRITING = (
    r"poem|essay|letter|email|e-mail|mail|story|paragraph|summary|article|report|speech|joke|caption|message|reply|"
    r"code|program|function|script|list|note|blog|post|application|resume|cv|song|lyrics|answer|response|wish|wishes|greeting|invitation|"
    r"कविता|निबंध|पत्र|चिट्ठी|ईमेल|कहानी|आवेदन|भाषण|चुटकुला|शायरी|लेख|जवाब|उत्तर|संदेश|अर्जी|पैराग्राफ|निमंत्रण|आमंत्रण|"
    r"કવિતા|નિબંધ|પત્ર|ચિઠ્ઠી|ઈમેલ|ઇમેઇલ|વાર્તા|અરજી|ભાષણ|જોક|લેખ|જવાબ|ઉત્તર|સંદેશ|ફકરો|નિમંત્રણ|આમંત્રણ|"
    r"kavita|nibandh|kahani|patra|shayari|varta|arji|jawab|javab|chitthi|nimantran|aamantran")
# "Two sentences", "चार लाइन": so much of a text, and not the text itself.
_SO_MUCH = (r"(?:sentences?|lines?|words?|paragraphs?|points?|वाक्य|वाक्यों|लाइन|लाइनें|लाइनों|पंक्ति|पंक्तियां|पंक्तियाँ|शब्द|शब्दों|पैराग्राफ|"
            r"વાક્ય|વાક્યો|લીટી|લીટીઓ|લાઇન|લાઇનો|પંક્તિ|પંક્તિઓ|શબ્દો|ફકરા|ફકરો|vakya|vaakya|liti|leeti|pankti|panktiyan|shabd)")
_ABOUT = r"(?:के बारे में|के विषय में|पर|ke baare mein|ke baare me|ke bare me|ke bare mein|par|pe|વિશે|વિષે|ઉપર|પર|vishe|upar)"
_COMPOSE = re.compile(
    rf"^(?:me\s+)?(?:a|an|the|some|my|ek|एक|એક|short|\d+)\s+(?:\S+\s+){{0,4}}?(?:{_WRITING})(?!\w)"
    rf"|(?:के बारे में|पर|ke baare me|ke bare me|par|વિશે|પર|vishe)\s+(?:\S+\s+){{0,4}}?(?:{_WRITING})(?!\w)"
    rf"|(?<!\w)(?:{_WRITING})\s+(?:about|on|for|to)\s"
    # "Write this paragraph shorter" is about changing something that exists.
    rf"|^(?:this|these|ye|yeh|is|aa|यह|ये|इस|આ)\s+(?:{_WRITING})(?!\w)"
    # Hindi and Gujarati end with it: "chutti ka aavedan", "boss ko email".
    rf"|(?:^|\s)(?:ka|ki|ke|ko|ek|mate|liye|nu|ni|no|का|की|के|को|एक|लिए|નું|ની|નો|ને|એક|માટે|\S+(?:નું|ની|નો|ને))\s+(?:\S+\s+){{0,2}}?(?:{_WRITING})$"
    # "two sentences about Diwali", "about my college", "दिवाली पर दो वाक्य", "पाँच लाइन गाय पर"
    rf"|^(?:\S+\s+){{1,3}}?{_SO_MUCH}\s+(?:about|on|for|describing)\s|^(?:something\s+)?about\s|^something\s"
    r"|\s(?:के लिए|के लिये|માટે|ke liye|mate|maate)\s+(?:\S+\s+){0,4}?(?:शुभकामना|शुभकामनाएं|शुभेच्छा|बधाई|શુભેચ્છા|શુભેચ્છાઓ|શુભકામના|શુભકામનાઓ|અભિનંદન|shubhkamna|shubhechha|badhai)(?!\w)"
    rf"|\s{_ABOUT}\s+(?:\S+\s+){{1,2}}?{_SO_MUCH}$|^(?:\S+\s+){{1,4}}?{_SO_MUCH}\s+(?:\S+\s+){{1,4}}?{_ABOUT}$"
    rf"|^(?:\S+\s+)?(?:[\d०-९૦-૯]+|एक|दो|तीन|चार|पांच|पाँच|छह|सात|आठ|दस|बीस|એક|બે|ત્રણ|ચાર|પાંચ|છ|સાત|આઠ|દસ|વીસ|do|teen|char|chaar|paanch|panch|be|tran|das)\s+(?!words?$|lines?$){_SO_MUCH}$"
    r"|\s(?:के बारे में|के विषय में|ke baare mein|ke baare me|ke bare me|ke bare mein|વિશે|વિષે|vishe)(?:\s+(?:कुछ|કંઈક|kuch|kuchh|kaik|kaink))?$",
    re.I)


# "usme namaste likho": the first word says where, and is not part of the text.
_WHERE = re.compile(
    r"^(?:उसमें|इसमें|उसमे|इसमे|वहां|वहाँ|यहां|यहाँ|उस में|इस में|તેમાં|એમાં|આમાં|ત્યાં|અહીં|અહિયાં|"
    r"usme|usmein|usmen|isme|ismein|wahan|vahan|yahan|yaha|tema|ema|aama|tyan|ahi|ahiya)\s+"
    r"|\s+(?:in it|into it|in there|inside it)$", re.I)


def needs_writing(text: str) -> bool:
    """True for "a poem about rain": the person wants it composed, not typed."""
    return bool(_COMPOSE.search(unicodedata.normalize("NFD", text).replace("\u093c", "") if "\u093c" in unicodedata.normalize("NFD", text) else text))


@rule("<type> {text:text}", "{text:text} <type>", "<inside> <type> {text:text}",
      examples=["type hello world", "नमस्ते दुनिया लिखो", "કેમ છો લખો", "namaste likho"], after_text=True)
def type_text(text: str) -> list[Action] | None:
    text = _WHERE.sub("", text)
    if not text or needs_writing(text) or _WHERE.match(text + " "):
        return None
    return [Action("type_text", {"text": text})]


@rule("[<type>|<fill>] {text:text} [in|into|inside|on] (the) {x} [box|field|bar|area]", "[<type>|<fill>] {text:text} [in|into|as] (the) {x:field}",
      "{x} (<ka>) <box> (<on>) {text:text} [<type>|<fill>]", "{x:field} (<on>) {text:text} [<type>|<fill>]", "<on> (the) {x} [box|field|bar] <type> {text:text}",
      examples=["type rahul in the name box", "search box me weather likho", "यूज़रनेम में admin डालो", "નામના ખાનામાં રાહુલ લખો"], priority=2, after_text=True)
def type_into(text: str, x: str) -> list[Action] | None:
    if needs_writing(text):
        return None
    return [Action("type_text", {"text": text, "target": x})]


@rule("<press> {k:keys}", "{k:keys} (key|की|કી) (<ko>) <press>", "[enter|एंटर|એન્ટર|escape] (<ko>) [<do>|दो|આપો|આપ|આપજો|aapo]", examples=["press enter", "press control s", "एंटर दबाओ", "એન્ટર દબાવો", "enter maro"],
      priority=2, after_text=True)
def press_keys(k: str = "enter") -> list[Action]:
    return [Action("press_keys", {"keys": k})]


@rule("{k:keys}", examples=["enter", "एंटर", "એન્ટર"], priority=-2, after_text=True)
def just_a_key(k: str) -> list[Action] | None:
    """ "paste, enter". Other keys are words of their own, so they need "press"."""
    return [Action("press_keys", {"keys": k})] if k in ("enter", "escape", "backspace") or "+" in k else None


@rule("<press> {k:keys} {n:number} times", "{k:keys} (<ko>) {n:number} [बार|વાર|વખત|baar|bar|var|vaar|vakhat] <press>",
      "{n:number} [बार|વાર|વખત|baar|bar|var|vaar|vakhat] {k:keys} <press>", "<press> {k:keys} [twice|once]",
      examples=["press tab 3 times", "टैब तीन बार दबाओ", "ટેબ ત્રણ વાર દબાવો"], priority=4, after_text=True)
def press_keys_times(k: str, n: int = 2) -> list[Action]:
    return [Action("press_keys", {"keys": k, "count": max(1, min(n, 50))})]


def _shortcut(name: str, keys: str, *patterns: str, examples: Sequence[str], priority: int = 3) -> None:
    def build() -> list[Action]:
        return [Action("press_keys", {"keys": keys})]

    build.__name__ = name
    rule(*patterns, examples=examples, priority=priority, after_text=True)(build)


_shortcut("save", "ctrl+s", "<save> (<a>) (<file>)", "(<a>) <file> (<ko>) <save>", examples=["save", "सेव करो", "સેવ કરો"])
_IT = "(it|this|that|here|text|selection|the text|this text|this line|this paragraph|यह पैराग्राफ|यह लाइन|આ ફકરો|આ લાઇન|aa fakro|ye line|इसे|इसको|यह|ये|આને|આ|isko|ise|यहां|यहाँ|અહીં|અહીંયા|yahan|yaha|ahi)"
_shortcut("copy", "ctrl+c", f"{_IT} <copy> {_IT}",
          examples=["copy this", "कॉपी करो", "કોપી કરો"])
_shortcut("cut", "ctrl+x", f"{_IT} <cut> {_IT}", examples=["cut", "कट करो", "કટ કરો"])
_shortcut("paste", "ctrl+v", f"{_IT} <paste> {_IT}",
          examples=["paste here", "पेस्ट करो", "પેસ્ટ કરો"])
_shortcut("select_all", "ctrl+a", "select [all|everything] (text|of it)", "<everything> (<ko>) <select>",
          examples=["select all", "सब सिलेक्ट करो", "બધું સિલેક્ટ કરો"], priority=5)
_shortcut("print_page", "ctrl+p", "print (<a>) (it|page|document|sheet|file)", "([<page>|<file>|इसका|इसकी|इस|આની|આનું|આનો|iska|aani|aanu] (<ka>)) <print> (<do>|<take>|<takeout>)",
          "<take> (<a>) <print> (of) (<a>) (it|page|document|sheet|file)", "(<a>) [sheet|शीट|શીટ|bill|बिल|બિલ|photo|फोटो|ફોટો|chitthi|चिट्ठी|ચિઠ્ઠી] (<ka>) <print> (<do>|<take>|<takeout>)",
          examples=["print this page", "प्रिंट करो", "પ્રિન્ટ કરો"])
_shortcut("new_line", "enter", "[new line|next line|new paragraph]", "[नई लाइन|નવી લાઇન|nayi line|navi line|अगली लाइन]",
          examples=["new line", "नई लाइन", "નવી લાઇન"], priority=5)
_shortcut("redo", "ctrl+y", "redo (<do>)", "[रीडू|રીડૂ|રીડુ] (<do>)", examples=["redo", "रीडू करो", "રીડૂ કરો"])
_shortcut("bold", "ctrl+b", "make [it|this] bold", "[bold|बोल्ड|બોલ્ડ] (<do>)", examples=["make it bold", "बोल्ड करो", "બોલ્ડ કરો"])
_shortcut("new_file", "ctrl+n", "new [file|document|note]", "[नई|નવી|nayi|navi] <file> (<make>|<open>)",
          examples=["new document", "नई फाइल बनाओ", "નવી ફાઇલ બનાવો"], priority=4)
_shortcut("start_menu", "win", "(<open>) (the) start menu (<open>)", "[स्टार्ट|સ્ટાર્ટ] [मेन्यू|मेनू|મેનુ|મેનૂ] (<open>)",
          examples=["open start menu", "स्टार्ट मेनू खोलो", "સ્ટાર્ટ મેનુ ખોલો"], priority=4)


@rule("<clear> (the) {x} [box|field|bar]", "{x} (<ka>) <box> (<ko>) <clear>", examples=["clear the search box", "सर्च बॉक्स खाली करो", "સર્ચ બોક્સ ખાલી કરો"], priority=4)
def clear_box(x: str) -> list[Action] | None:
    return None if x.split()[-1] in ("text", "the") else [Action("clear_text", {"target": f"{x} box"})]


@rule("<clear> (<a>) (text|box|field|all|everything|it)", "[<everything>|<written>|<box>|इसे|આને] (<ko>) <clear>",
      "(<everything>) <written> (<everything>) (<ko>) [<clear>|<delete>]", "<everything> (<ko>) [<delete>]", "[<clear>|<delete>] (<everything>) <written>", "[<clear>|<delete>] <everything>",
      examples=["clear the text", "सब साफ करो", "બધું ભૂંસી નાખો"], priority=2)
def clear_text() -> list[Action]:
    return [Action("clear_text")]


@rule("<delete>", "<delete> (it|this|that|selection|text|selected)", "[इसे|यह|આને|આ|isko|ise|ye] <delete>", "<delete> [the|this|that] [file|folder|photo|picture|mail|email|message]",
      "(इस|यह|ये|આ|is|ye|aa) [<file>|<folder>|फोटो|ફોટો|photo|मेल|મેલ|मैसेज|મેસેજ] (<ko>) <delete>",
      examples=["delete this", "इसे डिलीट करो", "આને ડિલીટ કરો"], priority=3)
def delete_selection() -> list[Action]:
    return [Action("press_keys", {"keys": "delete"})]


@rule("<send> (<a>) (message|email|mail|it)", "(<a>) [message|मैसेज|મેસેજ|इसे|આને|email|mail|मेल|મેલ] (<ko>) <send>",
      examples=["send it", "भेज दो", "મોકલી દો"], priority=2, after_text=True)
def send() -> list[Action]:
    return [Action("click", {"target": "send"})]


@rule("[<enable>|<open>|begin] (<a>) <dictation>", "<dictation> (<enable>|<open>)", "[take a note|type what i say|write what i say]",
      "(मैं|હું|main|hu) (जो|જે|jo|je) [बोलूं|बोलूँ|बोलता हूं|બોલું|bolu|bolun] (वो|वह|એ|તે|wo|e) [<type>|लिखते जाओ|लिखते रहो|લખતો જા|લખતા જાઓ|lakhto ja|likhte jao]",
      examples=["start dictation", "डिक्टेशन चालू करो", "ડિક્ટેશન ચાલુ કરો"], priority=6)
def dictation_on() -> list[Action]:
    return [Action("dictation", {"on": True})]


@rule("[लिखना|લખવાનું|likhna|lakhvanu] (<now>) [<close>|<stop>|<disable>]", "[<disable>|<stop>|<close>] (<a>) <dictation>", "<dictation> [<disable>|<stop>|<close>]",
      examples=["stop dictation", "डिक्टेशन बंद करो", "ડિક્ટેશન બંધ કરો"], priority=7)
def dictation_off() -> list[Action]:
    return [Action("dictation", {"on": False})]


# --- Sound, brightness and playback ------------------------------------------------------------------------------
topic("sound")


@rule("(<set>) <volume> (to|at|<on>) {n:number} (<percent>)", "(<computer> (<ka>)) <volume> (<ko>) {n:number} (<percent>) (<to>) <set>",
      "{n:number} (<percent>) <volume> (<set>)", "<volume> (<ko>) {n:number} (<percent>) (<on>|<to>) <set>",
      examples=["set volume to 50", "आवाज़ पचास करो", "અવાજ પચાસ કરો", "volume 30 percent"], priority=3)
def set_volume(n: int) -> list[Action]:
    return [Action("set_volume", {"level": max(0, min(100, n))})]


@rule("make it (<little>) louder", "(it's|it is) (too) [quiet|low]", "(can't|cannot) hear", "(<little>) louder", "<volume> <more> (ने|ને|ne) (<little>)", "<more> (the) <volume>", "(<computer> (<ka>)) <volume> (<ko>) (<lot>) <more>", "[turn|bring|make] (the) <volume> <more>", "[turn|make] it [louder|up]", "louder",
      examples=["increase the volume", "आवाज़ बढ़ाओ", "અવાજ વધારો", "volume up"], priority=2)
def volume_up() -> list[Action]:
    return [Action("change_volume", {"by": 15})]


@rule("make it (<little>) [quieter|softer]", "(it's|it is) (too) loud", "<less> (the) <volume>", "(<computer> (<ka>)) <volume> (<ko>) (<lot>) <less>", "[turn|bring|make] (the) <volume> <less>", "[turn|make] it [quieter|down]", "quieter",
      examples=["lower the volume", "आवाज़ कम करो", "અવાજ ઓછો કરો", "volume down"], priority=2)
def volume_down() -> list[Action]:
    return [Action("change_volume", {"by": -15})]


@rule("(<computer> (<ka>)) <volume> <little> <more>", "<little> <volume> <more>", "(turn) (the) <volume> <more> <little>", "<more> (the) <volume> <little>",
      examples=["turn the volume up a little", "आवाज़ थोड़ी बढ़ाओ", "અવાજ થોડો વધારો"], priority=4)
def volume_up_little() -> list[Action]:
    return [Action("change_volume", {"by": 5})]


@rule("(<computer> (<ka>)) <volume> <little> <less>", "<little> <volume> <less>", "(turn) (the) <volume> <less> <little>", "<less> (the) <volume> <little>",
      examples=["turn the volume down a bit", "आवाज़ थोड़ी कम करो", "અવાજ થોડો ઓછો કરો"], priority=4)
def volume_down_little() -> list[Action]:
    return [Action("change_volume", {"by": -5})]


@rule("(<set>) (the) <volume> (to) <full>", "(<computer> (<ka>)) <volume> (<ko>) <full> (<set>)", "<full> <volume> (<on>) (<set>)",
      examples=["full volume", "आवाज़ फुल करो", "અવાજ ફુલ કરો"], priority=4)
def volume_full() -> list[Action]:
    return [Action("set_volume", {"level": 100})]


@rule("(<set>) (the) <volume> (to) <half>", "(<computer> (<ka>)) <volume> (<ko>) <half> (<set>)", "<half> <volume> (<set>)",
      examples=["set volume to half", "आवाज़ आधी करो", "અવાજ અડધો કરો"], priority=5)
def volume_half() -> list[Action]:
    return [Action("set_volume", {"level": 50})]


@rule("[mute|म्यूट|મ્યૂટ|મ્યુટ|silence|silent] (it|this|that|<computer>|<volume>|<do>)", "[<disable>|<stop>] (the) <volume>", "(<computer> (<ka>)) <volume> <disable>",
      examples=["mute", "आवाज़ बंद करो", "અવાજ બંધ કરો"], priority=5)
def mute() -> list[Action]:
    return [Action("mute", {"on": True})]


@rule("[unmute|अनम्यूट|અનમ્યુટ] (it|<computer>|<volume>|<do>)", "<enable> (the) <volume>", "(<computer> (<ka>)) <volume> <enable>", "<volume> (<back>) [<bring>|<do>|<enable>] (<back>)",
      examples=["unmute", "आवाज़ चालू करो", "અવાજ ચાલુ કરો"], priority=5)
def unmute() -> list[Action]:
    return [Action("mute", {"on": False})]


@rule("(<set>) <brightness> (to|at|<on>) {n:number} (<percent>)", "<brightness> (<ko>) {n:number} (<percent>) (<on>|<to>) <set>",
      examples=["set brightness to 70", "ब्राइटनेस सत्तर करो", "બ્રાઇટનેસ સિત્તેર કરો"], priority=3)
def set_brightness(n: int) -> list[Action]:
    return [Action("set_brightness", {"level": max(0, min(100, n))})]


@rule("(it's|it is) (too) dark (bring it up|make it brighter)", "<more> (the) <brightness>", "<brightness> (<ko>) (<little>|<lot>) <more>", "[turn|make] (the) <brightness> <more>", "make (it|<screen>) (<little>) brighter", "brighter", "(<little>) <screen> (<ko>) (<little>) bright <do>",
      examples=["increase brightness", "ब्राइटनेस बढ़ाओ", "બ્રાઇટનેસ વધારો"], priority=3)
def brightness_up() -> list[Action]:
    return [Action("change_brightness", {"by": 20})]


@rule("[it's|it is|screen is] (too) bright (bring it down|make it dimmer|bring it down please)", "<less> (the) <brightness>", "<brightness> (<ko>) (<little>|<lot>) <less>", "[turn|make] (the) <brightness> <less>", "make (it|<screen>) (<little>) [dimmer|darker]", "dim <screen>", "<screen> (<ko>) (<little>) [<dim>|<less>]", "<brightness> (<ko>) <little> <less>",
      examples=["reduce brightness", "ब्राइटनेस कम करो", "બ્રાઇટનેસ ઓછી કરો"], priority=3)
def brightness_down() -> list[Action]:
    return [Action("change_brightness", {"by": -20})]


@rule("(<set>) (the) <brightness> (to) <half>", "<brightness> (<ko>) <half> (<set>)", "<half> <brightness> (<set>)",
      examples=["brightness half", "ब्राइटनेस आधी करो", "બ્રાઇટનેસ અડધી કરો"], priority=4)
def brightness_half() -> list[Action]:
    return [Action("set_brightness", {"level": 50})]


@rule("(<set>) (the) <brightness> (to) <full>", "<full> <brightness> (<set>)", "<brightness> (<ko>) <full> (<set>)",
      examples=["full brightness", "ब्राइटनेस फुल करो", "બ્રાઇટનેસ ફુલ કરો"], priority=4)
def brightness_full() -> list[Action]:
    return [Action("set_brightness", {"level": 100})]


@rule("[pause|play|resume|unpause|continue|stop] (the) <song>", "[pause|play|resume|unpause] (it|playback|this)", "[पॉज|પોઝ] (<do>)",
      "(<a>) <song> (<ko>) [<play>|<stop>|<close>|pause|पॉज|પોઝ|चालू|ચાલુ] (<do>)", "[सीरियल|સિરિયલ|फिल्म|ફિલ્મ|movie|serial|playback] (<ko>) [<stop>|<close>|pause]", "(<again>) <play>", examples=["pause", "गाना रोको", "ગીત બંધ કરો", "play music"], priority=3)
def play_pause() -> list[Action]:
    return [Action("media", {"command": "play_pause"})]


@rule("(<play>) (the) <next> <song> (<play>)", "skip (<a>) (<song>)", "[दूसरा|दूसरी|બીજું|બીજો|બીજા|બીજી|biju|bijo|dusra|dusri|कोई दूसरा|કોઈ બીજું] (<song>) <play>", "play [another|a different] <song>", "(<a>) <song> (<ko>) <change>", "(<song>) (<ko>) [next|नेक्स्ट|નેક્સ્ટ] <do>",
      examples=["next song", "अगला गाना चलाओ", "પછીનું ગીત વગાડો"], priority=5)
def next_track() -> list[Action]:
    return [Action("media", {"command": "next"})]


@rule("(<play>) (the) <previous> <song> (<again>) (<play>|<do>)", examples=["previous song", "पिछला गाना चलाओ", "પાછલું ગીત વગાડો"], priority=5)
def previous_track() -> list[Action]:
    return [Action("media", {"command": "previous"})]


# --- The computer itself -------------------------------------------------------------------------------------------------
topic("computer")


@rule("[<enable>|<set>|<switch>|<open>|use] <darkmode> (on)", "<darkmode> (<enable>|<do>)", "<disable> <lightmode>",
      examples=["turn on dark mode", "डार्क मोड चालू करो", "ડાર્ક મોડ ચાલુ કરો"], priority=4)
def dark_mode_on() -> list[Action]:
    return [Action("dark_mode", {"on": True})]


@rule("<disable> <darkmode>", "<darkmode> <disable>", "[<enable>|<set>|<switch>|use] <lightmode> (on)", "<lightmode> (<enable>|<do>)",
      examples=["turn off dark mode", "डार्क मोड बंद करो", "ડાર્ક મોડ બંધ કરો", "light mode"], priority=5)
def dark_mode_off() -> list[Action]:
    return [Action("dark_mode", {"on": False})]


@rule("<take> <screenshot>", "<take> <screenshot> (of) (this|it|screen|page)", "<screen> (<ka>) (<a>) [फोटो|ફોટો|photo|picture|तस्वीर] <take>", "(<a>|<screen> (<ka>)|<page> (<ka>)) <screenshot> (<take>|<do>|<save>)", "<save> <screenshot>",
      examples=["take a screenshot", "स्क्रीनशॉट लो", "સ્ક્રીનશોટ લો"], priority=4)
def screenshot() -> list[Action]:
    return [Action("screenshot")]


@rule("<locked> (<computer>|<screen>)", "(<computer>|<screen>) (<ko>) <locked>", "lock (<computer>|<screen>|<do>)", "[<computer>|<screen>] (<ko>) [lock|लॉक|લોક] (<do>)", "[लॉक|લોક] <do>",
      examples=["lock the computer", "कंप्यूटर लॉक करो", "કમ્પ્યુટર લૉક કરો"], priority=5)
def lock() -> list[Action]:
    return [Action("power", {"command": "lock"})]


@rule("<computer> (<ko>) [sleep|स्लीप|સ્લીપ] (<on>) (<arrange>|<move>)", "[sleep|go to sleep]", "<computer> (<ko>) (<little>|थोड़ी देर|થોડી વાર) (के लिए|માટે) <tosleep>", "put <computer> to sleep", "sleep <computer>", "<computer> (<ko>) [sleep|स्लीप|સ્લીપ] (mode|मोड|મોડ) (<on>) (<do>|<move>)", "[स्लीप|સ્લીપ] <do>",
      examples=["put the computer to sleep", "कंप्यूटर स्लीप करो", "કમ્પ્યુટર સ્લીપ કરો"], priority=5)
def sleep() -> list[Action]:
    return [Action("power", {"command": "sleep"})]


@rule("<restart> (<computer>)", "<computer> (<ko>) <restart> (<do>)", "[restart|reboot] (<computer>|<do>)", "<computer> (<ko>) [restart|reboot|रीस्टार्ट|રીસ્ટાર્ટ|रिस्टार्ट|फिर से चालू|ફરી ચાલુ|dobara chalu] (<do>)", "[रीस्टार्ट|રીસ્ટાર્ટ] <do>",
      examples=["restart the computer", "कंप्यूटर रीस्टार्ट करो", "કમ્પ્યુટર રીસ્ટાર્ટ કરો"], priority=5)
def restart() -> list[Action]:
    return [Action("power", {"command": "restart"})]


@rule("[shutdown|shut down|power off] (<computer>|<do>)", "[turn off|switch off] <computer>", "<computer> (<ko>) [shutdown|shut down|शटडाउन|શટડાઉન] (<do>)",
      "<computer> (<ko>) [<disable>|<close>]", "[शटडाउन|શટડાઉન] <do>",
      examples=["shut down the computer", "कंप्यूटर बंद करो", "કમ્પ્યુટર બંધ કરો"], priority=5)
def shutdown() -> list[Action]:
    return [Action("power", {"command": "shutdown"})]


@rule("[sign out|log out|log off|logout|sign off|लॉगआउट|લોગઆઉટ|लॉग आउट|લોગ આઉટ|साइन आउट|સાઇન આઉટ] (of|from) (<computer>) (<do>)", "[log|sign] me out (of) (<computer>)", "<computer> (<from>) [sign out|log out|logout|लॉगआउट|લોગઆઉટ|लॉग आउट|લોગ આઉટ] (<do>)", examples=["sign out", "लॉग आउट करो", "સાઇન આઉટ કરો"], priority=5)
def sign_out() -> list[Action]:
    return [Action("power", {"command": "signout"})]


# --- Questions Ishara can answer itself --------------------------------------------------------------------------------------
topic("ask")

_TIME = "[time|समय|टाइम|સમય|ટાઇમ|ટાઈમ|samay]"
_LEFT = "(है|हैं|hai|છે|che|chhe|शेष है|शेष|बची है|बाकी है|बची हुई है|bachi hai|baki hai|baaki hai|બાકી છે|બચી છે|baki che|left)"


@rule(f"{_TIME} <tell>", f"{_TIME} (भी|પણ|bhi|pan)", "[कितने बज रहे|कितने बजे रहे|kitne baj rahe|કેટલા વાગે|કેટલા વાયગા|કેટલા વાગ્યા|ketla vayga|ketla vagya] (हैं|है|છે|hain|hai|che) (<tell>)", "[कितने बज गए|कितने बज गये|કેટલા વાગી ગયા|ketla vagi gaya|kitne baj gaye] (हैं|છે)", "[what is|what's|tell me|show|check] (me) (the) (current) time (now) (please)", "what's (the) time", "what time (is it) (now)", f"(अभी|હમણાં) {_TIME} [क्या|શું|kya|kitna|कितना] (हुआ|થયો|hua|हो रहा) (है|છે|hai|che)",
      "[कितने बजे|kitne baje|कितना बजा|કેટલા વાગ્યા|ketla vagya] (हैं|है|છે|hain|hai|che)", "time",
      examples=["what time is it", "कितने बजे हैं", "કેટલા વાગ્યા છે"], priority=5)
def tell_time() -> list[Action]:
    return [Action("tell", {"what": "time"})]


@rule("[what is|what's|tell me] (the|today's) (today's) [date|day] (today|is it)", "what [day|date] is [it|today] (today)",
      "[आज|aaj|આજે|aaje] [क्या|कौन सी|कौन सा|kya|kaun si|kaun sa|કઈ|શું|kai|કયો] [तारीख|दिन|tareekh|tarikh|din|date|તારીખ|વાર|var] (है|hai|છે|che|chhe)",
      "(आज|આજે|aaj|aaje) (की|ની|ki|ni) [date|तारीख|તારીખ|tarikh] (<tell>)", "(आज|આજે|aaj|aaje) [तारीख|તારીખ|date|tarikh] [कितनी|કેટલામી|કેટલી|ketlami|kitni|क्या|શું|કઈ] (है|છે|hai|che)", "[date|तारीख|તારીખ] <tell>", "[today's|आज की|આજની|aaj ki] [date|तारीख|તારીખ|tarikh]",
      examples=["what is the date", "आज क्या तारीख है", "આજે કઈ તારીખ છે"], priority=5)
def tell_date() -> list[Action]:
    return [Action("tell", {"what": "date"})]


@rule("[what is|what's|how much|check|show|tell me] (is) (the|my) <battery> (is) (left|level|percentage|percent|status|do i have|remaining)",
      f"(<computer> (<ka>|<on>)|<on>) <battery> (कितनी|कितना|કેટલી|કેટલું|કેટલા|kitni|kitna|ketli|ketlu|ketla) (<percent>) {_LEFT} (<tell>|<look>)", f"<battery> (<percent>) (कितनी|कितना|કેટલા|કેટલી|kitna|ketla) (<percent>) {_LEFT}",
      "<battery> [level|status|percentage|left|बताओ|બતાવો|batao|કહો|check]", "is (the|my) <battery> [low|full|charging]",
      examples=["how much battery is left", "बैटरी कितनी है", "બેટરી કેટલી છે"], priority=5)
def tell_battery() -> list[Action]:
    return [Action("tell", {"what": "battery"})]


@rule("<screen> (<on>) [क्या क्या|क्या|શું શું|શું|kya kya|kya|shu] (<on>) [दिख रहा|दिखता|लिखा|દેખાય|લખ્યું|dikh raha|dekhay] (है|છે|hai|che)", "(<screen> (<on>)) (ये|यह|इसमें|यहां|આ|આમાં|અહીં|ye|aa) [क्या|શું|kya|shu|su] [आया|आ गया|लिखा|लिखा हुआ|दिख रहा|આવ્યું|લખ્યું|લખેલું|દેખાય|aaya|likha|avyu|lakhyu] (है|છે|hai|che)",
      "[what is|what's|read|describe|tell me what is|tell me what's] (on) (the|my|this) screen", "<screen> (<on>) [क्या|શું|kya|shu] (है|છે|hai|che)",
      "<screen> [पढ़ो|વાંચો|padho|vancho]", "what can i [click|press] (here)",
      examples=["what is on my screen", "स्क्रीन पर क्या है", "સ્ક્રીન પર શું છે"], priority=5)
def tell_screen() -> list[Action]:
    return [Action("tell", {"what": "screen"})]


@rule("[what|which] [window|app] is [this|open]", "[कौन सी|કઈ|konsi] [विंडो|વિન્ડો|window] (खुली|ખુલ્લી|khuli) (है|છે|hai)", "where am i",
      examples=["which window is open", "कौन सी विंडो खुली है", "કઈ વિન્ડો ખુલ્લી છે"], priority=5)
def tell_window() -> list[Action]:
    return [Action("tell", {"what": "window"})]


@rule("[clipboard|क्लिपबोर्ड|ક્લિપબોર્ડ] (<on>) [क्या|શું|kya|shu|su] (copy|कॉपी|કોપી|saved) (किया|કર્યું|हुआ) (है|છે|hai|che)",
      "[क्या|શું|kya|shu|su] [copy|कॉपी|કોપી] (किया|કર્યું|हुआ) (है|છે|hai|che) (मैंने|મેં|maine|me) (<tell>|<look>)",
      "[what did i copy|what is copied|what have i copied|what's copied]", "[read|show] (me) (the|my) clipboard",
      "(मैंने|મેં|maine|me|mene) (अभी|હમણાં) [क्या|શું|kya|shu] [copy|कॉपी|કોપી] [किया|કર્યું|kiya|karyu|कर रखा] (है|था|છે|હતું|hai|tha|che|hatu)",
      examples=["what did i copy", "मैंने क्या कॉपी किया है", "મેં શું કોપી કર્યું છે"], priority=5)
def tell_clipboard() -> list[Action]:
    return [Action("tell", {"what": "clipboard"})]


# --- Files -----------------------------------------------------------------------------------------------------------------------
topic("files")


@rule("<make> (<a>) (<new>) <folder> (<named>) {x:title}", "{x:title} <named> (<a>) <folder> <make>", "(<a>) (<new>) <folder> <make> {x:title} (<named>)", "(<a>) (<new>) <folder> <make> (,) [नाम|naam|નામ|name] (<set>|है|છે) {x:title}",
      examples=["create a folder called college", "प्रोजेक्ट नाम का फोल्डर बनाओ", "કૉલેજ નામનું ફોલ્ડર બનાવો"], priority=2)
def create_folder(x: str) -> list[Action]:
    return [Action("create_folder", {"name": x})]


@rule("<make> (<a>) (<new>) <folder> (<named>) {x:title} <on> {f:folder}", "<make> (<a>) (<new>) <folder> <on> {f:folder} (<named>) {x:title}",
      "{f:folder} (<on>) {x:title} <named> (<a>) <folder> <make>", "{x:title} <named> (<a>) <folder> <make> {f:folder} (<on>)", "{x:title} <named> (<a>) <folder> {f:folder} (<on>) <make>",
      examples=["create a folder called notes on the desktop", "डेस्कटॉप पर काम नाम का फोल्डर बनाओ", "ડેસ્કટોપ પર કામ નામનું ફોલ્ડર બનાવો"], priority=4)
def create_folder_in(x: str, f: str) -> list[Action]:
    return [Action("create_folder", {"name": x, "where": f})]


@rule("{f:folder} (<on>) (<a>) (<new>) <folder> <make> {x:title} <named>", examples=["desktop par folder banao college naam se", "डेस्कटॉप पर फोल्डर बनाओ कॉलेज नाम से", "ડેસ્કટોપ પર ફોલ્ડર બનાવો કૉલેજ નામથી"], priority=4)
def create_folder_there(f: str, x: str) -> list[Action]:
    return [Action("create_folder", {"name": x, "where": f})]


@rule("(and) [name|call] it {x:title}", "[नाम|નામ|naam|name] (<set>|है|છે|is) {x:title}", "{x:title} [नाम|નામ|naam] <set>",
      examples=[], priority=1, after_text=True)
def name_it(x: str) -> list[Action]:
    return [Action("rename_file", {"name": "it", "new_name": x})]


@rule("<make> (<a>) (<new>) <folder>", "(<a>) (<new>) <folder> <make>", "<new> <folder>",
      examples=["new folder", "नया फोल्डर बनाओ", "નવું ફોલ્ડર બનાવો"], priority=3)
def create_folder_unnamed() -> list[Action]:
    return [Action("create_folder", {"name": "New folder"})]


@rule("<rename> (<a>) (<file>|<folder>) {x} [to|as] {y:title}", "{x} (<file>|<folder>) (<ka>) [नाम|naam|nam|નામ|name] (बदलकर|badal kar|બદલીને|badalkar) {y:title} [<do>|<move>|<set>]",
      "{x} (<ko>) {y:title} (<named>) <rename>",
      examples=["rename notes to final notes", "फोटो का नाम बदलकर पासपोर्ट करो", "નોટ્સનું નામ ફાઇનલ નોટ્સ કરો"], priority=3)
def rename(x: str, y: str) -> list[Action]:
    return [Action("rename_file", {"name": x, "new_name": y})]


@rule("<move> (<a>) (<file>|<folder>) {x} [to|into|<to>] {f:folder}", "{x} (<file>|<folder>) (<ko>) {f:folder} (<on>|<to>) <move>",
      examples=["move resume to documents", "रिज्यूमे को डॉक्यूमेंट्स में डालो", "રિઝ્યુમને ડોક્યુમેન્ટ્સમાં મૂકો"], priority=3)
def move(x: str, f: str) -> list[Action]:
    return [Action("move_file", {"name": x, "to": f})]


@rule("<move> (<a>) (<file>|<folder>) {x} from {g:folder} [to|into] {f:folder}", "{g:folder} <from> {x} (<file>|<folder>) (<ko>) {f:folder} (<on>|<to>) <move>",
      examples=["move resume from downloads to documents", "डाउनलोड्स से रिज्यूमे को डॉक्यूमेंट्स में डालो", "ડાઉનલોડ્સમાંથી રિઝ્યુમને ડોક્યુમેન્ટ્સમાં મૂકો"], priority=5)
def move_from(x: str, g: str, f: str) -> list[Action]:
    return [Action("move_file", {"name": x, "where": g, "to": f})]


@rule("<move> [it|this|that|them] <to> {f:folder}", "(इसे|उसे|આને|તેને|ise|use|ene) {f:folder} (<on>|<to>) <move>", examples=["move it to documents", "इसे डॉक्यूमेंट्स में डालो", "આને ડોક્યુમેન્ટ્સમાં મૂકો"], priority=2)
def move_it(f: str) -> list[Action]:
    return [Action("move_file", {"name": "it", "to": f})]


@rule("<delete> {x:filename}", "{x:filename} (<ko>) <delete>", examples=["delete old.txt", "old.txt डिलीट करो", "old.txt ડિલીટ કરો"], priority=4)
def delete_named_file(x: str) -> list[Action]:
    return [Action("delete_file", {"name": x})]


@rule("<delete> (<a>) [<file>|<folder>] (<named>) {x}", "<delete> {x} [<file>|<folder>]", "{x} (<named>) (<ka>) [<file>|<folder>] (<ko>) <delete>", "{x} (<ko>) <delete> {f:folder} (<on>) <from>",
      examples=["delete the file old notes", "पुराना फोल्डर डिलीट करो", "જૂની ફાઇલ ડિલીટ કરો"], priority=2)
def delete_file(x: str, f: str = "") -> list[Action]:
    return [Action("delete_file", {"name": x, **({"where": f} if f else {})})]


@rule("<delete> (<a>) (<file>|<folder>) (<named>) {x} (<file>|<folder>) <from> {f:folder}", "{f:folder} (<on>) (<from>) {x} (<named>) (<ka>) (<file>|<folder>) (<ko>) <delete>",
      examples=["delete setup from downloads", "डाउनलोड्स से सेटअप फाइल डिलीट करो", "ડાઉનલોડ્સમાંથી સેટઅપ ફાઇલ ડિલીટ કરો"], priority=4)
def delete_file_in(x: str, f: str) -> list[Action]:
    return [Action("delete_file", {"name": x, "where": f})]


# --- Learning ---------------------------------------------------------------------------------------------------------------------
topic("teach")


@rule("(<me>) {task:text} <how> {rest:howverb} (<comma>) (<me>) (धीरे धीरे|ધીમે ધીમે) [<teachme>|<tell>]", "(<me>) {task:text} [नहीं आता|નથી આવડતું|nahi aata|nathi avadtu] (<me>) <teachme>", "<howto> {task:text}", "(<me>) {task:text} <howafter>", "how [to|do i|can i|do you] {task:text}", "(<me>) {task:text} <how> {rest:howverb}",
      examples=["teach me how to change the wallpaper", "स्क्रीनशॉट कैसे लें", "ફોલ્ડર કેવી રીતે બનાવવું", "wifi connect kaise kare"], priority=6)
def teach(task: str, rest: str = "") -> list[Action] | None:
    if re.search(r"लिखा|લખ્યું|lakhyu|likha hai|does it say|(?:^|\s)(?:इस|આ|is|aa)\s+\S+\s*(?:में|માં|me|ma)\s", task):
        return None  # what is on the screen needs reading, not a lesson
    task = re.sub(r"^(?:to|how to|कि|કે|ki|ke|i|main|मैं|હું|hu|hun|mujhe|मुझे|મારે)\s+", "", f"{task} {rest}".strip(), flags=re.I)
    return [Action("teach", {"task": tidy_query(task)})]


# --- Undo and routines --------------------------------------------------------------------------------------------------------------
topic("routines")


@rule("(<me>) {task:text} <teachme>", priority=5)
def teach_doing(task: str) -> list[Action] | None:
    """Only for something one does: "bhejna sikhao", not "ye solution samjhao"."""
    last = task.split()[-1].lower()
    return teach(task) if re.search(r"(?:ना|ने|ता|ते|તા|તાં|વું|વાનું|વી|na|ne|ta|te|vu|vanu)$", last) else None


@rule("(<remark>) undo (that|it|this|<do>)", "(<remark>) [take that back|reverse that|revert that|revert]", "(<remark>) (<a>) <asitwas> (<do>)",
      "[put|make|bring] (it|that|this|everything) (back) (to) <asitwas>", "<remark> [वापस|पीछे|પાછું|પાછા|undo|back|wapas|pachu] (<do>)", "[वापस|પાછું|undo|wapas|pachu] <do> <remark>",
      "[अनडू|અનડૂ|અનડુ|वापस|વાપસ|पहले जैसा|પહેલા જેવું|પહેલાં જેવું|પાછું|wapas|pehle jaisa] <do>", "[वापस ले लो|વાપસ લો|wapas lo|પાછું લો]",
      examples=["undo", "वापस करो", "પાછું કરો"], priority=6)
def undo() -> list[Action]:
    return [Action("undo")]


@rule("undo (the) (last) {n:number} (<step>)", "[आखिरी|છેલ્લા|last|aakhri] {n:number} (<step>) [undo|वापस|પાછા|अनडू|wapas] (<do>)",
      examples=["undo the last 3 steps", "आखिरी तीन स्टेप वापस करो", "છેલ્લાં ત્રણ સ્ટેપ પાછાં કરો"], priority=7)
def undo_several(n: int) -> list[Action]:
    return [Action("undo", {"count": max(1, min(n, 50))})]


@rule("undo [everything|all|all of it|all of that|the whole thing|the last request]", "[सब|બધું|sab|badhu] [undo|वापस|પાછું|अनडू|wapas] <do>",
      examples=["undo everything", "सब वापस करो", "બધું પાછું કરો"], priority=7)
def undo_request() -> list[Action]:
    return [Action("undo", {"scope": "request"})]


@rule("repeat (<same>)", "<again> (<do>)", "do <same> (<again>)", "<same> <again> (<do>)", "<again> <same> (<do>)", "<same> <do>", "same again",
      examples=["do it again", "फिर से करो", "ફરીથી કરો"], priority=5)
def repeat() -> list[Action]:
    return [Action("repeat")]


@rule("[<save>|remember|store|keep] [this|that|it|these|those] as (<a>) <routine> (<named>) {x:title}", "[<save>|remember|store|keep] [this|that|it|these|those] as (<a>) {x:title} <routine>",
      "[remember|store] [this|that|it|these|those] as {x:title}", "[<save>|<make>] (<a>) <routine> (as|<named>) {x:title}",
      "[इसे|यह|આને|આ|ise|isko] {x:title} (<named>) (<routine>) [याद रखो|યાદ રાખો|yaad rakho|yad rakho|yaad rakhjo]", "{x:title} (<named>) (<ka>) <routine> [<make>|<save>]",
      "[इसे|यह|આને|આ|ise|isko] {x:title} (<named>) (<ka>) <routine> (<on>|<ko>) (<ka>) [<make>|<save>|<arrange>]", "[इन|आ|આ|these|in|aa] (चरणों|<step>|સ્ટેપને|બધું|सब) (<ko>) {x:title} <named> [<save>|याद रखो|યાદ રાખો]",
      "[इसे|इसको|यह|આને|આ|ise|isko|aane] (<ko>) <save> {x:title} (<named>)", "[इसे|यह|આને|આ|ise|isko] {x:title} <named> <save>",
      examples=["save this as a routine called study mode", "इसे पढ़ाई नाम से याद रखो", "સવાર નામનું રૂટિન બનાવો"], priority=5)
def save_routine(x: str) -> list[Action]:
    return [Action("save_routine", {"name": x})]


@rule("[<save>|remember|store|keep] (the) last {n:number} (<step>) as (<a>) (<routine>) (<named>) {x:title}", "[आखिरी|છેલ્લા|last|pichhle|पिछले] {n:number} (<step>) (<ko>) {x:title} (<named>) (<routine>) [<save>|याद रखो|યાદ રાખો]",
      examples=["save the last 3 steps as morning setup", "पिछले तीन स्टेप सुबह नाम से सेव करो", "છેલ્લાં ત્રણ સ્ટેપ સવાર નામથી સેવ કરો"], priority=7)
def save_last_steps(n: int, x: str) -> list[Action]:
    return [Action("save_routine", {"name": x, "count": max(1, min(n, 100))})]


@rule("[<open>|run|start|<play>|do|use] (<a>) {x} <routine>", "[<open>|run|start|<play>|do|use] (<a>) <routine> (<named>) {x}", "{x} (<named>) (<ka>) <routine> [<open>|<play>|<enable>|<do>]",
      "<routine> {x} [<open>|<play>|<enable>|<do>]", examples=["run the study mode routine", "पढ़ाई रूटीन चलाओ", "સવાર રૂટિન ચલાવો"], priority=4)
def run_routine(x: str) -> list[Action]:
    return [Action("run_routine", {"name": x})]


@rule("<delete> (<a>) <routine> (<named>) {x}", "<delete> (<a>) {x} <routine>", "{x} (<named>) (<ka>) <routine> (<ko>) <delete>",
      examples=["delete the study mode routine", "पढ़ाई रूटीन डिलीट करो", "સવાર રૂટિન ડિલીટ કરો"], priority=6)
def delete_routine(x: str) -> list[Action]:
    return [Action("delete_routine", {"name": x})]


@rule("[start|begin|<enable>] <recording> (<a>) (<routine>)", "<recording> [<enable>|<open>]", "record (<a>) <routine>", "[watch me|watch what i do]", "(जो जो|जो|જે જે|જે|jo jo|jo|je je) (मैं|હું|main|hu) [करूं|करूँ|કરું|karun|karu] (वो|એ|wo|e) <recording> (<do>)",
      examples=["start recording", "रिकॉर्डिंग शुरू करो", "રેકોર્ડિંગ શરૂ કરો"], priority=6)
def start_recording() -> list[Action]:
    return [Action("record_routine", {"on": True})]


@rule("[<stop>|end|finish] <recording>", "<recording> [<stop>|<disable>]", examples=["stop recording", "रिकॉर्डिंग बंद करो", "રેકોર્ડિંગ બંધ કરો"], priority=7)
def stop_recording() -> list[Action]:
    return [Action("record_routine", {"on": False})]


# --- Ishara itself ------------------------------------------------------------------------------------------------------------------
topic("ishara")


@rule("(अब तक|आज|આજે|અત્યાર સુધી|aaj|aaje|today) (तुमने|आपने|તમે|તેં|tumne|aapne|tame) (जो) [क्या क्या|क्या|શું શું|શું|kya kya|kya|su su|shu shu|su|shu|कार्य|काम] [किया|किए|કર્યું|kiya|karyu] (है|हैं|છે|hai|che) (<comma>) (उसकी|उनकी|इसकी|એની|તેની|uski|eni) (<history>) (<look>|<tell>)",
      "[<look>|<open>] (me) (the|my) [history|हिस्ट्री|હિસ્ટ્રી]", "(<me>) [history|हिस्ट्री|હિસ્ટ્રી|इतिहास|ઇતિહાસ] (<look>|<open>) (<look>|<tell>)", "what did you do", "[तुमने क्या किया|tumne kya kiya|તમે શું કર્યું]",
      examples=["show history", "हिस्ट्री दिखाओ", "હિસ્ટ્રી બતાવો"], priority=5)
def show_history() -> list[Action]:
    return [Action("show_panel", {"page": "history"})]


@rule("[<look>|<open>|list] (me) (the|my|all) (my) [routines|रूटीन|રૂટિન]", "(मेरे|મારા|mere|mara|all) [मेरे|મારા|mere|mara|all|सारे|બધા|saare|sare|badha] <routine> (<look>|<open>)", "routines (<look>|<open>)",
      examples=["show my routines", "मेरे रूटीन दिखाओ", "મારાં રૂટિન બતાવો"], priority=6)
def show_routines() -> list[Action]:
    return [Action("show_panel", {"page": "routines"})]


@rule("[<open>|<look>] (the|your) ishara (<settings>)", "[ishara|इशारा|ઇશારા|ઇશારાનું|ઇશારાના|ઇશારાની|ઇશારાનાં|ઈશારાનું|isharana|isharani] (<ka>) <settings> (<open>)", "<open> your <settings>",
      examples=["open ishara settings", "इशारा की सेटिंग खोलो", "ઇશારાનું સેટિંગ ખોલો"], priority=6)
def show_settings() -> list[Action]:
    return [Action("show_panel", {"page": "settings"})]


@rule("help (me)", "[help|मदद|મદદ|madad] (<do>|चाहिए|જોઈએ|chahiye)", "what (all) (things) can [i say|you do|i do|you say|i ask]", "[show|list] (me) (the|all) commands",
      "[तुम|आप|तू|તમે|તું|tum|aap|tame] [क्या क्या|क्या|શું શું|શું|kya kya|kya|shu shu|shu] (कर|કરી|kar|kari) [सकते|सकती|लेते|શકો|શકે|લો|sakte|lete|shako] (हो|हैं|है|છો|છે|ho|hai|cho)",
      examples=["what can you do", "मदद करो", "મદદ કરો"], priority=5)
def show_help() -> list[Action]:
    return [Action("show_panel", {"page": "help"})]


@rule("[speak|talk|reply|answer|listen] (to me) in {l:language}", "[change|switch|set] (the|your) language to {l:language}", "[speak|switch to|use] {l:language}",
      "{l:language} (<on>) <talk>", "[भाषा|ભાષા|bhasha|language] {l:language} (<do>|<set>)",
      examples=["speak in hindi", "गुजराती में बोलो", "હિન્દીમાં બોલો"], priority=6)
def set_language(l: str) -> list[Action]:  # noqa: E741
    return [Action("set_language", {"language": l})]


@rule("say {text:text}", "speak out {text:text}", "(<loudly>) [बोलो|बोल|બોલો|બોલ|bolo|bol] {text:text}", "{text:text} [बोलो|बोल दो|બોલો|બોલી દો|bolo]",
      examples=["say good morning", "नमस्ते बोलो", "કેમ છો બોલો"], priority=-3)
def say(text: str) -> list[Action]:
    return [Action("say", {"text": text})]


@rule("[next slide|go to the next slide|next slide please]", "<next> <slide> (<on>|<ko>) (<go>|<open>|<scroll>|<look>|<switch>)", "<slide> (<ko>) [आगे|આગળ|aage|aagal] (<do>|<go>|<scroll>)",
      examples=["next slide", "अगली स्लाइड", "પછીની સ્લાઇડ"], priority=6)
def next_slide() -> list[Action]:
    return [Action("press_keys", {"keys": "right"})]


@rule("[previous slide|last slide|go back one slide]", "<previous> <slide> (<on>|<ko>) (<go>|<open>|<scroll>|<look>|<switch>)", "<slide> (<ko>) [पीछे|પાછળ|piche|pachal] (<do>|<go>|<scroll>)",
      examples=["previous slide", "पिछली स्लाइड", "પાછલી સ્લાઇડ"], priority=6)
def previous_slide() -> list[Action]:
    return [Action("press_keys", {"keys": "left"})]


@rule("[<enable>|<play>|<open>|begin|present] (<a>) <slideshow>", "<slideshow> (<ko>) [<enable>|<play>]", examples=["start the slideshow", "स्लाइडशो शुरू करो", "સ્લાઇડશો શરૂ કરો"], priority=6)
def start_slideshow() -> list[Action]:
    return [Action("press_keys", {"keys": "f5"})]


@rule("[<stop>|<disable>|<close>|end] (<a>) <slideshow>", "<slideshow> (<ko>) [<stop>|<disable>|<close>]", examples=["end the slideshow", "स्लाइडशो बंद करो", "સ્લાઇડશો બંધ કરો"], priority=7)
def end_slideshow() -> list[Action]:
    return [Action("press_keys", {"keys": "escape"})]


@rule("wait ({n:number}) [second|seconds]", "{n:number} [second|seconds|सेकंड|સેકન્ડ] (तक|સુધી|के लिए|માટે) [प्रतीक्षा|इंतज़ार|इंतजार|રાહ જુઓ|થોભો|ઊભા રહો] (<do>)", "{n:number} [second|seconds|सेकंड|સેકન્ડ] [रुको|રાહ જુઓ|ruko|wait|रुक जाओ|रहकर|रुककर|રહીને|પછી|rahine|ruk ke] (<do>)",
      examples=["wait 3 seconds", "तीन सेकंड रुको", "ત્રણ સેકન્ડ રાહ જુઓ"], priority=5)
def wait(n: int = 2) -> list[Action]:
    return [Action("wait", {"seconds": float(max(1, min(n, 10)))})]
