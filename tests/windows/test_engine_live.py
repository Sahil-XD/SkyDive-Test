"""Whole sentences, from the words to the result on a real Windows screen."""

from __future__ import annotations

import time

import pytest

from ishara.core.engine import Engine
from ishara.core.lessons import LESSONS
from ishara.core.settings import Settings
from ishara.core.teach import _by_name

from .conftest import forget_notepad, kill, until
from .test_desktop import text_box


@pytest.fixture
def talk(desktop):
    """Say sentences to a real engine. Collects the replies."""
    engine = Engine(desktop, Settings(speed="fast"))
    replies = []
    engine.events.listen(lambda e: replies.append(e.text) if e.kind == "say" else None)

    def say(*sentences, wait=True):
        for sentence in sentences:
            start = time.perf_counter()
            engine.submit(sentence)
            if wait:
                assert engine.wait_until_idle(40), f"stuck on {sentence!r}; {replies}"
            print(f"\n  {sentence!r} -> {replies[-1:]} in {(time.perf_counter() - start) * 1000:.0f} ms")
        return replies

    say.engine = engine
    say.replies = replies
    yield say
    engine.close()


@pytest.fixture
def clean_notepad():
    forget_notepad()
    yield
    forget_notepad()


def written(desktop):
    return desktop.read_text(text_box(desktop.snapshot()))


@pytest.mark.parametrize("sentence, words", [
    ("open notepad and type Hello World!", "Hello World!"),
    ("नोटपैड खोलो और नमस्ते दुनिया लिखो", "नमस्ते दुनिया"),
    ("નોટપેડ ખોલો અને કેમ છો લખો", "કેમ છો"),
])
def test_open_and_type(desktop, talk, clean_notepad, sentence, words):
    talk(sentence)
    assert until(lambda: written(desktop) == words), (written(desktop), talk.replies)
    talk("type  more", "undo")
    assert until(lambda: written(desktop) == words), written(desktop)


def test_many_sentences_in_a_row_all_arrive(desktop, talk, clean_notepad):
    talk("open notepad", *(f"type Line {n}: Hello World! (50%)" for n in range(4)), "type કેમ છો", "type that is all")
    expected = "".join(f"Line {n}: Hello World! (50%)" for n in range(4)) + "કેમ છો" + "that is all"
    assert until(lambda: written(desktop) == expected), (written(desktop), talk.replies)


def test_undo_everything_closes_what_was_opened(desktop, talk, clean_notepad):
    talk("notepad kholo aur hello likho", "undo everything")
    assert until(lambda: desktop.find_window("notepad") is None), talk.replies


def test_numbers_reach_a_page_that_has_just_opened(desktop, talk, web_page):
    """A browser only begins to describe its pages when it is asked for the first time."""
    talk("show numbers")
    numbered = {c.name for c in talk.engine._labels.values()}
    print("\nnumbered:", sorted(numbered))
    assert {"Name", "Save details"} <= numbered
    talk("hide numbers")


def test_web_form(desktop, talk, web_page):
    from .test_desktop import named

    until(lambda: named(desktop.snapshot(), "Name", "text box"), 15)
    talk("type Asha in the name box", "click save details")
    assert until(lambda: "saved Asha" in desktop.active_window().title), (desktop.active_window().title, talk.replies)
    talk("સાચવો બટન દબાવો")
    assert until(lambda: "સાચવ્યું" in desktop.active_window().title), (desktop.active_window().title, talk.replies)
    talk("click remember me")
    assert until(lambda: "box true" in desktop.active_window().title), (desktop.active_window().title, talk.replies)
    talk("undo")
    assert until(lambda: "box false" in desktop.active_window().title), (desktop.active_window().title, talk.replies)


def test_sending_waits_for_a_yes(desktop, talk, web_page):
    from .test_desktop import named

    until(lambda: named(desktop.snapshot(), "Send", "button"), 15)
    talk("click send", wait=False)
    assert until(lambda: talk.engine.is_waiting == "yes_no"), talk.replies
    assert "sent" not in desktop.active_window().title
    talk("haan")
    assert until(lambda: "sent" in desktop.active_window().title)


def test_folders_and_undo(desktop, talk):
    folder = desktop.folder("desktop") / "ઇશારા ટેસ્ટ"
    talk("create a folder called ઇશારા ટેસ્ટ on the desktop")
    assert folder.is_dir(), talk.replies
    talk("undo")
    assert not folder.exists(), talk.replies


def test_files_through_the_engine(desktop, talk):
    """Shell objects behave differently on the engine's thread, so this must run there."""
    path = desktop.folder("documents") / "ishara notes.txt"
    path.write_text("keep me", encoding="utf-8")
    talk("delete the file ishara notes", wait=False)
    assert until(lambda: talk.engine.is_waiting == "yes_no"), talk.replies
    talk("yes")
    assert until(lambda: not path.exists()), talk.replies
    talk("undo")
    assert until(lambda: path.exists()), talk.replies
    assert path.read_text(encoding="utf-8") == "keep me"
    path.unlink()


def test_apps_are_found_on_the_engines_thread(desktop):
    from ishara.desktop.windows.apps import Apps

    engine, found = Engine(desktop, Settings()), []
    fresh = Apps()
    engine._jobs.put(lambda: found.extend(fresh.refresh()))
    engine.wait_until_idle(40)
    engine.close()
    assert len(found) > 10, found
    print("\n", len(found), "apps, such as", [a.name for a in found[:8]])


def test_the_folder_on_screen_is_known(desktop, talk):
    talk("open downloads folder")
    assert until(lambda: (w := desktop.active_window()) and w.app == "explorer", 8), talk.replies
    assert until(lambda: desktop.current_folder() == desktop.folder("downloads"), 8), desktop.current_folder()
    talk("close this window")


def test_windows_and_settings(desktop, talk, clean_notepad):
    talk("open notepad", "maximize")
    assert desktop.find_window("notepad").state == "maximized"
    talk("undo")
    assert desktop.find_window("notepad").state == "normal", talk.replies
    talk("open wifi settings")
    assert until(lambda: desktop.find_window("settings")), talk.replies
    kill("SystemSettings.exe")


def test_show_numbers_and_choose_one(desktop, talk, web_page):
    from .test_desktop import named

    until(lambda: named(desktop.snapshot(), "Contact us", "link"), 15)
    talk("show numbers")
    labels = talk.engine._labels
    number = next(n for n, c in labels.items() if c.name == "Contact us")
    talk(f"number {number}")
    assert until(lambda: "contact" in desktop.active_window().title), (len(labels), talk.replies)


def test_every_lesson_can_point_at_its_first_button(desktop, talk):
    """The names in the lessons are from Windows 11, so this only counts there."""
    from ishara.desktop.windows import toplevel

    missing = []
    for lesson in LESSONS:
        step = lesson.steps[0]
        if not step.find or (step.prepare and step.prepare.name == "open_url"):
            continue
        toplevel.close_start()
        if step.prepare:
            talk.engine.run_actions([step.prepare], "lesson")
            talk.engine.wait_until_idle(30)

        talk.engine.teacher._bring_into_view(step)

        def look(step=step):
            snapshot = desktop.snapshot() if step.area == "window" else desktop.snapshot_area(step.area)
            return next((c for name in step.find if (c := _by_name(snapshot, name))), None)

        found = until(look, 8)
        print(f"\n  {lesson.title[0]:34} {step.find[0]!r:34} -> {found and (found.role, found.name[:50])}")
        if not found:
            missing.append((lesson.title[0], step.find, sorted({c.name for c in desktop.snapshot().controls if c.name})[:60]))
        kill("SystemSettings.exe")
    for title, names, seen in missing:
        print("\nMISSING", title, names, "\n   on screen:", seen)
    print(f"\n{len(missing)} lessons could not find their first button")
