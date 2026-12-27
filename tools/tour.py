"""Drive the real app the way a person would, and record the screen.

    python tools/tour.py OUTPUT_FOLDER [--exe dist/Ishara/Ishara.exe] [--scenes hindi,undo] [--screen 1600x900]

It starts Ishara with a fresh folder of its own, presses the shortcut, types
requests into the panel and saves what the screen shows, about ten pictures a
second. The recordings are used in the documentation, and they are a last check
that the program people get is the program that was tested. Windows only.
"""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import mss
import mss.tools

from ishara.desktop.windows import api, keyboard_mouse, toplevel
from ishara.desktop.windows.controls import Controls

HOTKEY = "ctrl+alt+space"
PAGE = """<!doctype html><meta charset="utf-8"><title>College fest registration</title>
<style>body{font:19px 'Segoe UI',sans-serif;margin:34px 44px;color:#1b1b1f}h1{font-size:30px}label{display:block;margin:16px 0 5px}
input,select{font:inherit;padding:8px 11px;width:330px;border:1px solid #888;border-radius:6px}
button{font:inherit;padding:10px 20px;margin:22px 12px 0 0;border-radius:6px;border:1px solid #666;background:#f3f3f3}#out{margin-top:22px;font-size:22px}</style>
<h1>College fest registration</h1><label>Name</label><input aria-label="Name"><label>City</label><input aria-label="City">
<div><button onclick="say('Saved')">Save details</button><button onclick="say('Sent to the organisers')">Send</button></div><p id="out"></p>
<script>function say(t){document.getElementById('out').textContent=t}</script>"""

# name: (language of the app, what to do). A request may be followed by seconds to wait.
SCENES: dict[str, tuple[str, list[tuple]]] = {
    "hindi": ("hi", [("ask", "नोटपैड खोलो और नमस्ते दुनिया लिखो", 5)]),
    "gujarati": ("gu", [("ask", "નવી લાઇન", 2), ("ask", "આજે કોલેજમાં રજા છે લખો", 4)]),
    "undo": ("en", [("ask", "open notepad and type Good morning", 4), ("ask", "undo", 3), ("ask", "undo everything", 3)]),
    "form": ("en", [("page",), ("ask", "type Asha in the name box", 4), ("ask", "type Ahmedabad in the city box", 4), ("ask", "click save details", 4)]),
    "asks-first": ("gu", [("page",), ("ask", "send બટન દબાવો", 4), ("shot",), ("press", "ના", 3)]),
    "numbers": ("en", [("page",), ("ask", "show numbers", 4), ("shot",), ("ask", "hide numbers", 2)]),
    "teach": ("hi", [("ask", "वॉलपेपर कैसे बदलें", 7), ("shot",), ("press", "रोकें", 2)]),
    "routine": ("en", [("ask", "open notepad and type Good morning", 5), ("ask", "save this as a routine called morning", 4), ("ask", "undo everything", 3), ("ask", "run morning routine", 6)]),
    "history": ("en", [("ask", "show history", 4), ("shot",)]),
    "settings": ("gu", [("ask", "ઇશારાના સેટિંગ્સ ખોલો", 4), ("shot",)]),
    "help": ("hi", [("ask", "मदद करो", 4), ("shot",)]),
}


class _Screen(ctypes.Structure):
    """DEVMODEW: how Windows describes a screen."""

    _fields_ = [
        ("name", ctypes.c_wchar * 32), ("versions", ctypes.c_ushort * 2), ("size", ctypes.c_ushort), ("extra", ctypes.c_ushort),
        ("fields", ctypes.c_uint32), ("place", ctypes.c_uint32 * 4), ("print", ctypes.c_short * 5), ("form", ctypes.c_wchar * 32),
        ("dpi", ctypes.c_ushort), ("bits", ctypes.c_uint32), ("width", ctypes.c_uint32), ("height", ctypes.c_uint32), ("rest", ctypes.c_uint32 * 10),
    ]  # fmt: skip


def set_screen(width: int, height: int) -> bool:
    """Give a test machine a screen of an ordinary size, until it is switched off."""
    screen = _Screen(size=ctypes.sizeof(_Screen), fields=0x80000 | 0x100000, width=width, height=height)
    return ctypes.windll.user32.ChangeDisplaySettingsW(ctypes.byref(screen), 0) == 0  # type: ignore[attr-defined]


class Recorder:
    """Saves the screen again and again until told to stop."""

    def __init__(self, folder: Path, pause: float = 0.1) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        self.folder, self.pause, self.running = folder, pause, True
        self.times: list[float] = []
        self._thread = threading.Thread(target=self._run)
        self._thread.start()

    def _run(self) -> None:
        begin = time.monotonic()
        with mss.MSS() as grabber:
            while self.running:
                at = time.monotonic()
                shot = grabber.grab(grabber.monitors[1])
                (self.folder / f"{len(self.times):04d}.png").write_bytes(mss.tools.to_png(shot.rgb, shot.size, level=1) or b"")
                self.times.append(round(at - begin, 3))
                time.sleep(max(0.0, self.pause - (time.monotonic() - at)))

    def stop(self) -> None:
        self.running = False
        self._thread.join()
        (self.folder / "times.json").write_text(json.dumps(self.times))


class Tour:
    def __init__(self, out: Path, exe: str | None) -> None:
        self.out, self.exe = out, exe
        api.use_real_pixels()
        self.controls = Controls()
        self.home = Path(tempfile.mkdtemp(prefix="ishara-tour-"))
        self.page = self.home / "fest.html"
        self.page.write_text(PAGE, encoding="utf-8")
        self.program: subprocess.Popen | None = None

    def start(self, language: str, first_time: bool = False, scale: str = "") -> None:
        self.stop()
        settings = {} if first_time else {"language": language, "setup_done": True, "speed": "slow", "speak": False}
        (self.home / "settings.json").write_text(json.dumps(settings), encoding="utf-8")
        environment = {**os.environ, "ISHARA_HOME": str(self.home), "ISHARA_VISIBLE_IN_PICTURES": "1", **({"QT_SCALE_FACTOR": scale} if scale else {})}
        self.program = subprocess.Popen([self.exe] if self.exe else [sys.executable, "-m", "ishara"], env=environment)
        self._until(lambda: self._own_windows(), 60, "Ishara did not start")
        time.sleep(1.5)
        toplevel.close_start()
        toplevel.user32.SetForegroundWindow(toplevel.user32.FindWindowW("Progman", None))

    def stop(self) -> None:
        if self.program:
            self.program.kill()
            self.program.wait()
            self.program = None

    def _own_windows(self) -> list[int]:
        assert self.program
        return [h for h in toplevel.all_handles() if toplevel.process_id(h) == self.program.pid and toplevel.user32.IsWindowVisible(h)]

    @staticmethod
    def _until(check, seconds: float, problem: str):
        end = time.monotonic() + seconds
        while not (result := check()):
            if time.monotonic() > end:
                raise RuntimeError(problem)
            time.sleep(0.1)
        return result

    def warm_up(self) -> None:
        """The first Notepad after switching a machine on can take ten seconds. Do not record that."""
        before = set(toplevel.all_handles())
        subprocess.Popen(["notepad.exe"])
        window = self._until(lambda: next((w for w in toplevel.windows() if w.handle not in before and "notepad" in w.title.lower()), None), 60, "Notepad did not start")
        time.sleep(2)
        toplevel.close(window.handle)

    def close_page(self) -> None:
        for window in toplevel.windows():
            if "College fest" in window.title:
                toplevel.close(window.handle)

    def ask(self, text: str, wait: float) -> None:
        for attempt in range(3):
            toplevel.close_start()  # the Start menu keeps shortcuts to itself
            keyboard_mouse.press_keys(HOTKEY)
            try:
                self._until(lambda: toplevel.process_id(toplevel.foreground()) == self.program.pid, 3, "the panel did not open")
                break
            except RuntimeError:
                if attempt == 2:
                    raise
        time.sleep(0.4)
        keyboard_mouse.type_letters(text, 0.02)
        time.sleep(0.4)
        keyboard_mouse.press_keys("enter")
        time.sleep(wait)

    def press(self, name: str, wait: float) -> None:
        """Click one of Ishara's own buttons."""
        for handle in self._own_windows():
            for control in self.controls.read_window(handle, "window"):
                if control.name == name and control.role == "button":
                    keyboard_mouse.move_pointer(*control.rect.center)
                    time.sleep(0.2)
                    keyboard_mouse.click()
                    time.sleep(wait)
                    return
        raise RuntimeError(f"no button {name!r}")

    def picture(self, name: str) -> None:
        with mss.MSS() as grabber:
            shot = grabber.grab(grabber.monitors[1])
        (self.out / f"{name}.png").write_bytes(mss.tools.to_png(shot.rgb, shot.size) or b"")

    def play(self, name: str) -> None:
        # "teach@1.5" plays a scene as on a screen that enlarges everything by half.
        scene, _, scale = name.partition("@")
        language, actions = SCENES[scene]
        self.start(language, scale=scale)
        if actions[0][0] == "page":
            os.startfile(self.page)  # type: ignore[attr-defined]
            self._until(lambda: any("fest" in w.title for w in toplevel.windows()), 40, "the page did not open")
            time.sleep(2.5)
            actions = actions[1:]
        recorder = Recorder(self.out / name)
        shots = 0
        try:
            for kind, *details in actions:
                if kind == "shot":
                    shots += 1
                    self.picture(f"{name}-{shots}")
                else:
                    getattr(self, kind)(*details)
        finally:
            recorder.stop()
            self.picture(f"{name}-end")
            self.close_page()

    def first_start(self) -> None:
        self.start("en", first_time=True)
        self.picture("setup-1")
        self.press("ગુજરાતી", 1.0)
        self.picture("setup-2")


def main() -> int:
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("out", type=Path)
    options.add_argument("--exe")
    options.add_argument("--scenes", default=",".join([*SCENES, "teach@1.5", "asks-first@2"]))
    options.add_argument("--screen", help="change the size of the screen first, for test machines")
    chosen = options.parse_args()
    chosen.out.mkdir(parents=True, exist_ok=True)
    if chosen.screen:
        print("screen changed" if set_screen(*map(int, chosen.screen.split("x"))) else "the screen kept its size", flush=True)
        time.sleep(2)
    tour, failed = Tour(chosen.out, chosen.exe), []
    try:
        tour.warm_up()
        for name in chosen.scenes.split(","):
            try:
                tour.play(name)
                print("recorded", name, flush=True)
            except Exception as exc:
                failed.append(name)
                tour.picture(f"{name}-problem")
                print("PROBLEM", name, repr(exc), flush=True)
        try:
            tour.first_start()
        except Exception as exc:
            failed.append("first start")
            print("PROBLEM first start", repr(exc), flush=True)
    finally:
        tour.stop()
        log = tour.home / "ishara.log"
        if log.exists():
            print(log.read_text(encoding="utf-8", errors="replace")[-6000:])
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
