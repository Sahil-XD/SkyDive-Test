"""Puts Ishara's parts together and starts it.

The engine, the listener and the recognisers each run on threads of their own.
They reach the interface only through the signals at the top of App, which Qt
delivers one at a time on the interface's thread.
"""

from __future__ import annotations

import logging
import sys
import threading
import time
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, QRect, QTimer, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from . import APP_NAME
from .ai.base import AiProblem
from .ai.brain import Brain, check
from .ai.providers import CHOICES, make
from .core.engine import Engine
from .core.events import Event
from .core.history import History
from .core.keys import Keys
from .core.match import names_on_screen
from .core.reminders import Reminders
from .core.routines import Routines
from .core.settings import Settings, data_folder
from .desktop.base import Desktop, Problem
from .language.replies import reply
from .ui import theme
from .ui.dots import app_icon
from .ui.overlay import Overlay, keep_out_of_pictures, show_in_pictures, wants_calm
from .ui.panel import Panel, Puck
from .ui.setup import Setup
from .ui.strings import tr
from .ui.window import Window
from .voice import microphone, models
from .voice.choose import STILL_LISTENING, Heard
from .voice.listener import Listener
from .voice.speaker import Speaker

log = logging.getLogger(__name__)

HOTKEYS = ["ctrl+alt+space", "ctrl+alt+i", "ctrl+shift+f9", "f8"]
_TRAVEL = {"slow": 0.7, "normal": 0.2, "fast": 0.0}
_ANSWERING = 45.0  # seconds to listen for the answer to a question


def show_keys(keys: str) -> str:
    return " + ".join(part.capitalize() for part in keys.split("+"))


class App(QObject):
    happened = Signal(object)  # an engine event
    heard = Signal(object, bool)  # what was understood so far, settled
    sentence = Signal(object)
    ignored = Signal()
    level = Signal(float)
    listening = Signal(bool)
    trouble = Signal(str, dict)  # a message key and its details
    hotkey_pressed = Signal()
    progress = Signal(str, float)
    downloaded = Signal(bool)
    tested = Signal(str, bool)

    def __init__(self, desktop: Desktop, folder: Path | None = None) -> None:
        super().__init__()
        folder = folder or data_folder()
        self.desktop = desktop
        self.settings = Settings.load(folder / "settings.json")
        self.history = History(folder / "history.jsonl", self.settings.keep_history_days)
        self.routines = Routines(folder / "routines.json")
        self.keys = Keys(folder / "keys.json")
        self.engine = Engine(desktop, self.settings, self.history, self.routines, reminders=Reminders(folder / "reminders.json"))
        self.engine.events.listen(self.happened.emit)
        self.engine.brain = self._make_brain()
        self.listener: Listener | None = None
        self.speaker = Speaker(self._speaking)
        self.by_voice = False  # how the latest request came
        self._names: tuple[str, ...] = ()
        self._names_ready = threading.Event()
        self._downloading = False
        self._window: Window | None = None
        self._setup: Setup | None = None

        self.panel = Panel(self.settings.language)
        self.puck = Puck()
        self.overlay = Overlay()
        self.overlay.calm = self.panel.dots.calm = self.puck.dots.calm = wants_calm()
        self.overlay.travel = _TRAVEL[self.settings.speed]
        show_in_pictures(self.settings.show_in_recordings)
        self.panel.hold = lambda: bool(self.listener and self.listener.listening) and not self._is_busy()
        self.overlay.avoid = lambda: self.panel.geometry() if self.panel.isVisible() else None
        self._start_watching()
        self._make_tray()
        self._connect()
        self._ringing = QTimer(self, interval=6500)
        self._ringing.timeout.connect(self._ring)
        self._rings = 0
        self._keep_ears_open = QTimer(self, interval=2000)
        self._keep_ears_open.timeout.connect(self._listen_while_working)
        self._load_speech()

    # Starting up ---------------------------------------------------------------------------------

    def _start_watching(self) -> None:
        self.hotkey = self.watcher = None
        self.hotkey_name = show_keys(self.settings.hotkey)
        if sys.platform != "win32":
            return
        from .desktop.windows.watch import Watcher

        self.watcher = Watcher(self._stop_everything, self.engine.take_over, self.engine.clicked)
        self.engine.watcher = self.watcher
        self.desktop.on_pointer = self.watcher.moving_pointer
        self._set_hotkey()

    def _set_hotkey(self) -> None:
        if sys.platform != "win32":
            return
        from .desktop.windows.watch import Hotkey

        if self.hotkey:
            self.hotkey.stop()
            time.sleep(0.05)
        choices = list(dict.fromkeys([self.settings.hotkey, *HOTKEYS]))
        self.hotkey = Hotkey(choices, self.hotkey_pressed.emit)
        self.hotkey_name = show_keys(self.hotkey.active) if self.hotkey.active else ""
        log.info("the shortcut is %s", self.hotkey.active)

    def _make_tray(self) -> None:
        self.menu = QMenu()
        self.tray = QSystemTrayIcon(app_icon(), self)
        self.tray.setToolTip(APP_NAME)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(lambda reason: self.talk() if reason == QSystemTrayIcon.ActivationReason.Trigger else None)
        self._fill_menu()

    def _fill_menu(self) -> None:
        self.menu.clear()
        language = self.settings.language
        for key, action in (("talk", self.talk), ("type", self.type), ("", None), ("open_window", lambda: self.show_page("history")),
                            ("settings", lambda: self.show_page("settings")), ("", None), ("quit", self.quit)):
            if not key:
                self.menu.addSeparator()
                continue
            entry = QAction(tr(key, language), self.menu)
            entry.triggered.connect(lambda _=False, act=action: act())
            self.menu.addAction(entry)
            if key == "settings":
                self._dots_entry = QAction(tr("show_button", language), self.menu, checkable=True, checked=self.settings.show_button)
                self._dots_entry.toggled.connect(self._show_button)
                self.menu.addAction(self._dots_entry)

    def _show_button(self, on: bool) -> None:
        if self.settings.show_button != on:
            self.settings.show_button = on
            self.settings.save()
            self._on_setting("show_button")
            if self._window:
                self._window.refresh()

    def _place_button(self) -> None:
        """The dots stand on the desktop while the panel is away, unless the person does not want them there."""
        self.puck.setVisible(self.settings.setup_done and self.settings.show_button and not self.panel.isVisible())

    def _connect(self) -> None:
        self.happened.connect(self._on_event)
        self.heard.connect(self._on_heard)
        self.sentence.connect(self._on_sentence)
        self.ignored.connect(self._on_ignored)
        self.level.connect(self._on_level)
        self.listening.connect(self._on_listening)
        self.trouble.connect(self._on_trouble)
        self.hotkey_pressed.connect(self.talk)
        self.progress.connect(self._on_progress)
        self.downloaded.connect(self._on_downloaded)
        self.tested.connect(lambda text, good: self._window and self._window.show_test(text, good))
        self.panel.talk.connect(self.talk)
        self.panel.entered.connect(self._on_typed)
        self.panel.answered.connect(self._on_answer)
        self.panel.stop.connect(self.engine.stop)
        self.panel.resume.connect(self.engine.resume)
        self.panel.open_window.connect(lambda: self.show_page("history"))
        self.panel.dismissed.connect(lambda: self.listener and self.listener.stop())
        self.panel.dismissed.connect(self._on_hush)
        self.panel.came.connect(self.puck.hide)  # one set of dots at a time
        self.panel.gone.connect(self._place_button)
        self.puck.clicked.connect(self.talk)
        self.puck.menu.connect(lambda where: self.menu.popup(where))

    def start(self) -> None:
        self.tray.show()
        self.engine.reminders.start()
        if self.settings.setup_done:
            self._place_button()
        else:
            self._show_setup()

    def quit(self) -> None:
        self.tray.hide()
        for part in (self.listener, self.speaker, self.engine):
            if part:
                part.close()
        if self.hotkey:
            self.hotkey.stop()
        if self.watcher:
            self.watcher.stop()
        self.desktop.close_all()
        QApplication.quit()

    # Speech ------------------------------------------------------------------------------------------

    def _load_speech(self) -> None:
        """Get ready to listen, with whatever languages have been downloaded."""
        if self.listener:
            self.listener.close()
            self.listener = None
        recogniser = self._make_recogniser()
        if recogniser is None:
            return
        chosen = self.settings.microphone
        listener = Listener(recogniser, microphone=lambda: microphone.Microphone(chosen), names=self._names_soon)
        listener.on_state = self.listening.emit
        listener.on_level = self.level.emit
        listener.on_partial = self.heard.emit
        listener.on_sentence = self.sentence.emit
        listener.on_ignored = lambda heard: self.ignored.emit()
        listener.on_problem = lambda problem: self.trouble.emit(problem.key, problem.details)
        self.listener = listener
        listener.set_hands_free(self.settings.hands_free and self.settings.setup_done)

    def _make_recogniser(self) -> Any:
        ready = [code for code in self.settings.listen_for if models.is_ready(code)]
        offline = None
        if ready:
            from .voice.offline import Offline

            offline = Offline(ready, self.settings.language)
        service = self.settings.speech_engine
        if service == "offline" or not self.keys.get(service):
            return offline
        from .voice.online import Online

        def failed(problem: AiProblem) -> None:
            self.trouble.emit(problem.key, problem.details)

        return Online(service, self.keys.get(service), self.settings.listen_for, self.settings.language, offline, failed,
                      names=lambda: [r.name for r in self.routines.items])

    def _names_soon(self) -> tuple[str, ...]:
        """Names worth expecting. Reading the screen happens elsewhere, so a frozen program cannot make Ishara deaf."""
        self._names_ready.clear()
        threading.Thread(target=self._read_names, name="ishara-names", daemon=True).start()
        self._names_ready.wait(0.12)
        return self._names

    def _read_names(self) -> None:
        try:
            self._names = (*[r.name for r in self.routines.items], *names_on_screen(self.desktop.snapshot()))
        except Exception as exc:
            log.info("names on the screen could not be read: %s", exc)
        self._names_ready.set()

    def _speaking(self, on: bool) -> None:
        if self.listener:
            self.listener.hush(on)

    def talk(self) -> None:
        """The shortcut, the dots or the round button: start listening, or stop."""
        self.speaker.stop()
        self.panel.stop_typing()
        if self.listener is None:
            self.panel.appear()
            self.type()
            return
        if self.listener.listening:
            self.listener.stop()
            return
        self.by_voice = True
        self.panel.appear()
        if not self.engine.is_waiting:
            self.panel.set_steps([])
            self.panel.show_hint(tr("say_something", self.settings.language))
        self.listener.listen(_ANSWERING if self.engine.is_waiting else 8.0)

    def type(self) -> None:
        if self.listener:
            self.listener.stop()
        if sys.platform == "win32":
            from .desktop.windows.toplevel import close_start

            close_start(0.6)  # nothing can take the keyboard while the Start menu has it
        self.panel.start_typing()

    def _on_listening(self, on: bool) -> None:
        self._show_mood()
        if not on and not self._is_busy():
            self.panel.fade_after(2.5)

    def _on_level(self, level: float) -> None:
        self.panel.dots.set_level(level)
        self.puck.dots.set_level(level)

    def _on_heard(self, heard: Heard, settled: bool) -> None:
        self.panel.appear()
        if not self.engine.is_waiting:
            self.panel.show_heard(heard.text, final=False)
        if heard.understood and heard.sure >= STILL_LISTENING:
            self.engine.partial(heard.text, settled)

    def _on_sentence(self, heard: Heard) -> None:
        self.by_voice = True
        self.panel.appear()
        self.engine.submit(heard.text, heard.sure if heard.understood else -1.0)

    def _on_ignored(self) -> None:
        """Talk that was not for Ishara. Take its words off the screen again."""
        if self.engine_state == "idle":
            self.panel.show_hint(tr("say_something", self.settings.language))

    def _on_typed(self, text: str) -> None:
        self.by_voice = False
        self.engine.submit(text)

    def _on_answer(self, value: str) -> None:
        self.engine.answer(value)

    def _listen_while_working(self) -> None:
        """Keep hearing "stop" for as long as something is being done."""
        if self.by_voice and self.listener:
            self.listener.keep_listening(5.0)

    def _stop_everything(self) -> None:
        self.engine.stop()
        self.speaker.stop()

    # What the engine tells -------------------------------------------------------------------------------

    def _is_busy(self) -> bool:
        return self.engine_state in ("working", "asking", "paused", "teaching")

    engine_state = "idle"
    thinking = False
    showing_page = False

    def _show_mood(self) -> None:
        listening = bool(self.listener and self.listener.listening)
        mode = "thinking" if self.thinking else "listening" if listening else "idle"
        self.panel.dots.set_mode(mode)
        self.puck.dots.set_mode(mode)

    def _on_event(self, event: Event) -> None:
        handler = getattr(self, f"_on_{event.kind}", None)
        if handler:
            handler(**event.data)

    def _on_state(self, name: str) -> None:
        self.engine_state = name
        self.panel.stop_button.setVisible(name in ("working", "paused", "teaching"))
        if name == "working":
            self._keep_ears_open.start()
        elif name in ("idle", "asking"):
            self._keep_ears_open.stop()
        if name == "paused":
            self.panel.show_paused()
        elif name == "working":
            self.panel.settle_question()
        elif name == "idle":
            self.thinking = False
            self.panel.settle_question()
            self.panel.fade_after(1.2 if self.showing_page else 6)
            self.showing_page = False
        self._show_mood()

    def _on_request(self, text: str, language: str) -> None:
        if text:
            self.panel.show_heard(text)
            self.panel.appear()

    def _on_steps(self, items: list[str]) -> None:
        self.panel.set_steps(items)

    def _on_step(self, index: int, status: str, text: str) -> None:
        self.panel.set_step(index, status, text)

    def _on_say(self, text: str, language: str, tone: str) -> None:
        self.panel.appear()
        self.panel.show_note(text, tone)
        self.panel.fade_after(1.2 if self.showing_page else min(12.0, 4 + len(text) / 18))
        if self.settings.speak and tone in ("answer", "problem"):
            self.speaker.say(text, language)

    def _on_ask(self, text: str, wants: str, options: list[str], language: str) -> None:
        self.panel.language = language
        self.panel.ask(text, wants, options)
        if self.settings.speak and self.by_voice:
            self.speaker.say(text, language)
        if self.by_voice and self.listener:
            self.listener.listen(_ANSWERING)

    def _on_asked(self) -> None:
        self.panel.settle_question()
        self.panel.stop_typing()

    def _on_cursor(self, x: int, y: int, label: str, press: bool, rect: Any) -> None:
        if self.settings.speed != "fast":
            self.overlay.move_pointer(x, y, label, press)

    def _on_ring(self, rect: Any, label: str) -> None:
        self.panel.make_room(QRect(*self.overlay.to_screen(rect)))
        self.overlay.show_ring(rect, label)
        QTimer.singleShot(9000, lambda: self.overlay.clear() if self.overlay.ring and self.overlay.ring[0] == rect and not self._is_busy() else None)

    def _on_numbers(self, items: list[Any]) -> None:
        self.overlay.show_numbers(items)

    def _on_keys(self, text: str) -> None:
        self.overlay.show_keys(text)

    def _on_clear(self) -> None:
        self.overlay.clear()

    def _on_read(self, text: str, language: str) -> None:
        self.speaker.say(text, language)

    def _on_hush(self) -> None:
        self.speaker.stop()
        self._ringing.stop()

    def _on_reminder(self, text: str, language: str) -> None:
        """Heard, seen on top of everything, and kept by Windows for somebody who is away."""
        self.panel.appear()
        if not self.engine.is_waiting:
            self.panel.set_steps([])
            self.panel.show_heard(text)
        self.panel.fade_after(60)
        self.tray.showMessage(APP_NAME, text, app_icon(), 20_000)
        self._rings = 3
        self._ring()
        self._ringing.start()
        QTimer.singleShot(2500, lambda: self.speaker.say(text, language))

    def _ring(self) -> None:
        self._rings -= 1
        self.desktop.chime()
        if self._rings <= 0:
            self._ringing.stop()

    def _on_lesson(self, title: str, step: int, total: int, text: str) -> None:
        self.panel.show_lesson(text, step, total)
        if text and self.settings.speak:
            self.speaker.say(text, self.engine.language)
        if text and self.by_voice and self.listener:
            self.listener.listen(90)

    def _on_recording(self, on: bool, count: int) -> None:
        self.tray.setToolTip(tr("recording", self.settings.language, count=count) if on else APP_NAME)
        if on:
            self.panel.show_hint(tr("recording", self.settings.language, count=count))

    def _on_dictation(self, on: bool) -> None:
        if self.listener:
            self.listener.dictating = on
            if on:
                self.listener.listen(60)
        self.panel.show_hint(tr("dictating" if on else "say_something", self.settings.language))

    def _on_thinking(self, on: bool, slow: bool = False) -> None:
        self.thinking = on
        if slow:
            self.panel.show_hint(tr("thinking_slowly", self.settings.language))
        self._show_mood()

    def _on_language(self, code: str) -> None:
        self._retranslate()

    def _on_page(self, name: str) -> None:
        self.show_page(name)
        self.showing_page = True  # it covers part of that page, so let it leave soon

    def _on_own_window(self, state: str) -> None:
        window = self._setup if self._setup and self._setup.isActiveWindow() else self._window
        if window:
            {"close": window.close, "minimize": window.showMinimized, "maximize": window.showMaximized}.get(state, window.showNormal)()

    def _on_history(self) -> None:
        self._refresh_window("history")

    def _on_routines(self) -> None:
        self._refresh_window("routines")

    def _on_trouble(self, key: str, details: dict[str, Any]) -> None:
        """Something about listening or a service, rather than about a request."""
        self.panel.appear()
        self.panel.show_note(reply(key, self.settings.language, **details), "problem")
        self.panel.fade_after(9)
        self._show_mood()

    # Ishara's own windows ------------------------------------------------------------------------------------

    def show_page(self, name: str) -> None:
        if self._window is None:
            window = self._window = Window(self.settings, self.history, self.routines, self.hotkey_name)
            window.run_routine.connect(self._run_routine)
            window.undo_entry.connect(self.engine.undo_entry)
            window.try_phrase.connect(self._on_typed)
            window.settings_changed.connect(self._on_setting)
            window.get_speech.connect(lambda code: self._download([code]))
            window.test_ai.connect(self._test_ai)
            window.key_entered.connect(self._on_key)
        self._window.microphones = microphone.names()
        self._window.speech_ready = models.ready()
        self._window.saved_keys = self.keys.services
        self._window.show_page(name if name in ("history", "routines", "help", "settings") else "history")
        self._window.showNormal()
        self._window.raise_()
        self._window.activateWindow()

    def _refresh_window(self, page: str) -> None:
        window = self._window
        if window and window.isVisible() and window.current == page:
            window.refresh()

    def _run_routine(self, name: str) -> None:
        from .core.actions import Action

        self.by_voice = False
        self.engine.run_actions([Action("run_routine", {"name": name})], name)

    def _retranslate(self) -> None:
        self.panel.set_language(self.settings.language)
        self._fill_menu()
        if self._window:
            self._window.retranslate()

    def _on_setting(self, name: str) -> None:
        if name == "language":
            self.engine.language = self.settings.language
            self._retranslate()
        if name in ("listen_for", "speech_engine", "microphone", "language"):
            self._load_speech()
        elif name == "hands_free" and self.listener:
            self.listener.set_hands_free(self.settings.hands_free)
            if self.settings.hands_free and not models.ready():
                self.trouble.emit("hands_free_needs_speech", {})  # "computer" is listened for on this computer only
        elif name == "hotkey":
            self._set_hotkey()
            if self._window:
                self._window.hotkey = self.hotkey_name
        elif name == "speed":
            self.overlay.travel = _TRAVEL[self.settings.speed]
        elif name == "speak" and not self.settings.speak:
            self.speaker.stop()
        elif name == "keep_history_days":
            self.history.keep(self.settings.keep_history_days)
        elif name == "show_button":
            self._place_button()
            self._dots_entry.setChecked(self.settings.show_button)
        elif name == "show_in_recordings":
            show_in_pictures(self.settings.show_in_recordings)
            keep_out_of_pictures(self.panel)
            keep_out_of_pictures(self.puck)
        elif name == "ai_provider":
            self.settings.ai_model = self.settings.ai_address = ""
            self.settings.save()
        if name.startswith("ai_") or name == "share_screen":
            self.engine.brain = self._make_brain()

    def _show_setup(self) -> None:
        self._setup = Setup(self.settings, self.hotkey_name, models.ready())
        self._setup.chosen.connect(lambda _: self._retranslate())
        self._setup.get_speech.connect(self._download)
        self._setup.try_phrase.connect(self._on_typed)
        self._setup.finished.connect(self._setup_finished)
        self._setup.show()

    def _setup_finished(self) -> None:
        self._setup = None
        self._place_button()
        if self.listener:
            self.listener.set_hands_free(self.settings.hands_free)

    # Downloads and AI --------------------------------------------------------------------------------------------

    def _download(self, languages: list[str]) -> None:
        if self._downloading:
            return
        self._downloading = True

        def work() -> None:
            good = True
            for code in languages:
                try:
                    models.download(code, lambda part, c=code: self.progress.emit(c, part))
                except Exception as exc:
                    log.warning("the %s speech model could not be downloaded: %s", code, exc)
                    good = False
            self.downloaded.emit(good)

        threading.Thread(target=work, name="ishara-download", daemon=True).start()

    def _on_progress(self, code: str, part: float) -> None:
        for window in (self._setup, self._window):
            if window:
                window.show_progress(code, part)

    def _on_downloaded(self, good: bool) -> None:
        self._downloading = False
        self._load_speech()
        if self._setup:
            self._setup.speech_done(models.ready(), not good)
        if self._window:
            self._window.speech_ready = models.ready()
            self._window.refresh()
        if not good and not self._setup:
            self.panel.appear()
            self.panel.show_note(tr("download_failed", self.settings.language), "problem")
            self.panel.fade_after(9)

    def _on_key(self, service: str, key: str) -> None:
        self.keys.set(service, key)
        if self._window:
            self._window.saved_keys = self.keys.services
            if not key:
                self._window.refresh()
        self.engine.brain = self._make_brain()
        if service == self.settings.speech_engine:
            self._load_speech()

    def _provider(self) -> Any:
        s = self.settings
        choice = CHOICES.get(s.ai_provider)
        if choice is None or (not choice.is_local and not choice.needs_address and not self.keys.get(choice.id)):
            return None
        return make(choice.id, self.keys.get(choice.id), s.ai_model, s.ai_address if choice.needs_address else "")

    def _make_brain(self) -> Brain | None:
        try:
            provider = self._provider()
        except Exception:
            log.exception("the AI service could not be set up")
            return None
        return Brain(provider, self.settings.share_screen) if provider else None

    def _test_ai(self) -> None:
        language = self.settings.language

        def work() -> None:
            try:
                provider = self._provider()
                if provider is None:
                    raise AiProblem("ai_bad_key", provider=CHOICES[self.settings.ai_provider].label)
                self.tested.emit(tr("test_good", language, seconds=f"{check(provider):.1f}"), True)
            except Problem as problem:
                self.tested.emit(reply(problem.key, language, **problem.details), False)
            except Exception as exc:
                log.exception("the test failed")
                self.tested.emit(reply("ai_error", language, provider=CHOICES[self.settings.ai_provider].label, text=str(exc)[:160]), False)

        threading.Thread(target=work, name="ishara-test", daemon=True).start()


def make_desktop(demo: bool = False) -> Desktop:
    if sys.platform == "win32" and not demo:
        from .desktop.windows.desktop import WindowsDesktop

        return WindowsDesktop()
    from .desktop.fake import FakeDesktop

    return FakeDesktop()


def make_application(arguments: list[str]) -> QApplication:
    application = QApplication(arguments)
    application.setApplicationName(APP_NAME)
    application.setQuitOnLastWindowClosed(False)
    application.setWindowIcon(app_icon())
    theme.load_fonts()
    application.setStyle("Fusion")
    application.setFont(theme.font(16))
    application.setStyleSheet(theme.style())
    return application

