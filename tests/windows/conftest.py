"""Tests in this folder drive a real Windows desktop. They open and close
programs, so run them on a test machine or when you are not using the computer:

    python -m pytest tests/windows -v
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

if sys.platform != "win32":
    collect_ignore_glob = ["*"]

OUTPUT = Path("test-output/windows")
_computer = None


@pytest.fixture(scope="session")
def desktop():
    global _computer
    from ishara.desktop.windows.desktop import WindowsDesktop

    OUTPUT.mkdir(parents=True, exist_ok=True)
    _computer = WindowsDesktop()
    for window in _computer.windows():
        _computer.set_window_state(window, "minimize")
    yield _computer
    _computer.close_all()


@pytest.fixture(autouse=True)
def quiet_stage():
    """The test machine opens a window about Linux on its own, at any moment."""
    subprocess.run(["taskkill", "/f", "/im", "wsl.exe"], capture_output=True, check=False)


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item):
    """Leave a picture of the screen after every test, for people to look at."""
    try:
        return (yield)
    finally:
        if _computer:
            name = "".join(c if c.isalnum() or c in "-_" else "-" for c in item.name)[:90]
            _computer.save_picture(OUTPUT / f"{name}.png")


def forget_notepad() -> None:
    """Close Notepad and drop what it would bring back next time."""
    kill("notepad.exe")
    state = Path(os.environ["LOCALAPPDATA"]) / "Packages/Microsoft.WindowsNotepad_8wekyb3d8bbwe/LocalState"
    for name in ("TabState", "WindowState"):
        shutil.rmtree(state / name, ignore_errors=True)


@pytest.fixture
def notepad(desktop):
    forget_notepad()
    opened = desktop.open_app("notepad")
    assert opened.window, "Notepad did not open"
    yield opened.window
    forget_notepad()


PAGE = """<!doctype html><meta charset="utf-8"><title>Ishara test page</title>
<style>body{font:18px sans-serif;margin:24px} input,button{font:inherit;margin:4px} .tall{height:2500px}</style>
<h1>Test page</h1>
<p><a href="#one" onclick="say('first link')">First link</a> <a href="#two" onclick="say('contact')">Contact us</a></p>
<label>Name <input aria-label="Name" id="name"></label>
<button onclick="say('saved ' + document.getElementById('name').value)">Save details</button>
<label><input type="checkbox" onchange="say('box ' + this.checked)"> Remember me</label>
<button onclick="say('sent')">Send</button> <button onclick="say('સાચવ્યું')">સાચવો</button>
<p id="out">nothing yet</p><div class="tall"></div><button>Bottom button</button><p>The very end</p>
<script>function say(t){document.getElementById('out').textContent = t; document.title = t}</script>"""


@pytest.fixture
def web_page(desktop, tmp_path):
    """A page of our own in Chrome, so nothing depends on somebody's website."""
    kill("chrome.exe")
    (tmp_path / "page.html").write_text(PAGE, encoding="utf-8")
    # Ishara opens web addresses only, and not files by way of a browser.
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietPages, directory=str(tmp_path)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    desktop.open_url(f"http://127.0.0.1:{server.server_port}/page.html", "google chrome")
    # The first start of Chrome on a new machine can take longer than Ishara waits for a window.
    assert until(lambda: (w := desktop.active_window()) and "Ishara test page" in w.title, 40)
    yield desktop.active_window()
    kill("chrome.exe")
    server.shutdown()


class QuietPages(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def kill(program: str) -> None:
    subprocess.run(["taskkill", "/f", "/im", program], capture_output=True, check=False)
    time.sleep(0.3)


def until(check, seconds: float = 5.0):
    """Wait for something to become true and return it."""
    end = time.monotonic() + seconds
    while True:
        result = check()
        if result or time.monotonic() > end:
            return result
        time.sleep(0.05)
