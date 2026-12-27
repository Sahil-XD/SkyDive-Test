"""Decide whether a step may run, needs a yes first, or must never run.

These are fixed rules, not a judgement made by an AI. Text on a web page can
mislead an AI model into trying something harmful, but it cannot change what
this file does with the attempt. Every step passes through here, whoever asked
for it: the person, a routine or the AI.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit

from ..desktop.base import Control, Window
from ..language.names import SEARCH, SITES
from ..language.text import normalize, roman
from .actions import Action, Risk

PERSON, ROUTINE, AI = "person", "routine", "ai"


@dataclass(frozen=True)
class Verdict:
    risk: Risk
    reason: str = ""  # a key in ishara.language.replies
    details: dict[str, Any] = field(default_factory=dict)


SAFE = Verdict(Risk.SAFE)


@dataclass
class Situation:
    """What the guard needs to know besides the action itself."""

    origin: str = PERSON
    window: Window | None = None
    control: Control | None = None  # what will be clicked or typed into
    said: str = ""  # the person's own words
    typed: str = ""  # text typed earlier in the same request
    window_count: int = 0
    description: str = ""  # the step in words, for careful mode


def _words(english: str, *indic: str) -> tuple[re.Pattern[str], frozenset[str]]:
    pattern = re.compile(rf"(?<!\w)(?:{english})(?!\w)", re.I)
    return pattern, frozenset(" ".join(roman(w) for w in normalize(p).split())
                              for group in indic for p in group.split(",") if p.strip())


# What a button says when pressing it cannot simply be taken back.
_LABELS: list[tuple[str, tuple[re.Pattern[str], frozenset[str]]]] = [
    ("ask_pay", _words(
        r"pay|pay now|buy|buy now|purchase|place (?:your )?order|order now|checkout|check out|proceed to (?:pay|buy|checkout)|"
        r"transfer|send money|donate|subscribe and pay|confirm (?:payment|order|booking|purchase)|book now|recharge|"
        r"place bid|rent|top ?up",
        "भुगतान करें, भुगतान, खरीदें, अभी खरीदें, ऑर्डर करें, पैसे भेजें, रिचार्ज",
        "ચૂકવો, ચુકવણી, ખરીદો, હમણાં ખરીદો, ઓર્ડર કરો, પૈસા મોકલો, રિચાર્જ")),
    ("ask_send", _words(
        r"send|send now|send message|send email|reply all|post|publish|tweet|submit|share now|send invitation|send invite|"
        r"schedule send|post comment|comment|turn in|hand in",
        "भेजें, भेजो, सबमिट करें, जमा करें, पोस्ट करें, प्रकाशित करें", "મોકલો, સબમિટ કરો, જમા કરો, પોસ્ટ કરો, પ્રકાશિત કરો")),
    ("ask_lose_work", _words(
        r"don'?t save|do not save|discard|discard changes|discard draft|replace|overwrite|reset|restore defaults|revert|"
        r"factory reset|format|end task|sign out everywhere|close without saving",
        "सेव न करें, सेव मत करो, बदलें, रीसेट करें", "સેવ ન કરો, સાચવશો નહીં, રીસેટ કરો")),
    ("ask_delete", _words(
        r"delete|delete all|delete forever|delete permanently|permanently delete|remove|remove all|erase|erase all|"
        r"empty (?:recycle bin|trash|bin)|clear history|clear data|uninstall|move to trash|move to bin|delete account|"
        r"deactivate account|unfriend|block",
        "हटाएं, हटाओ, डिलीट करें, मिटाएं, अनइंस्टॉल करें", "કાઢી નાખો, દૂર કરો, ડિલીટ કરો, ભૂંસી નાખો, અનઇન્સ્ટોલ કરો")),
    ("ask_agree", _words(
        r"i agree|agree|agree and continue|accept|accept all|i accept|allow|allow access|grant|grant access|"
        r"install|install now|run|run anyway|install anyway|yes,? i'?m sure|enable content|enable editing|enable macros|"
        r"trust|always trust|authorize|authorise|sign in with .+|continue as .+|make default|keep anyway",
        "सहमत, मैं सहमत हूं, स्वीकार करें, अनुमति दें, इंस्टॉल करें", "સહમત, હું સહમત છું, સ્વીકારો, પરવાનગી આપો, ઇન્સ્ટોલ કરો")),
]

_CHAT_PROGRAMS = {"whatsapp", "whatsapp.root", "telegram", "discord", "slack", "teams", "ms-teams", "outlook", "olk", "signal",
                  "skype", "thunderbird", "hxoutlook", "messenger", "viber"}
_CHAT_SITES = re.compile(r"whatsapp|gmail|messenger|instagram|telegram|linkedin|slack|discord|microsoft teams|facebook|"
                         r"outlook|google chat|snapchat| / x\b|twitter|yahoo mail", re.I)
_BROWSERS = {"chrome", "msedge", "firefox", "brave", "opera", "vivaldi", "arc"}
_TERMINALS = {"cmd", "powershell", "pwsh", "windowsterminal", "wt", "conhost", "openconsole", "bash", "wsl", "mintty",
              "regedit", "powershell_ise"}

_DESTRUCTIVE = re.compile(
    r"\b(?:format(?:\.com)?\s+[a-z]:|del(?:ete)?\s.*(?:/s|\*)|erase\s.*(?:/s|\*)|rd\s+/s|rmdir\s+/s|rm\s+-[a-z]*[rf]|"
    r"remove-item\b.*-(?:r|fo)|diskpart|clean\s+all|cipher\s+/w|vssadmin|wbadmin\s+delete|bcdedit|bootrec|"
    r"reg(?:\.exe)?\s+delete|takeown|icacls|net\s+(?:user|localgroup)|schtasks|sc\s+(?:delete|stop|config)|"
    r"set-mppreference|add-mppreference|disable-\w*(?:defender|firewall)|netsh\s+(?:advfirewall|firewall)|"
    r"invoke-expression|iex\b|downloadstring|downloadfile|invoke-webrequest|curl\b.*\|\s*\w*sh|certutil|bitsadmin|mshta|"
    r"regsvr32|rundll32|-enc(?:odedcommand)?\b|frombase64string|shutdown|stop-computer|mkfs|dd\s+if=|taskkill|wmic)", re.I)
_SECURITY = re.compile(
    r"real-?time protection|virus|threat|defender|firewall|tamper protection|smartscreen|user account control|bitlocker|"
    r"ransomware|core isolation|memory integrity|developer mode|remote desktop|windows security", re.I)
_SECRET_BOX = re.compile(r"password|passcode|\bpin\b|\botp\b|one.?time|cvv|cvc|card number|security code|upi pin|"
                         r"पासवर्ड|ओटीपी|पिन|પાસવર્ડ|ઓટીપી|પિન", re.I)

# Nothing on the computer changes, so careful mode need not ask about these.
_ONLY_LOOKING = {"tell", "say", "wait", "scroll", "point_at", "show_numbers", "hide_numbers", "undo", "show_panel", "teach",
                 "set_language", "dictation", "repeat", "run_routine", "save_routine", "record_routine"}


def judge(action: Action, situation: Situation, careful: bool = False) -> Verdict:
    """The rule that applies to a step. The strictest one wins."""
    verdict = _judge(action, situation)
    if verdict.risk is Risk.SAFE and careful and action.name not in _ONLY_LOOKING:
        return Verdict(Risk.CONFIRM, "ask_every_step", {"what": situation.description or str(action)})
    return verdict


def _judge(action: Action, at: Situation) -> Verdict:
    from_ai = at.origin == AI
    control, window = at.control, at.window
    program = window.app if window else ""

    if action.name == "power":
        command = action["command"]
        if command in ("shutdown", "restart", "signout"):
            return Verdict(Risk.CONFIRM, f"ask_{command}")
        return SAFE

    if action.name == "close_window" and action.get("name") == "all":
        return Verdict(Risk.CONFIRM, "ask_close_all", {"count": at.window_count})

    if action.name == "delete_file":
        return Verdict(Risk.CONFIRM, "ask_delete", {"name": action["name"]})

    if action.name == "delete_routine":
        return Verdict(Risk.CONFIRM, "ask_routine_delete", {"name": action["name"]})

    if action.name == "open_url" and from_ai and not _address_is_expected(action["url"], at.said):
        return Verdict(Risk.CONFIRM, "ask_address", {"url": action["url"][:200]})

    if from_ai and window and _is_security_screen(window, control) and action.name in (
            "click", "click_at", "press_keys", "type_text"):
        return Verdict(Risk.BLOCK, "blocked_security")

    if action.name in ("type_text", "clear_text"):
        text = action.get("text", "")
        if control and (control.password or _SECRET_BOX.search(f"{control.name} {control.key}")):
            if from_ai:
                return Verdict(Risk.BLOCK, "blocked_password")
            if control.password:
                return Verdict(Risk.CONFIRM, "ask_password")
        if _runs_commands(window):
            if _DESTRUCTIVE.search(text):
                return Verdict(Risk.BLOCK if from_ai else Risk.CONFIRM, "blocked_command" if from_ai else "ask_command",
                               {"text": text[:200]})
            if "\n" in text:
                return Verdict(Risk.CONFIRM, "ask_command", {"text": text[:200]})
        elif "\n" in text and _sends_on_enter(window):
            return Verdict(Risk.CONFIRM, "ask_send", {"app": _place(window)})
        return SAFE

    if action.name == "press_keys":
        return _judge_keys(action["keys"].lower(), at, program)

    if action.name == "click" and control is not None:
        return _judge_label(control.name, window)
    if action.name == "click_at" and from_ai:
        # There is no label to check, so the person has to.
        if control is None:
            return Verdict(Risk.CONFIRM, "ask_every_step", {"what": at.description or "click"})
        return _judge_label(control.name, window)
    return SAFE


def _judge_label(label: str, window: Window | None) -> Verdict:
    plain = " ".join(label.replace("&", "").split())
    if len(plain) > 80:
        return SAFE  # an article or a message, not a button
    sound = " ".join(roman(w) for w in normalize(plain).split())
    for reason, (english, indic) in _LABELS:
        match = english.search(plain)
        # A long label that merely contains "post" or "run" is a link to read.
        close = match and len(plain) - len(match.group()) <= 24
        if close or sound in indic:
            return Verdict(Risk.CONFIRM, reason, {"name": plain, "app": _place(window)})
    return SAFE


def _judge_keys(keys: str, at: Situation, program: str) -> Verdict:
    if keys == "shift+delete":
        return Verdict(Risk.CONFIRM, "ask_delete_forever")
    if keys in ("delete", "ctrl+d") and program in ("explorer", "photos", *_CHAT_PROGRAMS):
        inside_text = at.control is not None and at.control.role in ("text box", "document")
        if not inside_text:
            return Verdict(Risk.CONFIRM, "ask_delete", {"name": at.control.name if at.control and at.control.name else "…"})
    if keys in ("enter", "ctrl+enter", "alt+s"):
        if _runs_commands(at.window):
            if at.origin == AI and _DESTRUCTIVE.search(at.typed):
                return Verdict(Risk.BLOCK, "blocked_command")
            if at.origin == AI or _DESTRUCTIVE.search(at.typed):
                return Verdict(Risk.CONFIRM, "ask_command", {"text": at.typed[:200] or "?"})
        elif _sends_on_enter(at.window):
            return Verdict(Risk.CONFIRM, "ask_send", {"app": _place(at.window)})
        elif at.control is not None and at.control.role in ("button", "split button", "link", "menu item"):
            return _judge_label(at.control.name, at.window)
    if keys == "space" and at.control is not None and at.control.role in ("button", "checkbox"):
        return _judge_label(at.control.name, at.window)
    return SAFE


def _runs_commands(window: Window | None) -> bool:
    return bool(window) and (window.app in _TERMINALS or (window.app == "explorer" and window.title in ("Run", "रन", "રન")))


def _sends_on_enter(window: Window | None) -> bool:
    if window is None:
        return False
    return window.app in _CHAT_PROGRAMS or (window.app in _BROWSERS and bool(_CHAT_SITES.search(window.title)))


def _is_security_screen(window: Window, control: Control | None) -> bool:
    if window.app in ("sechealthui", "windows security", "useraccountcontrolsettings"):
        return True
    return window.app in ("systemsettings", "settings", "mmc", "control") and bool(
        _SECURITY.search(f"{window.title} {control.name if control else ''}"))


def _place(window: Window | None) -> str:
    if window is None:
        return "?"
    if window.app in _BROWSERS and (site := _CHAT_SITES.search(window.title)):
        return site.group().strip(" /").title()
    return window.title.rsplit(" - ", 1)[-1][:40] or window.app


_KNOWN_HOSTS = {urlsplit(address).hostname for address, _ in SITES.values()} | {
    urlsplit(address.format("")).hostname for address in SEARCH.values()}


def _address_is_expected(url: str, said: str) -> bool:
    """True when the person named the site, or it is a well-known one.

    An address can also carry information away inside itself, so a long one is
    never taken for granted.
    """
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    if parts.scheme not in ("http", "https") or not host:
        return False
    if len(parts.query) + len(parts.fragment) > 200:
        return False
    name = host.removeprefix("www.").split(".")[0]
    return host in _KNOWN_HOSTS or (len(name) >= 3 and name in normalize(said).replace(" ", ""))
