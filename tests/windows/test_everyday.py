"""Everyday requests on real Windows: saving, reading aloud, messages, the Store and the Recycle Bin."""

from __future__ import annotations

import ctypes
import os
import subprocess
import time
import uuid
import winreg
from ctypes import wintypes

import pytest

from .conftest import kill, until
from .test_desktop import text_box
from .test_engine_live import clean_notepad, talk, written  # noqa: F401 - fixtures

# These change things that belong to whoever uses the computer.
ON_A_TEST_MACHINE = pytest.mark.skipif(not os.environ.get("CI"), reason="only on a test machine")


@pytest.mark.parametrize("sentence", ["save this as {} on the desktop", "फाइल को डेस्कटॉप पर {} नाम से सेव करो", "ફાઇલને ડેસ્કટોપ પર {} નામથી સેવ કરો"])
def test_save_as_makes_a_file(desktop, talk, clean_notepad, sentence):  # noqa: F811
    name = f"ishara{uuid.uuid4().hex[:6]}"
    path = desktop.folder("desktop") / f"{name}.txt"
    talk("open notepad and type Hello from the test")
    replies = talk(sentence.format(name))
    try:
        assert until(path.exists, 6), (replies, desktop.active_window(), [(c.role, c.name, c.key) for c in desktop.snapshot().controls][:60])
        assert path.read_text(encoding="utf-8-sig").strip() == "Hello from the test"
        assert name in replies[-1]
        # A second time Windows asks whether to replace the file, and Ishara must say so instead of choosing.
        talk("type  more")
        replies = talk(sentence.format(name))
        assert "more" not in path.read_text(encoding="utf-8-sig"), "it was replaced without a question"
        print("\nasked about replacing:", replies[-1], desktop.active_window())
    finally:
        desktop.press_keys("escape")
        desktop.press_keys("escape")
        path.unlink(missing_ok=True)


def test_what_is_selected_is_read_aloud(desktop, talk, clean_notepad):  # noqa: F811
    read = []
    talk.engine.events.listen(lambda e: read.append((e.text, e.language)) if e.kind == "read" else None)
    talk("open notepad and type नमस्ते दुनिया", "इसे पढ़कर सुनाओ")
    assert read == [("नमस्ते दुनिया", "hi")], talk.replies
    desktop.press_keys("ctrl+a")
    assert until(lambda: desktop.selected_text().strip() == "नमस्ते दुनिया"), repr(desktop.selected_text())


def test_keys_that_edit_text(desktop, talk, clean_notepad):  # noqa: F811
    talk("open notepad and type one two three", "delete the last word")
    assert until(lambda: written(desktop).strip() == "one two"), repr(written(desktop))
    talk("delete this line")
    assert until(lambda: written(desktop).strip() == ""), repr(written(desktop))
    assert text_box(desktop.snapshot())


def test_links_that_nothing_opens_are_known(desktop):
    from ishara.desktop.windows import api

    for scheme in ("https", "ms-settings", "ms-clock", "ms-windows-store", "whatsapp", "ms-photos", "microsoft.windows.camera", "ishara-nobody"):
        name, size = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
        result = api.shlwapi.AssocQueryStringW(0x1000, 4, scheme, None, name, ctypes.byref(size))
        try:
            with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, scheme) as key:
                listed = winreg.QueryValueEx(key, "URL Protocol")
        except OSError as exc:
            listed = exc
        print(f"\n  {scheme:26} {api.opens_links(scheme + ':')!s:6} answer {result & 0xFFFFFFFF:#x} {name.value!r}, registry {listed}")
    assert api.opens_links("https://example.com") and api.opens_links("ms-settings:display")
    assert not api.opens_links("ishara-nobody:")


def test_a_box_that_windows_puts_in_the_way(desktop, talk, clean_notepad):  # noqa: F811
    """While it says "We can't open this link", no other window may come to the front."""
    from ishara.desktop.windows import api

    api.shell_open("ishara-nobody:hello")
    time.sleep(3)
    print("\nin front:", desktop.active_window(), [(c.role, c.name) for c in desktop.snapshot().controls][:12])
    try:
        replies = talk("open notepad and type Hello")
        window = desktop.find_window("notepad")
        print("\nafterwards:", replies, desktop.active_window())
        # Either it got to the front and the text is in it, or it is said that it did not.
        if "Typed" in replies[-1]:
            assert desktop.is_in_front(window) and "Hello" in written(desktop)
        else:
            assert "front" in replies[-1]
    finally:
        kill("OpenWith.exe")


def test_a_message_without_whatsapp_goes_to_its_website(desktop, talk):  # noqa: F811
    if desktop.can_open_link("whatsapp:"):
        pytest.skip("WhatsApp is installed here")
    replies = talk("send good morning to papa on whatsapp")
    try:
        assert "papa" in replies[-1]
        page = until(lambda: next((w for w in desktop.windows() if "whatsapp" in w.title.lower()), None), 25)
        print("\nthe page:", page, [w.title for w in desktop.windows()])
        assert page
    finally:
        kill("chrome.exe")
        kill("msedge.exe")


def test_the_store_opens_with_the_search(desktop, talk):  # noqa: F811
    replies = talk("install vlc")
    print("\n", replies[-1], [w.title for w in desktop.windows()])
    assert "VLC" in replies[-1]
    if not desktop.can_open_link("ms-windows-store:"):
        assert until(lambda: any("microsoft" in w.title.lower() or "vlc" in w.title.lower() for w in desktop.windows()), 20), [w.title for w in desktop.windows()]
    for program in ("WinStore.App.exe", "chrome.exe", "msedge.exe"):
        kill(program)


@ON_A_TEST_MACHINE
def test_the_recycle_bin_is_counted_and_emptied(desktop, talk):  # noqa: F811
    path = desktop.folder("desktop") / f"ishara{uuid.uuid4().hex[:6]}.txt"
    path.write_text("x")
    before = desktop.bin_count()
    desktop.recycle(path)
    assert until(lambda: desktop.bin_count() == before + 1), (before, desktop.bin_count())
    talk("empty the recycle bin", wait=False)
    assert until(lambda: talk.engine.is_waiting == "yes_no")
    talk("yes")
    assert until(lambda: desktop.bin_count() == 0), talk.replies


@ON_A_TEST_MACHINE
def test_a_later_shutdown_can_be_cancelled(desktop, talk):  # noqa: F811
    try:
        talk("shut down in 5 hours", wait=False)
        assert until(lambda: talk.engine.is_waiting == "yes_no")
        replies = talk("yes")
        assert "Shutting down" in replies[-1]
        assert talk("cancel the shutdown")[-1] == "The computer stays on"
        assert "No shutdown" in talk("cancel the shutdown")[-1]
    finally:
        subprocess.run(["shutdown", "/a"], capture_output=True, check=False)


def test_the_newest_download_opens(desktop, talk):  # noqa: F811
    path = desktop.folder("downloads") / f"ishara{uuid.uuid4().hex[:6]}.txt"
    path.parent.mkdir(exist_ok=True)
    path.write_text("newest")
    time.sleep(0.1)
    try:
        talk("open the latest file in downloads")
        assert until(lambda: desktop.find_window(path.stem) is not None, 10), (talk.replies, [w.title for w in desktop.windows()])
    finally:
        kill("notepad.exe")
        path.unlink(missing_ok=True)


def test_the_alarm_makes_no_trouble_without_a_loudspeaker(desktop):
    desktop.chime()
