"""More things people ask for every day: messages, reminders, sums, and finding their way.

These rules are of the same kind as those in grammar.py and are added to them.
"""

from __future__ import annotations

import re
from urllib.parse import quote

from ..core.actions import Action
from . import names
from .grammar import _POINTING, _is_all_verb, is_known, rule, tidy, topic

# --- Messages -----------------------------------------------------------------------------
topic("message")


def _message(text: str) -> str:
    return re.sub(r"^(?:saying|that|:|कि|કે)\s+", "", text.strip(), flags=re.I).strip(" \"“”'")


@rule("<send> {text:text} to {to:who} <on> <whatsapp>", "<send> {text:text} <on> <whatsapp> to {to:who}", "<whatsapp> {text:text} to {to:who}",
      "<on> <whatsapp> <send> {text:text} to {to:who}", "{to:who} <ko> <whatsapp> (<on>) {text:text} <send>", "<whatsapp> <on> {to:who} <ko> {text:text} <send>",
      "{to:who} <ko> {text:text} <whatsapp> (<on>) [<send>|<do>]", "{to:who} <ko> (<whatsapp> (<on>)) {text:text} (<ka>) <message> [<send>|<do>]",
      examples=["send good morning to papa on whatsapp", "मम्मी को व्हाट्सएप पर नमस्ते भेजो", "રાહુલને વોટ્સએપ પર કેમ છો મોકલો"], priority=6)
def write_message(text: str, to: str) -> list[Action] | None:
    text = _message(text)
    return [Action("write_message", {"text": text, "to": to})] if text and not is_known(text) else None


@rule("<send> (<a>) (<whatsapp>) <message> (<on> <whatsapp>) to {to:who} (<on> <whatsapp>) (<comma>) <saying> {text:text}",
      "<send> {to:who} (<a>) (<whatsapp>) <message> (<on> <whatsapp>) (<comma>) <saying> {text:text}", "[<message>|<whatsapp>] {to:who} (<on> <whatsapp>) (<comma>) <saying> {text:text}",
      "tell {to:who} <on> <whatsapp> (<comma>) (<saying>) {text:text}", "<whatsapp> {to:one} {text:text}",
      "{to:who} <ko> (<whatsapp> (<on>|<ka>)) <message> [<send>|<do>|<type>] (<comma>) (<saying>) {text:text}", "{to:who} <ko> <whatsapp> [<send>|<do>|<type>] (<comma>) (<saying>) {text:text}",
      "<whatsapp> <on> {to:who} <ko> (<message>) [<send>|<do>|<tell>|<type>] (<comma>) <saying> {text:text}", "{to:who} <ko> <whatsapp> <on> <tell> (<comma>) (<saying>) {text:text}",
      examples=["message rahul that i will be late", "whatsapp mummy i have reached", "राहुल को मैसेज करो कि मैं देर से आऊंगा", "મમ્મીને મેસેજ મોકલો કે હું પહોંચી ગયો"], priority=6)
def write_message_saying(to: str, text: str) -> list[Action] | None:
    return write_message(text, to)


@rule("<send> (<a>) (<whatsapp>) <message> to {to:who} (<on> <whatsapp>)", "<message> {to:who} (<on> <whatsapp>)", "<whatsapp> {to:who}",
      "{to:who} <ko> (<whatsapp> (<on>|<ka>)) (<a>) <message> [<send>|<do>|<type>]", "{to:who} <ko> <whatsapp> [<send>|<do>|<type>]", "<whatsapp> <on> {to:who} <ko> <message> [<send>|<do>|<type>]",
      examples=["send a message to rahul", "पापा को व्हाट्सएप करो", "રાહુલને મેસેજ કરો"], priority=5)
def write_message_to(to: str) -> list[Action]:
    return [Action("write_message", {"text": "", "to": to})]  # and then ask what it should say


# --- Reminders, timers and alarms --------------------------------------------------------------
topic("remind")


def _remind(text: str = "", seconds: int | None = None, at: str | None = None) -> list[Action]:
    text = re.sub(r"^(?:to|that|about|कि|કે|ki|ke)\s+", "", text.strip(), flags=re.I)
    text = re.sub(r"\s+(?:के लिए|ke liye|માટે|mate|का|की|નું|ની|को|ને)$", "", text, flags=re.I)
    return [Action("remind", {**({"text": text} if text else {}), **({"seconds": seconds} if seconds else {}), **({"at": at} if at else {})})]


@rule("<remind> (to|that|about) {text:text} (in|after) {d:duration}", "<remind> (in|after|for) {d:duration} (to|that|about) {text:text}", "(in|after) {d:duration} <remind> (to|that|about) {text:text}",
      "(<me>) {d:duration} (<after>) {text:text} <remind>", "(<me>) {d:duration} (<after>) <remind> (<saying>) {text:text}", "(<me>) {text:text} {d:duration} (<after>) <remind>",
      "(<me>) {text:text} <remind> {d:duration} (<after>)",
      examples=["remind me in 10 minutes to call mummy", "दस मिनट बाद दवाई लेना याद दिलाना", "અડધા કલાક પછી પાણી પીવાનું યાદ કરાવજો"], priority=7)
def remind_later(text: str, d: int) -> list[Action]:
    return _remind(text, seconds=d)


@rule("<remind> (to|that|about) {text:text} (at|by|<on>) {c:clock}", "<remind> (at|by) {c:clock} (to|that|about) {text:text}", "(at) {c:clock} <remind> (to|that|about) {text:text}",
      "(<me>) {c:clock} (<ko>|<on>) {text:text} <remind>", "(<me>) {c:clock} (<ko>|<on>) <remind> (<saying>) {text:text}", "(<me>) {text:text} {c:clock} (<ko>|<on>) <remind>",
      "(<me>) {text:text} <remind> {c:clock} (<ko>|<on>)",
      examples=["remind me at 5 pm to submit the assignment", "शाम 5 बजे क्लास याद दिलाना", "કાલે સવારે 7 વાગે ફી ભરવાનું યાદ કરાવજો"], priority=7)
def remind_at(text: str, c: str) -> list[Action]:
    return _remind(text, at=c)


@rule("(<setup>) (<a>) <timer> (for|of) {d:duration}", "(<setup>) (<a>) {d:duration} <timer>", "{d:duration} (<ka>) (<a>) [<timer>|<alarm>] (<setup>)", "<timer> {d:duration} (<ka>|<ko>) (<setup>)", "<wake> (in|after) {d:duration}",
      "{d:duration} (<ka>) [टाइम|ટાઇમ|time] <setup>",  # how a microphone hears "timer"
      "<remind> (in|after|for) {d:duration}", "(<me>) {d:duration} (<after>) [<remind>|<wake>]", "(<setup>) (<a>) <alarm> (for|in|after) {d:duration}",
      examples=["set a timer for 5 minutes", "दस मिनट का टाइमर लगाओ", "પાંચ મિનિટનું ટાઇમર મૂકો"], priority=7)
def timer(d: int) -> list[Action]:
    return _remind(seconds=d)


@rule("(<setup>) (<a>) <alarm> (for|at|of) {c:clock}", "<wake> (at) {c:clock}", "{c:clock} (<ka>|<ko>) (<a>) <alarm> (<setup>)", "(<me>) {c:clock} (<ko>|<on>) [<wake>|<remind>]",
      "<alarm> {c:clock} (<ka>|<ko>) (<setup>)", "(<setup>) (<a>) {c:clock} <alarm>", "<remind> (at) {c:clock}",
      examples=["set an alarm for 6 am", "सुबह 6 बजे का अलार्म लगाओ", "સવારે 6 વાગ્યાનું એલાર્મ મૂકો"], priority=7)
def alarm(c: str) -> list[Action]:
    hour = int(re.search(r"\d+", c)[0])  # type: ignore[index]
    if c.endswith("?") and 4 <= hour <= 11:
        c = c[:-1]  # "an alarm for 6" means the morning
    return _remind(at=c)


@rule("<cancel> (<a>|all|all the) [<timer>|<alarm>|<reminder>|timers|alarms]", "(<everything>) [<timer>|<alarm>|<reminder>] (<ko>) <cancel>",
      examples=["cancel the timer", "अलार्म बंद करो", "ટાઇમર બંધ કરો"], priority=7)
def cancel_reminders() -> list[Action]:
    return [Action("cancel_reminders")]


@rule("(what|which) (<reminder>|timers|alarms) (do i have|are set|are there)", "[<look>|list] (me) [<reminder>|timers|alarms]", "(मेरे|મારા|mere|mara) [<reminder>|<timer>|<alarm>] (<look>|<tell>)",
      "how much time is left (on the timer)", "(<timer>) (<on>) (<howmuch>) [समय|टाइम|સમય|ટાઇમ|time] [बचा है|बाकी है|બાકી છે|baki hai|bacha hai|baki che]",
      examples=["show my reminders", "मेरे रिमाइंडर दिखाओ", "ટાઇમરમાં કેટલો સમય બાકી છે"], priority=6)
def tell_reminders() -> list[Action]:
    return [Action("tell", {"what": "reminders"})]


# --- Questions Ishara can answer itself ------------------------------------------------------------
topic("ask")


@rule("(what is|what's|whats|calculate|compute|work out|how much is|solve|what does) {e:sum} (<makes>)", "{e:sum} (<ka>|<ko>) (<howmuch>) (<makes>) (<tell>)", "{e:sum} (<ka>) [हिसाब|હિસાબ|hisab|calculate|calculation] (<do>|<look>)",
      examples=["what is 25 times 48", "15 percent of 2000", "पच्चीस गुणा चार कितना होता है", "2000 ના 15 ટકા કેટલા થાય"], priority=6)
def calculate(e: str) -> list[Action]:
    return [Action("calculate", {"sum": e})]


@rule("how much [space|storage|disk space|free space] (is) (left|free|available|there|do i have) (<on> (<a>) (computer|disk|laptop|pc))",
      "(<computer> (<on>|<ka>)) (<howmuch>) [जगह|स्टोरेज|स्पेस|જગ્યા|સ્ટોરેજ|સ્પેસ|jagah|storage|space|jagya] (<howmuch>) [बची|खाली|बाकी|બાકી|ખાલી|બચી|bachi|khali|baki] (है|છે|hai|che)",
      examples=["how much space is left", "कंप्यूटर में कितनी जगह बची है", "કમ્પ્યુટરમાં કેટલી જગ્યા બાકી છે"], priority=6)
def tell_storage() -> list[Action]:
    return [Action("tell", {"what": "storage"})]


@rule("<readout> (this|it|that|the page|this page|the text|this text|the document|the article|what is selected|selection) (<loudly>|out|to me|for me)",
      "([यह|ये|इसे|આ|આને|ye|ise|aa|aane] (पेज|पैराग्राफ|લખાણ|પેજ|ફકરો|page)) (<ko>) (<loudly>) <readout>",
      examples=["read this page to me", "इसे पढ़कर सुनाओ", "આ વાંચી સંભળાવો"], priority=4)
def read_aloud() -> list[Action]:
    return [Action("read_aloud")]


_DAY = "(today|tomorrow|now|right now|this week)"


@rule(f"(what is|what's|how is|how's|show|tell me|check|will be) (me) (the) [weather|temperature|weather report|weather forecast] (like|be like) {_DAY} (in {{x}}) {_DAY}", f"[will it rain|is it going to rain|is it raining] {_DAY} (in {{x}}) {_DAY}",
      "(आज|कल|આજે|કાલે|આજનું|aaj|kal|aaje|kale) ({x} (<on>|<ka>)) (का|की|નું|ka|nu) [मौसम|હવામાન|વાતાવરણ|तापमान|mausam|havaman|vatavaran] (कैसा|કેવું|कितना|કેટલું|kaisa|kevu) (है|रहेगा|होगा|છે|રહેશે|હશે|hai|rahega|che|raheshe) (<look>|<tell>)",
      "(क्या|શું|kya) (आज|कल|આજે|કાલે|aaj|kal|aaje|kale) (क्या|શું) [बारिश होगी|बारिश आएगी|વરસાદ પડશે|વરસાદ આવશે|barish hogi|varsad padshe]",
      examples=["what is the weather today", "आज मौसम कैसा है", "આજે હવામાન કેવું છે"], priority=5)
def weather(x: str = "") -> list[Action]:
    return [Action("web_search", {"query": f"weather {tidy(x)}".strip() if x else "weather today"})]


@rule("(<look>|tell|read|give) (me) (the) (today's|latest) [news|headlines]", "(आज की|आज के|ताज़ा|ताजा|આજના|તાજા|aaj ki|aaj ke|aajna) [खबरें|खबर|समाचार|न्यूज़|સમાચાર|ન્યૂઝ|khabar|khabre|samachar|news] (<look>|<tell>|<readout>|क्या है|શું છે)",
      examples=["show me the news", "आज की खबरें दिखाओ", "આજના સમાચાર બતાવો"], priority=5)
def news() -> list[Action]:
    return [Action("web_search", {"query": "latest news"})]


@rule("<translate> {text:text} [to|into|in] {l:tongue}", "{text:text} (<ka>|<ko>) {l:tongue} (<on>) <translate>", "how do (you|i|we) say {text:text} in {l:tongue}", "what is {text:text} [called|] in {l:tongue}",
      "{text:text} (<ko>) {l:tongue} (<on>) (क्या|શું|kya|shu) [कहते हैं|बोलते हैं|કહેવાય|કહેવાય છે|કહે છે|kehte hain|bolte hain|kahevay|kahevay che]",
      examples=["translate good morning to gujarati", "धन्यवाद को अंग्रेज़ी में क्या कहते हैं", "આભારને હિન્દીમાં શું કહેવાય"], priority=6)
def translate(text: str, l: str) -> list[Action] | None:  # noqa: E741
    text = text.strip(" \"“”'")
    if not text or text.lower() in ("this", "it", "this page", "इसे", "આને", "यह"):
        return None  # what is on the screen is for the AI
    return [Action("open_url", {"url": f"https://translate.google.com/?sl=auto&tl={l}&text={quote(text)}&op=translate"})]


# --- Files, apps and the computer -----------------------------------------------------------------------
topic("files")


@rule("<save> (<a>|this|it) (<file>) [as|<named>|with the name|under the name] {x:title}", "<file> (<ko>) {x:title} (<named>) <save>", "{x:title} (<named>) (<from>) <file> <save>",
      "[सेव ऐज़|सेव एज़|સેવ એઝ|save as] {x:title}", "[इसे|આને|ise|aane] {x:title} <named> <from> <save>",
      examples=["save this as project report", "फाइल को प्रोजेक्ट नाम से सेव करो", "ફાઇલને પ્રોજેક્ટ નામથી સેવ કરો"], priority=4)
def save_as(x: str) -> list[Action] | None:
    if re.search(r"\b(?:routine|रूटीन|રૂટિન)\b", x, re.I) or _is_all_verb(x):
        return None  # "સેવ એઝ દબાવો" presses the button of that name
    return [Action("save_as", {"name": tidy(x) or x})]


@rule("<save> (<a>|this|it) (<file>) [as|<named>|with the name|under the name] {x:title} <on> {f:folder}", "<save> (<a>|this|it) (<file>) <on> {f:folder} [as|<named>] {x:title}",
      "<file> (<ko>) {f:folder} (<on>) {x:title} (<named>) <save>", examples=["save this as bill on the desktop", "फाइल को डेस्कटॉप पर बिल नाम से सेव करो", "ફાઇલને ડેસ્કટોપ પર બિલ નામથી સેવ કરો"], priority=6)
def save_as_in(x: str, f: str) -> list[Action]:
    return [Action("save_as", {"name": tidy(x) or x, "where": f})]


@rule("<open> (the|my) <newest> [<file>|<download>|downloaded file]", "(<newest>) (<download>) <newest> <file> (<ko>) [<open>|<look>]", "[<open>|<look>] (me) (the|my) <newest> [<file>|download] <on> {f:folder}",
      "{f:folder} (<on>|<ka>) (<a>) <newest> <file> (<ko>) [<open>|<look>]", examples=["open the latest file in downloads", "डाउनलोड्स की सबसे नई फाइल खोलो", "ડાઉનલોડ્સની છેલ્લી ફાઇલ ખોલો"], priority=6)
def open_newest(f: str = "downloads") -> list[Action]:
    return [Action("open_newest", {"where": f})]


@rule("[<open>|<look>] (me) (the|my) <newest> <screenshot>", "<newest> <screenshot> (<ko>) [<open>|<look>]", examples=["open the last screenshot", "आखिरी स्क्रीनशॉट खोलो", "છેલ્લો સ્ક્રીનશોટ ખોલો"], priority=7)
def open_last_screenshot() -> list[Action]:
    return [Action("open_newest", {"where": "screenshots"})]


@rule("<clear> <bin>", "<bin> (<ko>) <clear>", examples=["empty the recycle bin", "रीसायकल बिन खाली करो", "રિસાયકલ બિન ખાલી કરો"], priority=7)
def empty_bin() -> list[Action]:
    return [Action("empty_bin")]


topic("computer")


@rule("<install> {x} (<appword>) (from the store|from microsoft store)", "{x} (<appword>) (<ko>) <install>", "<download> (<a>) {x} <appword>", "<download> <appword> {x}", "{x} <appword> (<ko>) <download>", "<download> {x:known}", "{x:known} (<ko>) <download>",
      "get (me) {x:known} (<appword>) (from the store|from microsoft store)", "get (me) {x} <appword>", "get (me) {x} [from the store|from microsoft store]",
      examples=["install zoom", "व्हाट्सएप इंस्टॉल करो", "વીએલસી ડાઉનલોડ કરો"], priority=3)
def get_app(x: str) -> list[Action] | None:
    if names.find_folder(x) or names.web_address(x) or x.lower() in _POINTING:
        return None
    known = names.find_app(x)
    return [Action("get_app", {"name": names.written(known) if known else tidy(x)})]


@rule("[shutdown|shut down|power off|turn off|switch off] (<computer>) (in|after) {d:duration}", "(in|after) {d:duration} [shutdown|shut down|power off|turn off|switch off] (<computer>)",
      "{d:duration} (<after>) <computer> (<ko>) [<disable>|<close>|शटडाउन|શટડાઉન|shutdown|shut down] (<do>)", "<computer> (<ko>) {d:duration} (<after>) [<disable>|<close>|शटडाउन|શટડાઉન|shutdown|shut down] (<do>)",
      examples=["shut down in 30 minutes", "आधे घंटे बाद कंप्यूटर बंद करो", "10 મિનિટ પછી કમ્પ્યુટર બંધ કરો"], priority=7)
def shutdown_later(d: int) -> list[Action]:
    return [Action("power", {"command": "shutdown", "seconds": d})]


@rule("[cancel|stop|abort] (the) [shutdown|shut down|restart|reboot]", "[शटडाउन|શટડાઉન|रीस्टार्ट|રીસ્ટાર્ટ|shutdown|restart] (<ko>) [<stop>|<cancel>]",
      examples=["cancel the shutdown", "शटडाउन रद्द करो", "શટડાઉન રદ કરો"], priority=8)
def cancel_shutdown() -> list[Action]:
    return [Action("power", {"command": "cancel"})]


# --- In the browser and while writing ---------------------------------------------------------------------------
topic("browser")


def _keys(name: str, keys: str | list[str], *patterns: str, examples: list[str], priority: int = 4) -> None:
    def build() -> list[Action]:
        return [Action("press_keys", {"keys": k}) for k in ([keys] if isinstance(keys, str) else keys)]

    build.__name__ = name
    rule(*patterns, examples=examples, priority=priority, after_text=True)(build)


@rule("<open> (<a>) (<new>) <private> (window|tab|<window>|<tab>)", "(<a>) (<new>) <private> (<window>|<tab>) (<open>)", "{x:known} (<on>|<ka>) <private> (<window>|<tab>|mode|मोड|મોડ) (<on>) <open>", "<open> {x:known} (<on>) <private>",
      examples=["open an incognito window", "इनकॉग्निटो विंडो खोलो", "ઇન્કોગ્નિટો વિન્ડો ખોલો"], priority=5)
def private_window(x: str = "google chrome") -> list[Action]:
    return [Action("open_app", {"name": names.find_app(x) or "google chrome"}), Action("press_keys", {"keys": "ctrl+shift+n"})]


_keys("bookmark", "ctrl+d", "[bookmark|add a bookmark for] (this|it) (page|website|site)", "(<page>) (<ko>) [बुकमार्क|બુકમાર્ક|bookmark] (<do>)", examples=["bookmark this page", "बुकमार्क करो", "બુકમાર્ક કરો"])
_keys("browser_downloads", "ctrl+j", "(<look>|<open>) (me) [browser|chrome|edge] downloads", "[क्रोम|ક્રોમ|browser|ब्राउज़र|બ્રાઉઝર] (<ka>|<on>) [डाउनलोड्स|डाउनलोड|ડાઉનલોડ્સ|ડાઉનલોડ] (<look>|<open>)",
      examples=["show chrome downloads", "क्रोम के डाउनलोड दिखाओ", "ક્રોમના ડાઉનલોડ બતાવો"], priority=6)
_keys("browser_history", "ctrl+h", "(<look>|<open>) (me) (my|the) [browser|chrome|edge|browsing] history", "[क्रोम|ક્રોમ|browser|ब्राउज़र|બ્રાઉઝર] (<ka>|<on>) [हिस्ट्री|હિસ્ટ્રી|history] (<look>|<open>)",
      examples=["show browser history", "क्रोम की हिस्ट्री दिखाओ", "ક્રોમની હિસ્ટ્રી બતાવો"], priority=6)
topic("type")
_keys("italic", "ctrl+i", "make (it|this|the text) italic", "[italic|italics|इटैलिक|ઇટાલિક] (it|this|<do>)", examples=["make it italic", "इटैलिक करो", "ઇટાલિક કરો"])
_keys("underline", "ctrl+u", "[underline|अंडरलाइन|અંડરલાઇન] (it|this|the text|<do>)", examples=["underline this", "अंडरलाइन करो", "અંડરલાઇન કરો"])
_keys("bold_this", "ctrl+b", "bold (it|this|that|the text)", examples=["bold this"])
_keys("delete_word", "ctrl+backspace", "<delete> (the) (<previous>) word", "(<previous>|<newest>) [शब्द|વર્ડ|શબ્દ|word|shabd] (<ko>) [<delete>|<clear>]", examples=["delete the last word", "पिछला शब्द मिटाओ", "છેલ્લો શબ્દ કાઢી નાખો"], priority=7)
_keys("delete_line", ["home", "shift+end", "delete"], "<delete> (this|the|the last|the current) line", "(<previous>|<newest>|यह|ये|આ|ye|aa) [लाइन|લાઇન|लाईन|line] (<ko>) [<delete>|<clear>]", examples=["delete this line", "यह लाइन मिटाओ", "આ લાઇન કાઢી નાખો"], priority=7)
_keys("end_of_line", "end", "(<goto>|<go>) (to) (the) end of (the|this) line", "[लाइन|લાઇન|line] (<ka>) [आखिर|अंत|અંત|છેડે|<bottom>] (<on>|<ko>) (<go>|<scroll>)", examples=["go to the end of the line", "लाइन के अंत में जाओ", "લાઇનના અંતમાં જાઓ"], priority=5)
_keys("start_of_line", "home", "(<goto>|<go>) (to) (the) [start|beginning] of (the|this) line", "[लाइन|લાઇન|line] (<ka>) [शुरू|शुरुआत|શરૂઆત|<top>] (<on>|<ko>) (<go>|<scroll>)", examples=["go to the start of the line", "लाइन की शुरुआत में जाओ", "લાઇનની શરૂઆતમાં જાઓ"], priority=5)
_keys("replace", "ctrl+h", "find and replace", "(<open>) [replace|रिप्लेस|રિપ્લેસ] (box|dialog|<do>)", examples=["find and replace", "रिप्लेस करो", "રિપ્લેસ કરો"], priority=3)
_keys("undo_typing", "ctrl+z", "undo (the|my|last) typing", "undo in (the|this) (app|program|document)", examples=["undo typing"], priority=8)
