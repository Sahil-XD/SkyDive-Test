"""The assembled app, on a pretend computer and an invisible screen."""

from __future__ import annotations

import os
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QCheckBox, QLabel, QPushButton

from ishara.app import App, make_application
from ishara.desktop.fake import FakeDesktop
from ishara.ui.strings import TEXT
from ishara.voice.choose import Heard


@pytest.fixture(scope="session")
def application():
    return make_application(["ishara"])


@pytest.fixture
def app(application, tmp_path, monkeypatch):
    monkeypatch.setenv("ISHARA_HOME", str(tmp_path))
    made = App(FakeDesktop(tmp_path / "computer"), tmp_path)
    made.settings.setup_done = True
    made.settings.speed = "fast"

    def until(check, seconds=5.0):
        end = time.monotonic() + seconds
        while not (result := check()):
            application.processEvents()
            assert time.monotonic() < end, "never happened"
            time.sleep(0.003)
        application.processEvents()
        return result

    made.until = until
    yield made
    made.engine.close()
    made.speaker.close()
    made.panel.close()
    made.puck.close()
    if made._window:
        made._window.close()


def words(widget):
    return [w.text() for w in (*widget.findChildren(QLabel), *widget.findChildren(QPushButton)) if w.isVisibleTo(widget) and w.text()]


def test_the_dots_can_be_hidden_and_stay_hidden(app):
    app.start()
    assert app.puck.isVisible()
    entry = next(a for a in app.menu.actions() if a.isCheckable())
    entry.trigger()
    assert not app.puck.isVisible() and not app.settings.show_button
    app.talk()
    app.until(app.panel.isVisible)
    app.panel.hide()
    app.until(lambda: not app.panel.isVisible())
    assert not app.puck.isVisible(), "they do not come back with the next request"
    app.show_page("settings")
    box = next(b for b in app._window.findChildren(QCheckBox) if "yellow dots" in b.text() and b.isVisibleTo(app._window))
    assert not box.isChecked()
    box.setChecked(True)
    assert app.puck.isVisible() and entry.isChecked()


def test_a_typed_request_shows_its_steps_and_result(app):
    app.panel.start_typing()
    app.panel.box.setText("open notepad and type hello")
    app.panel._enter()
    app.until(lambda: app.engine_state == "idle" and len(app.panel._steps) == 2 and app.panel._steps[1].status == "done")
    assert app.desktop.front.focus.text == "hello"
    assert app.panel.heard.text() == "open notepad and type hello"
    assert [s.status for s in app.panel._steps] == ["done", "done"]
    assert not app.panel.box.isVisible(), "the panel gives the keyboard back"


def test_a_question_can_be_answered_with_a_button(app):
    app.engine.submit("whatsapp kholo")
    app.engine.submit("type kem cho")
    app.engine.submit("send")
    app.until(lambda: app.panel.question.isVisibleTo(app.panel) and app.engine.is_waiting == "yes_no")
    buttons = {b.text(): b for b in app.panel.findChildren(QPushButton) if b.text()}
    assert len(buttons) == 2
    yes = buttons[next(iter(b for b in buttons if b in ("Yes", "हाँ", "હા")))]
    yes.click()  # too soon to have been read, as when the click before was a double one
    assert app.engine.is_waiting == "yes_no"
    app.panel.quickest_yes = 0
    yes.click()
    app.until(lambda: app.engine_state == "idle" and not app.engine.is_waiting)
    assert any("sent" in line for line in app.desktop.done), app.desktop.done


def test_speech_reaches_the_engine_and_starts_early(app):
    app.heard.emit(Heard("notepad kholo", "hi", True, 1.6), True)
    app.until(lambda: app.desktop.front and app.desktop.front.app == "notepad")
    app.sentence.emit(Heard("notepad kholo aur kem cho likho", "hi", True, 1.6))
    app.until(lambda: app.desktop.front.focus.text == "kem cho")
    assert len([w for w in app.desktop.open if w.app == "notepad"]) == 1


def test_unclear_speech_never_starts_anything_early(app):
    app.heard.emit(Heard("notepad kholo", "hi", True, 0.1), True)
    app.heard.emit(Heard("notepad kholo", "hi", False, -0.4), True)
    for _ in range(20):
        app.until(lambda: True)
        time.sleep(0.005)
    assert app.desktop.front is None


@pytest.mark.parametrize("language", ["en", "hi", "gu"])
def test_every_page_opens_in_every_language(app, language):
    app.settings.language = language
    app._on_setting("language")
    app.engine.submit("open notepad and type hello")
    app.until(lambda: len(app.history.entries) == 2 and app.engine_state == "idle")
    app.engine.submit("save this as a routine called morning")
    app.until(lambda: app.routines.items)
    for page in ("history", "routines", "help", "settings"):
        app.show_page(page)
        app.until(lambda p=page: app._window.current == p)
        shown = words(app._window._page[page])
        assert TEXT[page][("en", "hi", "gu").index(language)] in shown
        assert not any("{" in text for text in shown), "a blank was left unfilled"


def test_undo_from_the_history_page(app):
    app.engine.submit("open notepad and type hello")
    app.until(lambda: len(app.history.entries) == 2 and app.engine_state == "idle")
    app.show_page("history")
    undo = [b for b in app._window.findChildren(QPushButton) if b.text() == "Undo"]
    assert len(undo) == 2
    undo[1].click()
    app.until(lambda: app.desktop.front.focus.text == "")
    app.until(lambda: "Undone" in words(app._window._page["history"]))


def test_settings_are_kept(app, tmp_path):
    from ishara.core.settings import Settings

    app.show_page("settings")
    app._window._change("speed", "slow")
    app._window._change("ai_provider", "ollama")
    assert app.engine.brain is not None and app.engine.brain.available
    app._window._change("ai_provider", "")
    assert app.engine.brain is None
    kept = Settings.load(tmp_path / "settings.json")
    assert kept.speed == "slow" and kept.ai_provider == ""


def test_changing_the_language_by_voice_changes_the_window(app):
    app.show_page("history")
    app.engine.submit("speak in gujarati")
    app.until(lambda: "હિસ્ટ્રી" in words(app._window._page["history"]))
    assert app.panel.stop_button.toolTip() == "રોકો"


def test_first_start_goes_through_all_steps(app):
    app.settings.setup_done = False
    app.start()
    setup = app._setup
    next(b for b in setup.findChildren(QPushButton) if b.text() == "ગુજરાતી").click()
    assert app.settings.language == "gu" and setup.pages.currentIndex() == 1
    assert setup._wanted() == ["en", "gu"]
    setup.speech_done({"en", "gu"}, False)
    assert setup.pages.currentIndex() == 2
    setup.close()
    app.until(lambda: app._setup is None)
    assert app.settings.setup_done


def test_trouble_with_the_microphone_is_explained(app):
    app.trouble.emit("no_microphone", {})
    app.until(lambda: "microphone" in app.panel.note.text().lower())
