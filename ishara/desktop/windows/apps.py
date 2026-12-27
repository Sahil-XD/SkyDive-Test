"""Finding and starting installed programs."""

from __future__ import annotations

import logging
import os
import threading
import time
from dataclasses import dataclass

from ...language import names
from ...language.text import name_similarity, normalize
from ..base import Window
from . import api, shell
from .toplevel import program_path

log = logging.getLogger(__name__)

# How to start the parts of Windows that everyone has, in case the app list
# names them differently in the person's display language.
_BUILT_IN = {
    "notepad": "notepad.exe", "calculator": "calc.exe", "paint": "mspaint.exe", "file explorer": "explorer.exe",
    "command prompt": "cmd.exe", "windows powershell": "powershell.exe", "task manager": "taskmgr.exe",
    "control panel": "control.exe", "snipping tool": "snippingtool.exe", "camera": "microsoft.windows.camera:",
    "clock": "ms-clock:", "microsoft store": "ms-windows-store:", "photos": "ms-photos:", "terminal": "wt.exe",
    "on-screen keyboard": "osk.exe", "magnifier": "magnify.exe", "narrator": "narrator.exe",
    "whatsapp": "whatsapp:", "calendar": "outlookcal:",
}
# Program file names that differ from the app's name.
_PROGRAMS = {
    "google chrome": ("chrome",), "microsoft edge": ("msedge",), "firefox": ("firefox",), "word": ("winword",),
    "excel": ("excel",), "powerpoint": ("powerpnt",), "outlook": ("outlook", "olk"),
    "visual studio code": ("code",), "file explorer": ("explorer",), "command prompt": ("cmd",),
    "windows powershell": ("powershell", "pwsh"), "terminal": ("windowsterminal",), "task manager": ("taskmgr",),
    "paint": ("mspaint",), "calculator": ("calculatorapp", "calculator", "win32calc", "calc"),
    "snipping tool": ("snippingtool",), "vlc media player": ("vlc",), "microsoft teams": ("ms-teams", "teams"),
    "zoom": ("zoom",), "photos": ("photos", "microsoft.photos"), "control panel": ("control",),
    "notepad": ("notepad",), "settings": ("systemsettings", "settings"),
}
BROWSER_PROGRAMS = {"google chrome": "chrome.exe", "microsoft edge": "msedge.exe", "firefox": "firefox.exe"}
# Opening one of these means a fresh document, not whatever was already open.
FRESH = {"notepad", "word", "excel", "powerpoint", "paint", "command prompt", "terminal"}


@dataclass(frozen=True)
class App:
    name: str
    target: str  # what to hand to Windows to start it


def _installed() -> list[App]:
    items = shell.application().NameSpace("shell:AppsFolder").Items()
    return [App(item.Name, "shell:AppsFolder\\" + item.Path) for item in (items.Item(i) for i in range(items.Count))]


class Apps:
    def __init__(self) -> None:
        self._apps: list[App] = []
        self._read_at = 0.0
        self._lock = threading.Lock()

    def refresh(self) -> list[App]:
        """Read the same list the Start menu shows."""
        with self._lock:
            found = []
            try:
                found = shell.run(_installed)
            except (OSError, AttributeError) as exc:
                log.warning("could not read the app list: %s", exc)
            if found:
                self._apps = found
            self._read_at = time.monotonic()
            return self._apps

    def find(self, wanted: str) -> App | None:
        """The installed app someone means, or None."""
        known = names.find_app(wanted)
        for attempt in range(2):
            apps = self._apps or self.refresh()
            if best := self._best(apps, known or wanted, exact_only=False):
                return best
            if known in _BUILT_IN and (not (target := _BUILT_IN[known]).endswith(":") or api.opens_links(target)):
                return App(names.written(known), target)
            if attempt == 0 and time.monotonic() - self._read_at > 20:
                self.refresh()  # perhaps it was installed a moment ago
            else:
                break
        return None

    @staticmethod
    def _best(apps: list[App], wanted: str, exact_only: bool) -> App | None:
        words = normalize(wanted).split()
        ranked = []
        for app in apps:
            name = normalize(app.name)
            if name.startswith(("uninstall ", "remove ")) or name.endswith((" help", " readme", " manual", " documentation")):
                continue
            score = name_similarity(wanted, name)
            have = name.split()
            if score < 1 and words and all(word in have for word in words):
                # "photoshop" for "Adobe Photoshop 2026". Fewer extra words is better.
                score = max(score, 0.93 - 0.02 * (len(have) - len(words)))
            ranked.append((score, -len(name), app))
        if not ranked:
            return None
        score, _, app = max(ranked, key=lambda r: r[:2])
        return app if score >= 0.8 else None

    def start(self, app: App) -> bool:
        return api.shell_open(app.target)


def window_score(window: Window, wanted: str) -> float:
    """How well an open window fits a name such as "chrome" or "my report"."""
    known = names.find_app(wanted)
    if known and window.app in _PROGRAMS.get(known, (known, known.replace(" ", ""))):
        return 1.0
    program = window.app or program_path(window.pid)
    score = max(name_similarity(known or wanted, program), 0.95 * name_similarity(known or wanted, window.title))
    words, title = normalize(wanted).split(), normalize(window.title).split()
    title += [os.path.splitext(word)[0] for word in title]  # "report.txt - Notepad" is "report"
    if words and all(word in title for word in words):
        score = max(score, 0.9)
    # Titles usually end with the program: "Report - Word"
    ending = window.title.rsplit(" - ", 1)[-1]
    return max(score, 0.95 * name_similarity(known or wanted, ending))
