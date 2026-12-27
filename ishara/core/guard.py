"""Decide whether a step may run, needs a yes first, or must never run.

These are fixed rules, not a judgement made by an AI. Text on a web page can
mislead an AI model into trying something harmful, but it cannot change what
this file does with the attempt. Every step passes through here, whoever asked
for it: the person, a routine or the AI.

The person may do anything on their own computer and is only asked about what
cannot be taken back. For the AI there is more: some places are closed to it,
only a list of harmless shortcuts is open, and it has to ask before it opens an
unknown address or writes on a web page.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import PurePath
from typing import Any
from urllib.parse import urlsplit

from ..desktop.base import Control, Window
from ..language.names import SEARCH, SITES
from .actions import Action, Risk
from .labels import label_risk, words_of
from .private import is_private
from .shortcuts import shown

PERSON, ROUTINE, AI = "person", "routine", "ai"


@dataclass(frozen=True)
class Verdict:
    risk: Risk
    reason: str = ""  # a key in ishara.language.replies
    details: dict[str, Any] = field(default_factory=dict)
    remember: str = ""  # a yes also covers this for the rest of the request
    # The AI only chose the wrong way. It is told, and may use the right one.
    try_again: bool = False


SAFE = Verdict(Risk.SAFE)


@dataclass
class Situation:
    """What the guard needs to know besides the action itself."""

    origin: str = PERSON
    window: Window | None = None
    control: Control | None = None  # what will be clicked or typed into, or what has the keyboard
    said: str = ""  # the person's own words
    typed: str = ""  # text typed earlier in the same request
    window_count: int = 0
    description: str = ""  # the step in words, for careful mode
    around: Callable[[], Iterable[Control]] = tuple  # everything in the window. Reading it takes time, so only when needed
    allowed: frozenset[str] | set[str] = frozenset()  # what earlier answers in this request covered


# --- Which program is which --------------------------------------------------------------------

_CHAT_PROGRAMS = {"whatsapp", "whatsapp.root", "telegram", "discord", "slack", "teams", "ms-teams", "outlook", "olk", "signal",
                  "skype", "thunderbird", "hxoutlook", "messenger", "viber", "phoneexperiencehost", "phone link", "instagram", "zoom",
                  "webex", "ciscocollabhost", "messages"}  # fmt: skip
_CHAT_SITES = re.compile(r"whatsapp|gmail|messenger|instagram|telegram|linkedin|slack|discord|microsoft teams|facebook|messages for web|"
                         r"google messages|outlook|google chat|snapchat| / x\b|twitter|yahoo mail", re.I)
BROWSERS = {"chrome", "msedge", "firefox", "brave", "opera", "vivaldi", "arc", "chromium", "iexplore", "launcher"}
TERMINALS = {"cmd", "powershell", "pwsh", "windowsterminal", "wt", "conhost", "openconsole", "bash", "wsl", "mintty", "putty", "kitty",
             "ubuntu", "debian", "alacritty", "wezterm-gui", "conemu", "conemu64", "cmder", "regedit", "powershell_ise", "python", "py",
             "git-bash"}  # fmt: skip
# Editors have a terminal inside. Its name is all there is to go by.
_CONSOLE = re.compile(r"\b(?:terminal|console|command line|command prompt|powershell|shell|cmd|bash)\b", re.I)
_MANAGERS = {"taskmgr", "mmc", "control", "msconfig", "services", "gpedit", "resmon", "perfmon", "wscript", "mshta"}
# Delete can be taken back in these with Ctrl+Z, even when a cell or a shape is selected.
_HAVE_UNDO = {"winword", "excel", "powerpnt", "onenote", "notepad", "wordpad", "write", "mspaint", "code", "soffice", "notepad++"}
START = "start menu"
_DIALOG = "#32770"  # the window class of Windows' own dialogs, the Run box among them

_DESTRUCTIVE = re.compile(
    r"\b(?:format(?:\.com)?\s+[a-z]:|del(?:ete)?\s.*(?:/s|\*)|erase\s.*(?:/s|\*)|rd\s+/s|rmdir\s+/s|rm\s+-[a-z]*[rf]|"
    r"remove-item\b.*-(?:r|fo)|diskpart|clean\s+all|cipher\s+/w|vssadmin|wbadmin\s+delete|bcdedit|bootrec|"
    r"reg(?:\.exe)?\s+delete|takeown|icacls|net\s+(?:user|localgroup)|schtasks|sc\s+(?:delete|stop|config)|"
    r"set-mppreference|add-mppreference|disable-\w*(?:defender|firewall)|netsh\s+(?:advfirewall|firewall)|"
    r"invoke-expression|iex\b|downloadstring|downloadfile|invoke-webrequest|curl\b.*\|\s*\w*sh|certutil|bitsadmin|mshta|"
    r"regsvr32|rundll32|-enc(?:odedcommand)?\b|frombase64string|shutdown|stop-computer|mkfs|dd\s+if=|taskkill|wmic)", re.I)
_SECURITY = re.compile(
    r"real-?time protection|virus|threat|defender|firewall|tamper protection|smartscreen|user account control|bitlocker|"
    r"ransomware|core isolation|memory integrity|developer mode|remote desktop|windows security|वायरस|सुरक्षा|फ़?ायरवॉल|"
    r"વાયરસ|સુરક્ષા|ફાયરવોલ", re.I)
_MESSAGE_BOX = re.compile(r"\b(?:message|messages|reply|replies|comment|chat|write to|say something)\b|संदेश|मैसेज|जवाब|टिप्पणी|સંદેશ|મેસેજ|જવાબ|ટિપ્પણી", re.I)
_SEARCH_BOX = re.compile(r"search|find|खोज|सर्च|ढूंढ|શોધ|સર્ચ", re.I)
FILE_BOX = re.compile(r"file ?name|(?:फ़ा|फा)इल (?:का )?नाम|ફાઇલ(?:નું)? નામ", re.I)

# Documents, pictures, music and films only show something when opened. Anything
# else may start a program, and new kinds of those keep appearing, so the list is
# of what is harmless and not of what is dangerous.
_DOCUMENTS = frozenset(
    [".txt", ".text", ".md", ".rtf", ".pdf", ".doc", ".docx", ".odt", ".xls", ".xlsx", ".ods", ".csv", ".tsv", ".ppt", ".pptx", ".pps", ".ppsx", ".odp", ".epub", ".tex", ".srt", ".log", ".ics", ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".heic", ".heif", ".tif", ".tiff", ".svg", ".ico", ".psd", ".ai", ".xcf", ".kra", ".fig", ".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".oga", ".wma", ".opus", ".amr", ".mid", ".midi", ".mp4", ".mkv", ".avi", ".mov", ".wmv", ".webm", ".m4v", ".3gp", ".mpg", ".mpeg", ".flv", ".zip", ".rar", ".7z", ".c", ".h", ".cpp", ".cc", ".hpp", ".cs", ".java", ".kt", ".go", ".rs", ".css", ".json", ".sql", ".yaml", ".yml", ".toml", ".ipynb"])


def is_document(name: str) -> bool:
    return PurePath(name).suffix.lower() in _DOCUMENTS


# Nothing on the computer changes, so careful mode need not ask about these.
ONLY_LOOKING = {"tell", "say", "wait", "scroll", "point_at", "show_numbers", "hide_numbers", "undo", "show_panel", "teach",
                "set_language", "dictation", "repeat", "run_routine", "save_routine", "record_routine", "calculate", "read_aloud", "remind",
                "cancel_reminders"}  # fmt: skip


def judge(action: Action, situation: Situation, careful: bool = False) -> Verdict:
    """The rule that applies to a step. The strictest one wins."""
    verdict = _judge(action, situation)
    if verdict.risk is Risk.SAFE and careful and action.name not in ONLY_LOOKING:
        return Verdict(Risk.CONFIRM, "ask_every_step", {"what": situation.description or str(action)})
    return verdict


def _judge(action: Action, at: Situation) -> Verdict:
    name = action.name
    if name == "power":
        if action["command"] not in ("shutdown", "restart", "signout"):
            return SAFE
        if action["command"] == "shutdown" and (seconds := action.get("seconds")):
            return Verdict(Risk.CONFIRM, "ask_shutdown_later", {"seconds": seconds})
        return Verdict(Risk.CONFIRM, f"ask_{action['command']}")
    if name == "empty_bin":
        return Verdict(Risk.CONFIRM, "ask_empty_bin")
    if name == "write_message" and at.origin == AI:
        return Verdict(Risk.CONFIRM, "ask_write_message", {"text": _both_ends(action["text"], 300)})
    if name == "save_as" and at.origin == AI and PurePath(action["name"]).suffix and not is_document(action["name"]):
        return Verdict(Risk.BLOCK, "blocked_program")
    if name == "close_window" and action.get("name") == "all":
        return Verdict(Risk.CONFIRM, "ask_close_all", {"count": at.window_count})
    if name == "delete_file":
        count = action.get("count", 0)
        return Verdict(Risk.CONFIRM, "ask_delete_folder" if count else "ask_delete", {"name": action["name"], "count": count})
    if name == "delete_routine":
        return Verdict(Risk.CONFIRM, "ask_routine_delete", {"name": action["name"]})
    if name == "open_url":
        return _judge_address(action["url"], at)
    if name == "open_file" and not is_document(action["name"]):
        return Verdict(Risk.CONFIRM, "ask_open_program", {"name": action["name"]})
    if name == "rename_file" and at.origin == AI and not is_document(action["new_name"]) and PurePath(action["new_name"]).suffix:
        return Verdict(Risk.BLOCK, "blocked_program")

    if name in ("click", "click_at", "press_keys", "type_text", "clear_text"):
        if at.origin == AI and (closed := _closed_to_ai(at)):
            return Verdict(Risk.BLOCK, closed)
        if name in ("type_text", "clear_text"):
            return _judge_typing(action, at)
        if name == "press_keys":
            return _judge_keys(action["keys"], action.get("count", 1), at)
        return _judge_click(action, at)
    return SAFE


# --- Typing ----------------------------------------------------------------------------------------


def _judge_typing(action: Action, at: Situation) -> Verdict:
    text, control, window = str(action.get("text", "")), at.control, at.window
    if is_private(control):
        if at.origin == AI:
            return Verdict(Risk.BLOCK, "blocked_password")
        return Verdict(Risk.CONFIRM, "ask_password")
    if runs_commands(window, control, at.around):  # the AI never gets this far
        if _DESTRUCTIVE.search(text) or "\n" in text:
            return Verdict(Risk.CONFIRM, "ask_command", {"text": _both_ends(text)})
        return SAFE
    if at.origin == AI and action.name == "type_text":
        if control is not None and (FILE_BOX.search(control.name) or control.key in ("FileNameControlHost", "1001", "1148")
                                    or (window is not None and window.kind == _DIALOG)):
            # A script saved in the right place runs by itself at the next start.
            if re.search(r"[\\/:%]", text) or (PurePath(text.strip(' "')).suffix and not is_document(text.strip(' "'))):
                return Verdict(Risk.BLOCK, "blocked_program")
        if window is not None and window.app in BROWSERS:
            if _in_page(at) is False:
                return Verdict(Risk.BLOCK, "blocked_address_bar", try_again=True)
            if (page := _page(window)) not in at.allowed:
                # A page can read every letter as it is typed, so there is no sending to wait for.
                return Verdict(Risk.CONFIRM, "ask_write_page", {"app": _site(window), "text": _both_ends(text, 160)}, remember=page)
    if "\n" in text and _sends_on_enter(window, control):
        return Verdict(Risk.CONFIRM, "ask_send", {"app": _site(window)})
    return SAFE


def _both_ends(text: str, longest: int = 200) -> str:
    """Long text shortened in the middle, so that nothing can hide at its end."""
    text = " ⏎ ".join(line.strip() for line in text.splitlines()) if "\n" in text else text
    text = re.sub(r"\s{3,}", " … ", text)
    half = longest // 2
    return text if len(text) <= longest else f"{text[:half]} … ({len(text) - 2 * half}) … {text[-half:]}"


# --- Keys ----------------------------------------------------------------------------------------------

# What the AI may press without asking, besides what is judged below.
_HARMLESS_KEYS = frozenset(
    ["enter", "escape", "tab", "shift+tab", "space", "backspace", "delete", "up", "down", "left", "right", "home", "end", "pageup", "pagedown", "insert", "menu", "f2", "f3", "f5", "f6", "f11", "f12", "ctrl+enter", "alt+s", "ctrl+a", "ctrl+b", "ctrl+c", "ctrl+d", "ctrl+e", "ctrl+f", "ctrl+h", "ctrl+i", "ctrl+k", "ctrl+n", "ctrl+p", "ctrl+s", "ctrl+t", "ctrl+u", "ctrl+w", "ctrl+x", "ctrl+y", "ctrl+z", "ctrl+shift+s", "ctrl+shift+t", "ctrl+shift+z", "ctrl+home", "ctrl+end", "ctrl+tab", "ctrl+shift+tab", "ctrl+plus", "ctrl+=", "ctrl+-", "ctrl+0", "ctrl+backspace", "ctrl+delete", "ctrl+left", "ctrl+right", "ctrl+up", "ctrl+down", "ctrl+pageup", "ctrl+pagedown", "shift+home", "shift+end", "shift+left", "shift+right", "shift+up", "shift+down", "shift+enter", "ctrl+shift+home", "ctrl+shift+end", "ctrl+shift+left", "ctrl+shift+right", "alt+left", "alt+right", "shift+delete", "playpause", "nexttrack", "previoustrack", "stoptrack", "volumeup", "volumedown", "volumemute"])
_NEVER_FOR_AI = {"win", "ctrl+escape", "ctrl+v", "shift+insert", "ctrl+shift+v", "ctrl+shift+escape", "ctrl+alt+delete", "ctrl+shift+enter",
                 "alt+f2"}  # fmt: skip


def _judge_keys(keys: str, count: int, at: Situation) -> Verdict:
    window, control = at.window, at.control
    program = window.app if window else ""
    in_text = control is not None and (control.role in ("text box", "document") or "write" in control.can)
    if at.origin == AI:
        if keys in _NEVER_FOR_AI or keys.startswith("win+"):
            return Verdict(Risk.BLOCK, "blocked_keys", {"keys": shown(keys)}, try_again=True)
        if keys not in _HARMLESS_KEYS and not (re.fullmatch(r"ctrl\+[1-9]", keys)):
            return Verdict(Risk.CONFIRM, "ask_keys", {"keys": shown(keys)})
    if keys == "shift+delete" and not in_text:
        return Verdict(Risk.CONFIRM, "ask_delete_forever")
    if keys in ("delete", "ctrl+d") and not in_text:
        # Ctrl+D is a bookmark in a browser and deletes in Explorer.
        may_delete = keys == "delete" or program in ("explorer", "photos", *_CHAT_PROGRAMS)
        can_undo = program in _HAVE_UNDO and (control is None or control.area == "window")
        if may_delete and not can_undo:
            label = control.name if control and control.name else ""
            if count > 1:
                return Verdict(Risk.CONFIRM, "ask_delete_many", {"count": count})
            return Verdict(Risk.CONFIRM, "ask_delete" if label else "ask_delete_selected", {"name": label})
    if keys in ("enter", "ctrl+enter", "alt+s"):
        return _judge_enter(keys, at)
    if keys == "space" and control is not None and control.role in ("button", "split button", "checkbox", "menu item"):
        return _judge_label(control, at)
    return SAFE


def _judge_enter(keys: str, at: Situation) -> Verdict:
    window, control = at.window, at.control
    if runs_commands(window, control, at.around):
        return Verdict(Risk.CONFIRM, "ask_command", {"text": _both_ends(at.typed) or "?"}) if _DESTRUCTIVE.search(at.typed) else SAFE
    if control is not None and control.role in ("button", "split button", "link", "menu item", "checkbox"):
        return _judge_label(control, at)
    if control is not None and control.role in ("list item", "tree item", "row", "custom") and (
            control.area == "desktop" or (window is not None and window.app == "explorer")):
        return _judge_opening(control, at)
    if _sends_on_enter(window, control):
        return Verdict(Risk.CONFIRM, "ask_send", {"app": _site(window)})
    if keys != "enter":
        return SAFE
    if window is not None and window.app in BROWSERS and control is not None and control.role in ("text box", "dropdown") and _in_page(at) is not False:
        # In a form, Enter presses its button.
        if risky := next((r for b in _buttons_after(control, at) if (r := _judge_label(b, at)).risk is not Risk.SAFE), None):
            return risky
        if at.origin == AI and not _SEARCH_BOX.search(f"{control.name} {control.key}"):
            return Verdict(Risk.CONFIRM, "ask_submit", {"app": _site(window)})
    return SAFE


def _buttons_after(control: Control, at: Situation) -> list[Control]:
    """The next few buttons of the same form, in reading order."""
    x, y = control.rect.center
    later = [c for c in at.around() if c.role in ("button", "split button") and c.enabled and c.rect.area
             and (c.rect.center[1] > y + control.rect.height // 2 or (abs(c.rect.center[1] - y) <= control.rect.height and c.rect.center[0] > x))
             and c.rect.center[1] - y < 700]
    return sorted(later, key=lambda c: (c.rect.center[1] // 12, c.rect.x))[:3]


# --- Clicking ---------------------------------------------------------------------------------------------


def _judge_click(action: Action, at: Situation) -> Verdict:
    control = at.control
    if control is None:
        return SAFE if at.origin == PERSON else Verdict(Risk.CONFIRM, "ask_unknown_spot", {"what": at.description})
    if action.get("count", 1) > 1 and (control.area == "desktop" or (at.window is not None and at.window.app == "explorer")):
        if (opening := _judge_opening(control, at)).risk is not Risk.SAFE:
            return opening
    if action.name == "click_at" and (not control.name.strip() or control.role not in _NAMED_THINGS):
        # The page itself is always under the point, so that says nothing.
        return SAFE if at.origin == PERSON else Verdict(Risk.CONFIRM, "ask_unknown_spot", {"what": at.description})
    return _judge_label(control, at)


_NAMED_THINGS = {"button", "split button", "link", "menu item", "checkbox", "radio button", "tab", "list item", "tree item", "dropdown", "text box"}
_JUST_CONFIRMS = {"ok", "yes", "confirm", "continue", "proceed", "apply", "हाँ", "हां", "ठीक है", "ठीक", "जारी रखें", "पुष्टि करें", "હા", "ઠીક છે", "ઠીક",
                  "ચાલુ રાખો", "આગળ વધો", "પુષ્ટિ કરો", "ઓકે", "ओके"}  # fmt: skip


def _judge_label(control: Control, at: Situation) -> Verdict:
    """What pressing this would do, going by what it is called."""
    label = " ".join(control.name.replace("&", "").split())
    if not label and control.role in ("button", "split button", "menu item") and at.origin != PERSON:
        return Verdict(Risk.CONFIRM, "ask_unknown_button")
    program = at.window.app if at.window else ""
    in_windows = program in (START, "explorer", "") or control.area in ("taskbar", "desktop")
    in_dialog = (at.window is not None and at.window.kind == _DIALOG) or control.area == "popup"
    risk = label_risk(label, control.role, from_ai=at.origin == AI, in_windows=in_windows, in_dialog=in_dialog)
    if risk:
        return Verdict(Risk.CONFIRM, risk, {"name": label[:90], "app": _site(at.window)})
    if control.role in ("button", "split button") and words_of(label) in _CONFIRMING:
        # "OK" says nothing by itself. What it agrees to stands beside it.
        texts = [c.name for c in at.around() if c.role in ("text", "document", "window", "pane", "group", "title bar") and 8 < len(c.name) < 400
                 and (not in_dialog or c.area == control.area)] if in_dialog or program not in BROWSERS else []
        for text in texts:
            if label_risk(text, "sentence", from_ai=at.origin == AI):
                return Verdict(Risk.CONFIRM, "ask_dialog", {"name": label, "text": _both_ends(text, 160)})
    return SAFE


_CONFIRMING = {words_of(w) for w in _JUST_CONFIRMS}


def _judge_opening(control: Control, at: Situation) -> Verdict:
    """Opening a file by double click or Enter. Windows hides the endings of files,
    so a name without one may be a program."""
    if at.origin == PERSON or is_document(control.name):
        return SAFE
    return Verdict(Risk.CONFIRM, "ask_open_program", {"name": control.name[:90] or "?"})


# --- Places ------------------------------------------------------------------------------------------------


def _closed_to_ai(at: Situation) -> str:
    """Where the AI may not do anything, because a few letters there can run any program."""
    window, control = at.window, at.control
    if window is None:
        return ""
    if _is_security_screen(window, control):
        return "blocked_security"
    if window.app == START or window.app in _MANAGERS or runs_commands(window, control, at.around):
        return "blocked_place"
    if window.app == "explorer" and control is not None and control.role in ("text box", "dropdown"):
        return "blocked_place"  # its address bar starts programs as well. There are actions for files
    return ""


def runs_commands(window: Window | None, control: Control | None = None, around: Callable[[], Iterable[Control]] = tuple) -> bool:
    """A terminal, the Run box, or the terminal inside an editor."""
    if window is None:
        return False
    if window.app in TERMINALS:
        return True
    if window.app == "explorer" and window.kind == _DIALOG:
        return any(c.role in ("text box", "dropdown") for c in ([control] if control else [])) or any(
            c.role in ("text box", "dropdown") for c in around())
    if window.app == "explorer" and window.title in ("Run", "रन", "રન"):
        return True
    return window.app not in BROWSERS and control is not None and control.role in ("text box", "document", "custom") and bool(
        _CONSOLE.search(control.name))


def _is_security_screen(window: Window, control: Control | None) -> bool:
    if window.app in ("sechealthui", "windows security", "useraccountcontrolsettings", "consent", "credentialuibroker"):
        return True
    return window.app in ("systemsettings", "settings", "mmc", "control", "सेटिंग्स", "सेटिंग", "સેટિંગ્સ", "સેટિંગ") and bool(
        _SECURITY.search(f"{window.title} {control.name if control else ''}"))


def _sends_on_enter(window: Window | None, control: Control | None = None) -> bool:
    if window is None:
        return False
    if window.app in _CHAT_PROGRAMS or (window.app in BROWSERS and bool(_CHAT_SITES.search(window.title))):
        return True
    return control is not None and control.role in ("text box", "document") and bool(_MESSAGE_BOX.search(control.name))


def _in_page(at: Situation) -> bool | None:
    """Whether the box belongs to the web page, and not to the browser around it. None if unknown."""
    if at.control is None or not at.control.rect.area:
        return None
    pages = [c for c in at.around() if c.role == "document" and c.rect.area]
    if not pages:
        return None
    return any(page.rect.contains(*at.control.rect.center) for page in pages)


def _page(window: Window) -> str:
    """The page as far as its title tells, without counters such as "(3)"."""
    return "page:" + re.sub(r"[\d()\[\]•*]+", "", window.title).strip().lower()


def _site(window: Window | None) -> str:
    if window is None:
        return "?"
    if window.app in BROWSERS:
        if site := _CHAT_SITES.search(window.title):
            return site.group().strip(" /").title()
        # Edge: "Registration and 1 more page - Profile 1 - Microsoft Edge"
        page = re.sub(r"\s+and \d+ more pages?$", "", re.sub(r"\s+-\s+(?:Profile \d+|Personal|Work|InPrivate)$", "", window.title.rsplit(" - ", 1)[0]))
        return page[:60] or window.app
    return window.title.rsplit(" - ", 1)[-1][:40] or window.app


# --- Addresses ------------------------------------------------------------------------------------------------

_KNOWN_HOSTS = {urlsplit(address).hostname for address, _ in SITES.values()} | {
    urlsplit(address.format("")).hostname for address in SEARCH.values()}


def is_proper_address(url: str) -> bool:
    """An ordinary web address, which every program reads the same way.

    A browser takes "\\\\" for "/", a quotation mark can end the address and begin
    something else, and "user@" makes one site look like another.
    """
    if len(url) > 2000 or re.search(r'[\s"<>\\^`{|}\x00-\x20\x7f]', url):
        return False
    try:
        parts = urlsplit(url)
        host = parts.hostname or ""
    except ValueError:
        return False
    return parts.scheme in ("http", "https") and ("." in host.strip(".") or host == "localhost") and "@" not in parts.netloc


def _judge_address(url: str, at: Situation) -> Verdict:
    if not is_proper_address(url):
        return Verdict(Risk.BLOCK, "blocked_address")
    if at.origin != AI:
        return SAFE
    # An address can carry information away inside itself, and a well-known site can
    # pass it on, so only its plain pages open without a question.
    parts = urlsplit(url)
    if parts.hostname in _KNOWN_HOSTS and not parts.query and not parts.fragment and len(parts.path) <= 60 and not parts.port:
        return SAFE
    return Verdict(Risk.CONFIRM, "ask_address", {"host": parts.hostname, "url": _both_ends(url, 240)})
