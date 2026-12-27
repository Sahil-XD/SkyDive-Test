"""The Windows layer against real programs."""

from __future__ import annotations

import subprocess
import sys
import time

import pytest

from ishara.desktop.base import Problem

from .conftest import forget_notepad, kill, until

MIXED = "Hello नमस्ते नमस्कार કેમ છો 123 !@# ₹ 😀"


def named(snapshot, name, role=None):
    return next((c for c in snapshot.controls if c.name == name and (role is None or c.role == role)), None)


def text_box(snapshot):
    return next((c for c in snapshot.controls if c.role in ("text box", "document") and "write" in c.can), None)


def write(desktop, text):
    """Type the way the engine does: look whether it arrived, and use another way if not."""
    for attempt in range(3):
        desktop.type_text(text, attempt)
        if until(lambda: desktop.read_text(text_box(desktop.snapshot())) == text, 2.5):
            if attempt:
                print(f"\nneeded attempt {attempt + 1}")
            return
        print("\ngarbled:", repr(desktop.read_text(text_box(desktop.snapshot()))))
        desktop.press_keys("ctrl+a")
        desktop.press_keys("delete")
    raise AssertionError(f"{text!r} never arrived")


def test_open_notepad_and_type_in_three_scripts(desktop, notepad):
    assert notepad.app == "notepad"
    assert desktop.active_window().handle == notepad.handle
    desktop.type_text(MIXED)
    box = until(lambda: (b := text_box(desktop.snapshot())) and desktop.read_text(b) == MIXED and b)
    assert box, f"got {desktop.read_text(text_box(desktop.snapshot()))!r}"


def test_reading_a_window_is_quick(desktop, notepad):
    desktop.snapshot()
    start = time.perf_counter()
    snapshot = desktop.snapshot()
    elapsed = time.perf_counter() - start
    print(f"\nread {len(snapshot.controls)} controls in {elapsed * 1000:.0f} ms")
    assert named(snapshot, "File", "menu item")
    assert elapsed < 1.0


def test_replace_text_directly(desktop, notepad):
    desktop.type_text("first")
    box = text_box(desktop.snapshot())
    assert desktop.write_text(box, "ગુજરાતી second")
    assert desktop.read_text(box) == "ગુજરાતી second"


def test_menu_opens_and_its_entries_are_readable(desktop, notepad):
    file_menu = named(desktop.snapshot(), "File", "menu item")
    if not desktop.press(file_menu):
        print("\nthis menu needs a real click")
        desktop.click(*file_menu.rect.center)
    entry = until(lambda: next((c for c in desktop.snapshot().controls
                                if c.role == "menu item" and c.name.lower().startswith("save as")), None))
    from ishara.desktop.windows import toplevel
    assert entry, "\n".join(f"{toplevel.class_name(h)} {toplevel.process_id(h)} {toplevel.title(h)}" for h in toplevel.all_handles()
                            if toplevel.user32.IsWindowVisible(h))
    print("\nmenu entry:", entry)
    desktop.press_keys("escape", 2)


def test_long_text_is_typed_exactly(desktop, notepad):
    text = "\n".join(f"Line {n}: the quick brown fox, ઝડપી ભૂરું શિયાળ." for n in range(60))
    start = time.perf_counter()
    desktop.type_text(text)
    print(f"\ntyped {len(text)} characters in {time.perf_counter() - start:.2f} s")
    assert until(lambda: desktop.read_text(text_box(desktop.snapshot())) == text, 8)


def test_scrolling_moves_the_text(desktop, notepad):
    desktop.type_text("\n".join(str(n) for n in range(200)))
    desktop.scroll("top", None)
    time.sleep(0.3)
    top = desktop.picture(notepad).data
    desktop.scroll("down", None)
    time.sleep(0.3)
    assert desktop.picture(notepad).data != top
    desktop.scroll("bottom", None)


def test_calculator_buttons_can_be_pressed_without_the_mouse(desktop):
    from ishara.desktop.windows.keyboard_mouse import pointer

    opened = desktop.open_app("calculator")
    assert opened.window
    where = pointer()

    def press(*names):
        for name in names:
            snapshot = desktop.snapshot(opened.window)
            control = named(snapshot, name, "button")
            if control:
                assert desktop.press(control)
                return
        raise AssertionError(f"none of {names} in {[c.name for c in snapshot.controls if c.role == 'button']}")

    until(lambda: any(c.name in ("7", "Seven") for c in desktop.snapshot(opened.window).controls), 10)
    press("7", "Seven")
    press("Multiply", "Multiply by")
    press("8", "Eight")
    press("Equals")
    assert until(lambda: any("56" in c.name for c in desktop.snapshot(opened.window).controls)), \
        [c.name for c in desktop.snapshot(opened.window).controls if c.role == "text"]
    assert pointer() == where, "the person's pointer should not have moved"
    desktop.close(opened.window)


def test_window_can_be_sized_and_put_back(desktop, notepad):
    before = desktop.placement(notepad)
    screen_width = 1024
    desktop.set_window_state(notepad, "maximize")
    assert desktop.find_window("notepad").state == "maximized"
    desktop.set_window_state(notepad, "left")
    left = until(lambda: (w := desktop.find_window("notepad")).state == "normal" and w)
    assert abs(left.rect.x) <= 1 and abs(left.rect.width - screen_width // 2) <= 2, left
    desktop.set_window_state(notepad, "right")
    right = desktop.find_window("notepad")
    assert abs(right.rect.x - screen_width // 2) <= 2, right
    desktop.set_window_state(notepad, "minimize")
    assert desktop.find_window("notepad").state == "minimized"
    desktop.restore_placement(notepad, before)
    assert desktop.placement(notepad) == before


def test_minimized_window_comes_back_to_the_front(desktop, notepad):
    desktop.set_window_state(notepad, "minimize")
    desktop.activate(notepad)
    assert desktop.active_window().handle == notepad.handle


def test_text_never_goes_to_windows_search(desktop, notepad):
    """The Start menu takes the keyboard and searches the internet for what is typed."""
    desktop.press_keys("win")
    assert until(lambda: desktop.active_window().app == "start menu"), desktop.active_window()
    desktop.activate(notepad)
    assert desktop.active_window().handle == notepad.handle
    desktop.type_text("private words")
    assert until(lambda: desktop.read_text(text_box(desktop.snapshot(notepad))) == "private words")

    desktop.press_keys("win")
    assert until(lambda: desktop.active_window().app == "start menu")
    again = desktop.open_app("notepad")
    assert again.window and desktop.active_window().app == "notepad"


def test_closing_unsaved_work_reports_the_question(desktop, notepad):
    write(desktop, "do not lose me")
    if desktop.close(notepad):
        # Notepad in Windows 11 keeps unsaved text by itself and brings it back in its own tab.
        opened = desktop.open_app("notepad")
        assert opened.new_tab
        desktop.press_keys("ctrl+shift+tab")
        assert until(lambda: "do not lose me" in (desktop.read_text(text_box(desktop.snapshot(opened.window))) or ""))
        return
    snapshot = desktop.snapshot()
    choice = next((c for c in snapshot.controls if c.name.replace("&", "").lower() in ("don't save", "dont save")), None)
    assert choice, [c.name for c in snapshot.controls]
    assert desktop.press(choice)
    assert until(lambda: desktop.find_window("notepad") is None)


def test_another_window_opening_at_the_same_time_is_not_mistaken(desktop):
    """An update notice once took the words meant for Notepad."""
    forget_notepad()

    def start():
        subprocess.Popen(["charmap.exe"])
        time.sleep(1)
        subprocess.Popen(["notepad.exe"])
        return True

    try:
        window = desktop._start("Notepad", start, "notepad")
        assert window and window.app == "notepad"
        assert desktop.active_window().app == "notepad"
    finally:
        kill("charmap.exe")
        forget_notepad()


def test_a_window_that_has_just_closed_is_no_crash(desktop, notepad):
    from ishara.desktop.windows import toplevel

    kill("notepad.exe")
    assert toplevel.describe(notepad.handle).rect.area == 0
    assert notepad.handle not in [w.handle for w in desktop.windows()]


FIRST_START = """
import sys, threading
import comtypes, comtypes.client, comtypes.gen
comtypes.client.gen_dir = sys.argv[1]
comtypes.gen.__path__ = [sys.argv[1]]  # so that nothing made earlier is found
from ishara.desktop.windows import com
begin, wrong = threading.Barrier(3), []

def first_use(act):
    comtypes.CoInitialize()
    begin.wait()
    try:
        act()
    except Exception as exc:
        wrong.append(repr(exc))

threads = [threading.Thread(target=first_use, args=[act]) for act in (
    lambda: com.module("UIAutomationCore.dll").CUIAutomation8, lambda: com.create("Shell.Application").Windows().Count,
    lambda: com.create("SAPI.SpObjectTokenCategory").SetId)]
[t.start() for t in threads]
[t.join() for t in threads]
print(wrong or "fine")
"""


def test_the_first_start_makes_its_files_in_peace(tmp_path):
    """Several parts of Ishara need generated files at once. Two that wrote the same one kept Ishara from starting."""
    asked = subprocess.run([sys.executable, "-c", FIRST_START, str(tmp_path)], capture_output=True, text=True, check=False, timeout=170)
    print("\n", asked.stdout, sorted(p.name for p in tmp_path.glob("*.py")))
    assert asked.stdout.strip() == "fine", asked.stderr[-2000:]


def test_unknown_app_is_reported(desktop):
    with pytest.raises(Problem) as caught:
        desktop.open_app("zzqx nonexistent")
    assert caught.value.key == "app_not_found"


def test_installed_apps_are_found_by_everyday_names(desktop):
    found = {name: desktop.apps.find(name) for name in ("chrome", "क्रोम", "ક્રોમ", "edge", "paint", "file explorer", "નોટપેડ")}
    print("\n", {k: v and v.name for k, v in found.items()})
    assert found["chrome"] and found["chrome"] == found["क्रोम"] == found["ક્રોમ"]
    assert all(found.values())


def test_taskbar_and_desktop_are_readable(desktop):
    taskbar = desktop.snapshot_area("taskbar")
    assert any(c.key == "StartButton" for c in taskbar.controls), [c.name for c in taskbar.controls]
    icons = desktop.snapshot_area("desktop")
    print("\ndesktop icons:", [c.name for c in icons.controls if c.role == "list item"])


def test_web_page_can_be_read_and_used(desktop, web_page):
    link = until(lambda: named(desktop.snapshot(), "Contact us", "link"), 15)
    assert link, "\n".join(f"{c.role}: {c.name}" for c in desktop.snapshot().controls)
    start = time.perf_counter()
    count = len(desktop.snapshot().controls)
    print(f"\nread {count} controls in {(time.perf_counter() - start) * 1000:.0f} ms (browser)")
    assert desktop.press(link)
    assert until(lambda: "contact" in desktop.active_window().title)
    box = named(desktop.snapshot(), "Name", "text box")
    desktop.focus(box)
    desktop.type_text("રાહુલ")
    assert until(lambda: desktop.read_text(box) == "રાહુલ"), desktop.read_text(box)
    assert desktop.press(named(desktop.snapshot(), "Save details", "button"))
    assert until(lambda: "saved રાહુલ" in desktop.active_window().title), desktop.active_window().title


def test_web_page_scrolls_without_the_pointer(desktop, web_page):
    from ishara.desktop.windows.keyboard_mouse import pointer

    until(lambda: named(desktop.snapshot(), "Contact us", "link"), 15)
    where = pointer()
    desktop.scroll("bottom", None)
    assert until(lambda: named(desktop.snapshot(), "The very end"))
    assert not named(desktop.snapshot(), "Contact us", "link"), "it should have scrolled out of sight"
    desktop.scroll("top", None)
    assert until(lambda: named(desktop.snapshot(), "Contact us", "link"))
    print("\npointer moved:", pointer() != where)


def test_something_further_down_is_scrolled_into_view(desktop, web_page):
    until(lambda: named(desktop.snapshot(), "Contact us", "link"), 15)
    assert not named(desktop.snapshot(), "Bottom button")
    assert desktop.reveal(lambda c: c.name == "Bottom button")
    assert until(lambda: named(desktop.snapshot(), "Bottom button", "button"))


def test_capitals_and_symbols_survive_fast_typing(desktop, notepad):
    write(desktop, "Hello World! ABC abc (TEST) #1 @Home: 50% & MORE? Yes!!")


def test_pasting_puts_the_clipboard_back(desktop, notepad):
    desktop.set_clipboard("my own copied text")
    desktop.type_text("ગુજરાતી")
    assert until(lambda: desktop.read_text(text_box(desktop.snapshot())) == "ગુજરાતી")
    assert until(lambda: desktop.clipboard() == "my own copied text", 4)


def test_new_notepad_starts_on_an_empty_page(desktop, notepad):
    write(desktop, "old notes")
    desktop.close(notepad)
    choice = next((c for c in desktop.snapshot().controls if c.name.lower() == "don't save"), None)
    if choice:
        desktop.press(choice)
    until(lambda: desktop.find_window("notepad") is None)
    opened = desktop.open_app("notepad")
    print("\nneeded a new tab:", opened.new_tab)
    assert not desktop.read_text(text_box(desktop.snapshot(opened.window)))


def test_settings_page_opens(desktop):
    opened = desktop.open_settings("display")
    assert opened.window or desktop.find_window("settings")
    kill("SystemSettings.exe")


def test_recycle_bin_round_trip(desktop):
    path = desktop.folder("documents") / "ishara test ફાઇલ.txt"
    path.write_text("keep me", encoding="utf-8")
    desktop.recycle(path)
    assert not path.exists()
    assert desktop.unrecycle(path)
    assert path.read_text(encoding="utf-8") == "keep me"
    path.unlink()


def test_clipboard_round_trip(desktop):
    desktop.set_clipboard(MIXED)
    assert desktop.clipboard() == MIXED
    desktop.set_clipboard("")


def test_dark_mode_round_trip(desktop):
    before = desktop.dark_mode()
    desktop.set_dark_mode(not before)
    assert desktop.dark_mode() is not before
    desktop.set_dark_mode(before)
    assert desktop.dark_mode() is before


def test_missing_hardware_is_explained_not_crashed(desktop):
    print("\nvolume", desktop.volume(), "brightness", desktop.brightness(), "battery", desktop.battery())
    if desktop.volume() is None:
        with pytest.raises(Problem) as caught:
            desktop.set_volume(50)
        assert caught.value.key == "no_speaker"
    if desktop.brightness() is None:
        with pytest.raises(Problem) as caught:
            desktop.set_brightness(50)
        assert caught.value.key == "no_brightness"


def test_the_thing_under_a_point_is_known(desktop, web_page):
    button = until(lambda: named(desktop.snapshot(), "Save details", "button"), 10)
    found = desktop.control_at(*button.rect.center)
    assert found and (found.role, found.name) == ("button", "Save details")
    empty = desktop.control_at(button.rect.x + 700, button.rect.y + 200)
    assert empty is None or empty.role not in ("button", "link")


def test_the_run_box_is_recognised_and_closed_to_the_ai(desktop):
    from ishara.core.actions import Action
    from ishara.core.guard import AI, PERSON, Situation, judge, runs_commands

    desktop.press_keys("win+r")
    try:
        window = until(lambda: (w := desktop.active_window()) and w.app == "explorer" and w.kind == "#32770" and w, 8)
        assert window, desktop.active_window()
        focused = desktop.focused_control()
        print("\nthe Run box:", window, focused)
        assert runs_commands(window, focused, lambda: desktop.snapshot(window).controls)
        step = Action("type_text", {"text": "calc"})
        assert judge(step, Situation(AI, window, focused, around=lambda: desktop.snapshot(window).controls)).reason == "blocked_place"
        assert judge(step, Situation(PERSON, window, focused, around=lambda: desktop.snapshot(window).controls)).reason == ""
    finally:
        desktop.press_keys("escape")


def test_a_picture_shows_one_window_and_hides_what_is_private(desktop, notepad):
    from PySide6.QtGui import QImage

    from ishara.desktop.base import Rect

    window = desktop.active_window()
    secret = Rect(window.rect.x + 40, window.rect.y + 80, 100, 40)
    picture = desktop.picture(window, hide=[secret])
    assert abs(picture.width * picture.scale - window.rect.width) < 4 and (picture.left, picture.top) == (window.rect.x, window.rect.y)
    image = QImage.fromData(picture.data)
    color = image.pixelColor(round((90) / picture.scale), round((100) / picture.scale))
    assert max(abs(color.red() - 0x30), abs(color.green() - 0x30), abs(color.blue() - 0x30)) < 12


def test_picture_is_a_small_jpeg(desktop):
    picture = desktop.picture(longest=640)
    assert picture.data[:2] == b"\xff\xd8" and picture.width == 640
    assert picture.scale == pytest.approx(1024 / 640)


def test_hotkey_escape_and_mouse_takeover_are_noticed():
    from ishara.desktop.windows.keyboard_mouse import move_pointer, press_keys
    from ishara.desktop.windows.watch import Hotkey, Watcher

    heard = []
    hotkey = Hotkey(["ctrl+alt+space", "ctrl+alt+i"], lambda: heard.append("hotkey"))
    assert hotkey.active
    press_keys(hotkey.active)
    assert until(lambda: "hotkey" in heard)
    hotkey.stop()

    watcher = Watcher(lambda: heard.append("stop"), lambda: heard.append("takeover"))
    press_keys("escape")
    time.sleep(0.2)
    assert "stop" not in heard, "one Esc must not stop anything"
    press_keys("escape")
    assert until(lambda: "stop" in heard)

    move_pointer(300, 300)
    watcher.watch_pointer = True
    time.sleep(0.8)
    watcher.moving_pointer(500, 500)
    move_pointer(500, 500)
    time.sleep(0.4)
    assert "takeover" not in heard, "Ishara's own movement is not a takeover"
    move_pointer(200, 200)
    assert until(lambda: "takeover" in heard)
    watcher.stop()
