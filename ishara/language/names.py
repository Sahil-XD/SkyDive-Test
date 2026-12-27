"""Well-known names: apps, websites, folders, settings pages and keys.

Each entry lists what people call it. Most Indian spellings are found by sound
(see text.sound_key), so only names that sound different are spelled out.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from functools import lru_cache
from urllib.parse import quote_plus

from .text import NameForms, Token, forms_similarity, name_forms, normalize, roman, to_devanagari


def _table(source: str) -> dict[str, tuple[str, ...]]:
    table = {}
    for line in source.strip().splitlines():
        key, _, aliases = line.partition(":")
        table[key.strip()] = tuple(a.strip() for a in aliases.split(",") if a.strip())
    return table


# name in the Windows app list : what people say
APPS = _table("""
google chrome: chrome, google chrome, क्रोम, ક્રોમ, गूगल क्रोम, ગૂગલ ક્રોમ, krom
microsoft edge: edge, microsoft edge, एज, એજ, माइक्रोसॉफ्ट एज, internet explorer
firefox: firefox, mozilla, फायरफॉक्स, ફાયરફોક્સ, mozilla firefox
notepad: notepad, note pad, नोटपैड, नोट पैड, નોટપેડ, નોટ પેડ
calculator: calculator, calc, कैलकुलेटर, કેલ્ક્યુલેટર, કેલ્ક્યુલેટર, गणक, ગણક યંત્ર, hisab
paint: paint, ms paint, पेंट, પેઇન્ટ, પેન્ટ, drawing app
file explorer: file explorer, explorer, my computer, this pc, फाइल एक्सप्लोरर, ફાઇલ એક્સપ્લોરર, माय कंप्यूटर, માય કમ્પ્યુટર, files
word: word, ms word, microsoft word, वर्ड, વર્ડ, एमएस वर्ड, એમએસ વર્ડ
excel: excel, ms excel, microsoft excel, एक्सेल, એક્સેલ
powerpoint: powerpoint, power point, ppt, पावरपॉइंट, पावर पॉइंट, પાવરપોઇન્ટ, પાવર પોઇન્ટ
outlook: outlook, आउटलुक, આઉટલુક
visual studio code: vs code, vscode, visual studio code, code editor, वीएस कोड, વીએસ કોડ
command prompt: command prompt, cmd, कमांड प्रॉम्प्ट, કમાન્ડ પ્રોમ્પ્ટ
terminal: terminal, windows terminal, टर्मिनल, ટર્મિનલ
windows powershell: powershell, power shell, पावरशेल, પાવરશેલ
task manager: task manager, टास्क मैनेजर, ટાસ્ક મેનેજર
snipping tool: snipping tool, snip, स्निपिंग टूल, સ્નિપિંગ ટૂલ
camera: camera, कैमरा, કેમેરા, કેમેરો, webcam
photos: photos app, photos, फोटोज, ફોટોઝ, gallery, गैलरी, ગેલેરી
clock: clock, alarm, alarms, घड़ी, ઘડિયાળ, अलार्म, એલાર્મ, timer, टाइमर, ટાઇમર, stopwatch
calendar: calendar, कैलेंडर, કેલેન્ડર
microsoft store: store, microsoft store, app store, play store, स्टोर, સ્ટોર
settings: settings, windows settings, सेटिंग्स, सेटिंग, સેટિંગ્સ, સેટિંગ, setting
control panel: control panel, कंट्रोल पैनल, કંટ્રોલ પેનલ
whatsapp: whatsapp, whats app, wp, व्हाट्सएप, व्हाट्सऐप, वाट्सएप, વોટ્સએપ, વ્હોટ્સએપ, વોટસએપ
telegram: telegram, टेलीग्राम, ટેલિગ્રામ
zoom: zoom, zoom meeting, ज़ूम, ઝૂમ
microsoft teams: teams, microsoft teams, टीम्स, ટીમ્સ
discord: discord, डिस्कॉर्ड, ડિસ્કોર્ડ
spotify: spotify, स्पॉटिफाई, સ્પોટિફાય
vlc media player: vlc, vlc player, vlc media player, वीएलसी, વીએલસી, video player, वीडियो प्लेयर
media player: media player, music player, मीडिया प्लेयर, મીડિયા પ્લેયર, म्यूजिक प्लेयर
sticky notes: sticky notes, स्टिकी नोट्स, સ્ટીકી નોટ્સ
narrator: narrator
magnifier: magnifier, मैग्निफायर
on-screen keyboard: on screen keyboard, onscreen keyboard, ऑन स्क्रीन कीबोर्ड
android studio: android studio
canva: canva, कैनवा, કેન્વા
obs studio: obs, obs studio
""")

_SITES = """
youtube: https://www.youtube.com: youtube, you tube, yt, यूट्यूब, यू ट्यूब, યુટ્યુબ, યૂટ્યૂબ, યુ ટ્યુબ
google: https://www.google.com: google, गूगल, ગૂગલ, ગુગલ
gmail: https://mail.google.com: gmail, g mail, जीमेल, જીમેલ, જીમેઇલ, my email, my mail, email, mail, ईमेल, ઈમેલ, ઇમેઇલ
google maps: https://maps.google.com: google maps, maps, map, मैप, मैप्स, नक्शा, મેપ, મેપ્સ, નકશો
google drive: https://drive.google.com: google drive, drive, गूगल ड्राइव, ગૂગલ ડ્રાઇવ
google docs: https://docs.google.com: google docs, गूगल डॉक्स, ગૂગલ ડોક્સ
google classroom: https://classroom.google.com: google classroom, classroom, गूगल क्लासरूम, ગૂગલ ક્લાસરૂમ
google meet: https://meet.google.com: google meet, गूगल मीट, ગૂગલ મીટ
google translate: https://translate.google.com: google translate, translate, गूगल ट्रांसलेट, ગૂગલ ટ્રાન્સલેટ
whatsapp web: https://web.whatsapp.com: whatsapp web, wp web, व्हाट्सएप वेब, વોટ્સએપ વેબ
facebook: https://www.facebook.com: facebook, fb, फेसबुक, ફેસબુક
instagram: https://www.instagram.com: instagram, insta, ig, इंस्टाग्राम, ઇન્સ્ટાગ્રામ, ઈન્સ્ટાગ્રામ
twitter: https://x.com: twitter, ट्विटर, ટ્વિટર
linkedin: https://www.linkedin.com: linkedin, linked in, लिंक्डइन, લિંક્ડઇન
github: https://github.com: github, git hub, गिटहब, ગિટહબ
stack overflow: https://stackoverflow.com: stack overflow, stackoverflow
wikipedia: https://www.wikipedia.org: wikipedia, विकिपीडिया, વિકિપીડિયા
amazon: https://www.amazon.in: amazon, अमेज़न, अमेजन, એમેઝોન
flipkart: https://www.flipkart.com: flipkart, फ्लिपकार्ट, ફ્લિપકાર્ટ
netflix: https://www.netflix.com: netflix, नेटफ्लिक्स, નેટફ્લિક્સ
hotstar: https://www.hotstar.com: hotstar, jio hotstar, jiohotstar, हॉटस्टार, હોટસ્ટાર
irctc: https://www.irctc.co.in: irctc, आईआरसीटीसी, આઈઆરસીટીસી, train ticket booking
digilocker: https://www.digilocker.gov.in: digilocker, digi locker, डिजिलॉकर, ડિજિલોકર
chatgpt: https://chatgpt.com: chatgpt, chat gpt, चैट जीपीटी, ચેટ જીપીટી
claude: https://claude.ai: claude, claude ai
gemini: https://gemini.google.com: gemini, जेमिनी, જેમિની
reddit: https://www.reddit.com: reddit, रेडिट
lj university: https://www.ljku.edu.in: lj university, lj university website, ljku, l j university, एलजे यूनिवर्सिटी, એલજે યુનિવર્સિટી
"""
SITES: dict[str, tuple[str, tuple[str, ...]]] = {}
for _line in _SITES.strip().splitlines():
    _name, _rest = _line.split(": https://", 1)
    _host, _aliases = _rest.split(": ", 1)
    SITES[_name] = ("https://" + _host, tuple(a.strip() for a in _aliases.split(",")))

SEARCH = {
    "google": "https://www.google.com/search?q={}",
    "youtube": "https://www.youtube.com/results?search_query={}",
    "wikipedia": "https://en.wikipedia.org/w/index.php?search={}",
    "maps": "https://www.google.com/maps/search/{}",
    "amazon": "https://www.amazon.in/s?k={}",
    "flipkart": "https://www.flipkart.com/search?q={}",
    "github": "https://github.com/search?q={}",
    "images": "https://www.google.com/search?tbm=isch&q={}",
}
_SEARCH_NAMES = {"google maps": "maps"}

FOLDERS = _table("""
desktop: desktop, desktop folder, डेस्कटॉप, ડેસ્કટોપ
documents: documents, my documents, document folder, documents folder, डॉक्यूमेंट्स, डॉक्यूमेंट, दस्तावेज़, ડોક્યુમેન્ટ્સ, ડોક્યુમેન્ટ, દસ્તાવેજ, docs folder
downloads: downloads, download, download folder, downloads folder, my downloads, डाउनलोड्स, डाउनलोड, ડાઉનલોડ્સ, ડાઉનલોડ
pictures: pictures, picture folder, pictures folder, photos folder, my pictures, my photos, तस्वीरें, पिक्चर्स, ચિત્રો, પિક્ચર્સ
music: music folder, my music, म्यूजिक फोल्डर, મ્યુઝિક ફોલ્ડર
videos: videos, videos folder, video folder, my videos, वीडियो फोल्डर, वीडियोज, વિડિયો ફોલ્ડર, વિડિયોઝ
""")

# page : address after ms-settings : what people say
_SETTINGS = """
wifi: network-wifi: wifi, wi-fi, wi fi, वाईफाई, वाई फाई, વાઇફાઇ, વાઈફાઈ, વાઇ ફાઇ, internet, इंटरनेट, ઇન્ટરનેટ, ઈન્ટરનેટ, network, नेटवर्क, નેટવર્ક
bluetooth: bluetooth: bluetooth, ब्लूटूथ, બ્લૂટૂથ, બ્લુટુથ
display: display: display, screen, डिस्प्ले, ડિસ્પ્લે, screen resolution, resolution, स्क्रीन, સ્ક્રીન
night light: nightlight: night light, नाइट लाइट, નાઇટ લાઇટ, blue light
sound: sound: sound, साउंड, સાઉન્ડ, audio, speaker, volume, आवाज, અવાજ
notifications: notifications: notifications, notification, नोटिफिकेशन, નોટિફિકેશન
battery: powersleep: battery, power, बैटरी, બેટરી, power and sleep, sleep, battery saver
storage: storagesense: storage, स्टोरेज, સ્ટોરેજ, disk space
wallpaper: personalization-background: wallpaper, background, वॉलपेपर, વોલપેપર, desktop background, बैकग्राउंड
themes: themes: theme, themes, थीम, થીમ, personalization
colors: colors: color, colors, colour, colours, रंग, રંગ
lock screen: lockscreen: lock screen, लॉक स्क्रीन, લોક સ્ક્રીન
taskbar: taskbar: taskbar, टास्कबार, ટાસ્કબાર
apps: appsfeatures: apps, installed apps, applications, ऐप्स, એપ્સ, uninstall apps, uninstall programs
default apps: defaultapps: default apps, default browser
startup apps: startupapps: startup apps, startup, स्टार्टअप
accounts: yourinfo: account, accounts, अकाउंट, એકાઉન્ટ, my account, user account
time: dateandtime: date and time, time and date, time, date, समय, સમય, time zone
language: regionlanguage: language, भाषा, ભાષા, region, keyboard language, language and region
speech: speech: speech, voice
text size: easeofaccess-display: text size, font size, bigger text, make text bigger, अक्षर का आकार, અક્ષરનું કદ
mouse: mousetouchpad: mouse, माउस, માઉસ, mouse speed
touchpad: devices-touchpad: touchpad, touch pad, टचपैड, ટચપેડ
keyboard: easeofaccess-keyboard: keyboard, कीबोर्ड, કીબોર્ડ
printer: printers: printer, printers, प्रिंटर, પ્રિન્ટર
hotspot: network-mobilehotspot: hotspot, mobile hotspot, हॉटस्पॉट, હોટસ્પોટ
airplane mode: network-airplanemode: airplane mode, aeroplane mode, flight mode, एयरप्लेन मोड, એરપ્લેન મોડ, फ्लाइट मोड
vpn: network-vpn: vpn, वीपीएन
privacy: privacy: privacy, प्राइवेसी, પ્રાઇવસી
microphone: privacy-microphone: microphone, mic, माइक, માઇક, माइक्रोफोन, માઇક્રોફોન
camera privacy: privacy-webcam: camera privacy, camera permission
update: windowsupdate: update, updates, windows update, अपडेट, અપડેટ, software update
about: about: about, about this pc, about my pc, pc info, system info, computer name, pc name
accessibility: easeofaccess: accessibility, ease of access
"""
SETTINGS: dict[str, tuple[str, tuple[str, ...]]] = {}
for _line in _SETTINGS.strip().splitlines():
    _page, _address, _aliases = _line.split(":", 2)
    SETTINGS[_page.strip()] = (_address.strip(), tuple(a.strip() for a in _aliases.split(",")))

_KEY_NAMES = _table("""
enter: enter, return, enter key, एंटर, एन्टर, इंटर, એન્ટર, ઇન્ટર, enter button
escape: escape, esc, escape key, एस्केप, એસ્કેપ
tab: tab key, tab, टैब, ટેબ
space: space, space bar, spacebar, space key, स्पेस, સ્પેસ
backspace: backspace, back space, बैकस्पेस, બેકસ્પેસ, backspace key
delete: delete key, del, डिलीट की
up: up arrow, arrow up, up key, up arrow key, ऊपर तीर, अप एरो
down: down arrow, arrow down, down key, down arrow key, डाउन एरो
left: left arrow, arrow left, left key, left arrow key, लेफ्ट एरो
right: right arrow, arrow right, right key, right arrow key, राइट एरो
home: home, home key, होम, હોમ
end: end key, end
pageup: page up, pageup
pagedown: page down, pagedown
insert: insert key, insert
printscreen: print screen, printscreen
capslock: caps lock, capslock, कैप्स लॉक, કેપ્સ લોક
menu: menu key, context menu key
""")
_MODIFIERS = _table("""
ctrl: ctrl, control, control key, कंट्रोल, कन्ट्रोल, કંટ્રોલ, કન્ટ્રોલ
shift: shift, shift key, शिफ्ट, શિફ્ટ
alt: alt, alt key, option key, ऑल्ट, અલ્ટ, ઓલ્ટ
win: win, windows, windows key, win key, start key, विंडोज, વિન્ડોઝ, विंडोज की
""")
_SYMBOLS = {"plus": "+", "minus": "-", "hyphen": "-", "comma": ",", "period": ".", "dot": ".", "slash": "/",
            "backslash": "\\", "semicolon": ";", "equals": "=", "equal": "="}
# Spoken names of the English letters, as speech recognition writes them in Hindi.
# Gujarati ones are converted to Devanagari first.
_LETTERS = dict(zip(
    ["ए", "बी", "सी", "डी", "ई", "एफ", "जी", "एच", "आई", "जे", "के", "एल", "एम", "एन", "ओ", "पी", "क्यू", "आर", "एस", "टी", "यू", "वी", "डब्ल्यू", "एक्स", "वाई", "जेड"],
    "abcdefghijklmnopqrstuvwxyz", strict=True))
KEY_ORDER = ("ctrl", "alt", "shift", "win")


# These are no names, although they sound like one: "yours" like "timer", "room" like "camera",
# "car" like "घड़ी", "woman" like "store", "hour" like "calculator".
_ORDINARY = {
    "तुम्हारा", "तुम्हारी", "तुम्हारे", "तुम्हारो", "कमरा", "कमरे", "गाड़ी", "गाडी", "सामने", "તમારો", "તમારી", "તમારું", "તમારા", "સામે",
    "સ્ત્રી", "કલાક", "ગાડી", "tumhara", "tumhari", "tumhare", "kamra", "kamre", "gaadi", "gadi", "samne", "tamaro", "tamari", "tamaru",
    "tamara", "same", "stri", "kalak",
}  # fmt: skip


class _Lookup:
    """Finds the entry someone means, exactly if possible and by sound if not."""

    def __init__(self, table: dict[str, tuple[str, ...]], loose: float) -> None:
        self.loose = loose
        self.exact: dict[str, str] = {}
        self.forms: list[tuple[NameForms, str]] = []
        for key, aliases in table.items():
            for alias in (key, *aliases):
                self.exact.setdefault(normalize(alias), key)
                self.forms.append((name_forms(alias), key))

    def find(self, phrase: str) -> str | None:
        wanted = name_forms(phrase)
        if not wanted.plain or len(wanted.joined) > 40:
            return None
        for plain in (wanted.plain, wanted.plain.replace("-", " "), wanted.plain.replace("-", "")):  # वाई-फाई
            if plain in self.exact:
                return self.exact[plain]
        if wanted.plain in _ORDINARY:
            return None
        best, best_score = None, self.loose
        for forms, key in self.forms:
            # Slips happen inside a word far more than at its start, so a
            # different first sound is a different name. This also keeps it fast.
            if forms.sound[:1] != wanted.sound[:1] and forms.joined[:1] != wanted.joined[:1]:
                continue
            if abs(len(forms.sound) - len(wanted.sound)) > 1:
                continue
            score = forms_similarity(wanted, forms)
            if score > best_score:
                best, best_score = key, score
        return best


_APP_LOOKUP = _Lookup(APPS, 0.89)
_SITE_LOOKUP = _Lookup({name: aliases for name, (_, aliases) in SITES.items()}, 0.9)
_FOLDER_LOOKUP = _Lookup(FOLDERS, 0.91)
_SETTINGS_LOOKUP = _Lookup({page: aliases for page, (_, aliases) in SETTINGS.items()}, 0.9)


_WRITTEN = {
    "vlc media player": "VLC media player", "powerpoint": "PowerPoint", "windows powershell": "Windows PowerShell", "whatsapp": "WhatsApp",
    "whatsapp web": "WhatsApp Web", "youtube": "YouTube", "linkedin": "LinkedIn", "github": "GitHub", "irctc": "IRCTC", "digilocker": "DigiLocker",
    "chatgpt": "ChatGPT", "lj university": "LJ University", "wifi": "Wi-Fi", "vpn": "VPN",
}  # fmt: skip


# Programs that also work as a web page, for computers where they are not installed.
_WEB_VERSIONS = {
    "whatsapp": "https://web.whatsapp.com", "telegram": "https://web.telegram.org", "spotify": "https://open.spotify.com", "discord": "https://discord.com/app",
    "microsoft teams": "https://teams.microsoft.com", "outlook": "https://outlook.live.com", "canva": "https://www.canva.com", "calendar": "https://calendar.google.com",
}  # fmt: skip


def web_version(name: str) -> str | None:
    return _WEB_VERSIONS.get(find_app(name) or "")


def written(name: str) -> str:
    """A name we know, the way people write it: "youtube" becomes "YouTube"."""
    if name in _WRITTEN:
        return _WRITTEN[name]
    if name in SETTINGS and name not in APPS:
        return name.capitalize()
    return name.title() if name in APPS or name in SITES else name


def written_address(url: str) -> str:
    """A web address as short as it can be told: the site's name, or its address without the https."""
    host = re.sub(r"^https?://([^/?#]*).*", r"\1", url)
    for name, (address, _) in SITES.items():
        if host and host == address.removeprefix("https://") and (len(url) > 60 or "?" in url or url.rstrip("/") == address):
            return written(name)
    return re.sub(r"^https?://(www\.)?", "", url).rstrip("/")


@lru_cache(maxsize=2048)
def find_app(phrase: str) -> str | None:
    """The app's name in Windows for a well-known app, or None."""
    return _APP_LOOKUP.find(phrase)


@lru_cache(maxsize=2048)
def find_site(phrase: str) -> str | None:
    """The name of a well-known website, or None."""
    phrase = re.sub(r"\s*\b(website|web site|site|वेबसाइट|વેબસાઇટ)$", "", phrase.strip(), flags=re.I) or phrase
    return _SITE_LOOKUP.find(phrase)


@lru_cache(maxsize=2048)
def find_folder(phrase: str) -> str | None:
    """One of the six personal folders, or None."""
    phrase = re.sub(r"\s+(folder|फोल्डर|फ़ोल्डर|ફોલ્ડર)$", "", phrase.strip(), flags=re.I) or phrase
    return _FOLDER_LOOKUP.find(phrase)


@lru_cache(maxsize=2048)
def find_settings_page(phrase: str) -> str | None:
    """The Windows Settings page for a topic such as "wifi", or None."""
    return _SETTINGS_LOOKUP.find(phrase)


def find_search_site(phrase: str) -> str | None:
    """A website that Ishara knows how to search, or None."""
    site = find_site(phrase)
    site = _SEARCH_NAMES.get(site or "", site)
    return site if site in SEARCH else None


def search_url(query: str, site: str | None = None) -> str:
    return SEARCH[site or "google"].format(quote_plus(query))


_ADDRESS = re.compile(r"^(https?://)?((?:[a-z0-9-]+\.)+[a-z]{2,})(:\d+)?([/?#]\S*)?$", re.I)
# Without these, "minutes.docx" and "setup.msi" would be taken for websites.
_WEB_ENDINGS = set(["com", "org", "net", "in", "co", "io", "ai", "app", "dev", "edu", "gov", "ac", "info", "me", "tv", "uk", "us", "eu", "au", "ca", "de", "fr", "jp", "xyz", "online", "site", "shop", "store", "tech", "blog", "live", "news", "cloud", "page", "link", "to", "gg", "ly"])
_FILE_NAME = re.compile(r"\.([a-z][a-z0-9]{1,4})$", re.I)


# Glued to the name after them, these would make the address of somebody else: opensbi.co.in.
_NOT_IN_ADDRESSES = set(["open", "go", "to", "visit", "please", "launch", "start", "show", "me", "the", "my", "website", "site", "and", "then", "page", "now", "search", "for", "on", "in", "at", "type",
                         "खोलो", "खोल", "वेबसाइट", "और", "ખોલો", "ખોલ", "વેબસાઇટ", "અને", "kholo", "aur", "ane"])


def web_address(phrase: str) -> str | None:
    """A full web address for "github.com" or a spoken "github dot com", or None."""
    name = re.split(r"\s+(?:dot|डॉट|ડોટ)\s+", phrase.strip(), maxsplit=1, flags=re.I)
    if len(name) > 1 and _NOT_IN_ADDRESSES & set(name[0].lower().split()):
        return None
    text = re.sub(r"\s+(?:dot|डॉट|ડોટ)\s+", ".", phrase.strip(), flags=re.I)
    spoken = text != phrase.strip()
    text = re.sub(r"\s*\.\s*", ".", re.sub(r"\.(?:कॉम|કોમ)$", ".com", text))
    if spoken and len(text.split()) <= 3:
        text = text.replace(" ", "")  # "stack overflow dot com"
    found = _ADDRESS.match(text)
    if not found or not (found[1] or found[2].rsplit(".", 1)[-1].lower() in _WEB_ENDINGS):
        return None
    return text if found[1] else "https://" + text


def is_file_name(name: str) -> bool:
    """True for "report.pdf", which is not a website even though it has a dot."""
    return bool(_FILE_NAME.search(name.strip())) and web_address(name) is None


@lru_cache(maxsize=1024)
def _key_name(phrase: str) -> str | None:
    for table in (_MODIFIERS, _KEY_NAMES):
        for key, aliases in table.items():
            if phrase == key or phrase in aliases or roman(phrase) in [roman(a) for a in aliases if not a.isascii()]:
                return key
    if re.fullmatch(r"f([1-9]|1[0-2])", phrase):
        return phrase
    return None


def parse_keys(tokens: Sequence[Token]) -> str | None:
    """Read "control shift s", "ctrl+s" or "enter" as a shortcut, or return None."""
    pieces: list[str] = []
    for token in tokens:
        if token.is_break:
            return None
        if token.text in ("plus", "+", "प्लस", "પ્લસ", "and", "key", "keys", "button", "बटन", "બટન", "की") and pieces:
            continue
        pieces += [p for p in re.split(r"\+(?=.)", token.text) if p] if len(token.text) > 1 else [token.text]
    keys: list[str] = []
    i = 0
    while i < len(pieces):
        for size in (3, 2, 1):
            phrase = " ".join(pieces[i:i + size])
            if i + size <= len(pieces) and (name := _key_name(phrase)):
                keys.append(name)
                i += size
                break
        else:
            piece = pieces[i]
            has_modifier = any(k in KEY_ORDER for k in keys)
            letter = _LETTERS.get(to_devanagari(piece))
            if len(piece) == 1 and piece.isascii() and (piece.isalnum() or has_modifier):
                keys.append(piece)
            elif piece in _SYMBOLS and has_modifier:
                keys.append(_SYMBOLS[piece])
            elif letter and has_modifier:
                keys.append(letter)
            else:
                return None
            i += 1
    if not keys or len(set(keys)) != len(keys):
        return None
    modifiers = [k for k in KEY_ORDER if k in keys]
    others = [k for k in keys if k not in KEY_ORDER]
    if len(others) > 1 or (not others and modifiers != ["win"]):
        return None
    return "+".join(modifiers + others)
