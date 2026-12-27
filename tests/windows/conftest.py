"""Tests in this folder drive a real Windows desktop. They open and close
programs, so run them on a test machine or when you are not using the computer:

    python -m pytest tests/windows -v
"""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

import pytest

if sys.platform != "win32":
    collect_ignore_glob = ["*"]

OUTPUT = Path("test-output/windows")


@pytest.fixture(scope="session")
def desktop():
    from ishara.desktop.windows.desktop import WindowsDesktop

    OUTPUT.mkdir(parents=True, exist_ok=True)
    computer = WindowsDesktop()
    for window in computer.windows():
        computer.set_window_state(window, "minimize")
    yield computer
    computer.close_all()


@pytest.fixture(autouse=True)
def photograph(request, desktop):
    """Leave a picture of the screen after every test, for people to look at."""
    yield
    name = request.node.name.replace("[", "-").replace("]", "")
    desktop.save_picture(OUTPUT / f"{name}.png")


@pytest.fixture
def notepad(desktop):
    kill("notepad.exe")
    opened = desktop.open_app("notepad")
    assert opened.window, "Notepad did not open"
    yield opened.window
    kill("notepad.exe")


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
