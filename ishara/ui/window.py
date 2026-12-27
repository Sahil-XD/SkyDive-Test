"""Ishara's own window: history, routines, what to say, and settings."""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import datetime
from itertools import groupby
from typing import Any

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QCloseEvent, QGuiApplication
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..ai.providers import CHOICES
from ..core.history import DECLINED, DONE, FAILED, UNDONE, Entry, History
from ..core.routines import Routine, Routines
from ..core.settings import Settings
from ..core.wording import describe
from ..language.grammar import RULES
from ..language.replies import reply, say_date, say_time
from ..language.text import script_of
from .dots import app_icon, mark
from .strings import NAMES, tr
from .theme import ASH, INDIGO_LIFT, MOON, icon

PAGES = ("history", "routines", "help", "settings")
_ICONS = {"history": "history", "routines": "routine", "help": "speech", "settings": "settings"}
_REQUESTS_SHOWN = 60
# Trying these from the help page would be a surprise.
_NOT_BY_CLICK = {"power", "delete_file", "close_window", "dictation", "press_keys", "click", "type_text", "undo", "repeat",
                 "save_routine", "run_routine", "delete_routine", "record_routine", "clear_text", "rename_file", "move_file",
                 "switch_to", "window_state"}


def label(text: str, name: str = "", wrap: bool = True) -> QLabel:
    made = QLabel()
    made.setTextFormat(Qt.TextFormat.PlainText)  # titles of web pages end up here, and as HTML they could load pictures
    made.setText(text)
    made.setObjectName(name)
    made.setWordWrap(wrap)
    return made


def button(text: str, action: Callable[[], Any], name: str = "", picture: str = "") -> QPushButton:
    made = QPushButton(text)
    made.setObjectName(name)
    made.setCursor(Qt.CursorShape.PointingHandCursor)
    if picture:
        made.setIcon(icon(picture, INDIGO_LIFT if name != "main" else MOON, 18))
    made.clicked.connect(lambda: action())
    return made


def rule_line() -> QFrame:
    made = QFrame()
    made.setObjectName("rule")
    return made


def empty(layout: Any) -> None:
    while layout.count():
        item = layout.takeAt(0)
        if widget := item.widget():
            widget.hide()
            widget.setParent(None)
            widget.deleteLater()
        elif inner := item.layout():
            empty(inner)


class _Page(QScrollArea):
    """A page with a title, one explaining sentence, and whatever follows."""

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("page")
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        content.setObjectName("content")
        outer = QHBoxLayout(content)
        outer.setContentsMargins(44, 36, 36, 40)
        column = QWidget()
        column.setMaximumWidth(760)  # long lines are hard to read
        column.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        outer.addWidget(column, 1)
        outer.addStretch(0)
        self.body = QVBoxLayout(column)
        self.body.setContentsMargins(0, 0, 0, 0)
        self.body.setSpacing(10)
        self.setWidget(content)

    def begin(self, title: str, lead: str) -> None:
        empty(self.body)
        self.body.addWidget(label(title, "title"))
        if lead:
            self.body.addWidget(label(lead, "lead"))
        self.body.addSpacing(12)


class Window(QWidget):
    run_routine = Signal(str)
    undo_entry = Signal(int)
    try_phrase = Signal(str)
    settings_changed = Signal(str)  # the name of what changed
    get_speech = Signal(str)  # download recognition for this language
    test_ai = Signal()
    key_entered = Signal(str, str)  # provider, key
    closed = Signal()

    def __init__(self, settings: Settings, history: History, routines: Routines, hotkey: str) -> None:
        super().__init__()
        self.settings, self.history, self.routines, self.hotkey = settings, history, routines, hotkey
        self.microphones: list[str] = []
        self.speech_ready: set[str] = set()
        self.saved_keys: set[str] = set()
        self._progress: dict[str, QProgressBar] = {}
        self.setWindowTitle("Ishara")
        self.setWindowIcon(app_icon())
        room = QGuiApplication.primaryScreen().availableGeometry()
        self.resize(min(1040, room.width() - 60), min(720, room.height() - 80))
        self.setMinimumSize(780, 480)

        side = QWidget()
        side.setObjectName("sidebar")
        side.setFixedWidth(226)
        column = QVBoxLayout(side)
        column.setContentsMargins(16, 24, 16, 18)
        column.setSpacing(4)
        head = QHBoxLayout()
        head.setSpacing(10)
        head.setContentsMargins(8, 0, 0, 18)
        picture = QLabel()
        art = mark(88, ground=None)
        art.setDevicePixelRatio(2)
        picture.setPixmap(art)
        head.addWidget(picture)
        head.addWidget(label("Ishara", "name", wrap=False))
        head.addStretch(1)
        column.addLayout(head)
        self._tabs = QButtonGroup(self)
        self.pages = QStackedWidget()
        self._page: dict[str, _Page] = {}
        for index, name in enumerate(PAGES):
            tab = QPushButton()
            tab.setCheckable(True)
            tab.setCursor(Qt.CursorShape.PointingHandCursor)
            tab.setIcon(icon(_ICONS[name], ASH, 20))
            tab.setIconSize(QSize(20, 20))
            self._tabs.addButton(tab, index)
            column.addWidget(tab)
            self._page[name] = _Page()
            self.pages.addWidget(self._page[name])
        column.addStretch(1)
        self._tabs.idClicked.connect(lambda index: self.show_page(PAGES[index]))
        whole = QHBoxLayout(self)
        whole.setContentsMargins(0, 0, 0, 0)
        whole.setSpacing(0)
        whole.addWidget(side)
        whole.addWidget(self.pages, 1)
        self.retranslate()
        self.show_page("history")

    # Moving around -------------------------------------------------------------------------------

    @property
    def language(self) -> str:
        return self.settings.language

    def t(self, key: str, **details: object) -> str:
        return tr(key, self.language, **details)

    def retranslate(self) -> None:
        for index, name in enumerate(PAGES):
            self._tabs.button(index).setText("  " + self.t(name))
        self.refresh()

    @property
    def current(self) -> str:
        return PAGES[self.pages.currentIndex()]

    def show_page(self, name: str) -> None:
        index = PAGES.index(name)
        self._tabs.button(index).setChecked(True)
        self.pages.setCurrentIndex(index)
        self.refresh()
        self._page[name].setFocus()  # so that the keyboard scrolls it

    def refresh(self) -> None:
        """Draw the current page again. Hidden pages wait until they are looked at."""
        name = self.current
        page = self._page[name]
        place = page.verticalScrollBar().value()
        getattr(self, f"_build_{name}")(page)
        page.body.addStretch(1)
        page.verticalScrollBar().setValue(place)

    def closeEvent(self, event: QCloseEvent) -> None:
        self.closed.emit()
        super().closeEvent(event)

    # History ----------------------------------------------------------------------------------------

    def _build_history(self, page: _Page) -> None:
        page.begin(self.t("history"), self.t("history_lead"))
        entries = [e for e in self.history.entries if e.text]
        if not entries:
            page.body.addWidget(label(self.t("history_empty", hotkey=self.hotkey)))
            return
        requests = [list(steps) for _, steps in groupby(entries, key=lambda e: e.request)]
        day = None
        for steps in list(reversed(requests))[:_REQUESTS_SHOWN]:
            if steps[0].when.date() != day:
                day = steps[0].when.date()
                if day != datetime.now().date():
                    page.body.addSpacing(6)
                    page.body.addWidget(label(say_date(steps[0].when, self.language), "heading"))
            self._add_request(page.body, steps)
        page.body.addSpacing(8)
        line = QHBoxLayout()
        line.addWidget(button(self.t("clear_history"), self._clear_history, "start", "trash"))
        line.addStretch(1)
        page.body.addLayout(line)

    def _add_request(self, body: QVBoxLayout, steps: list[Entry]) -> None:
        body.addWidget(rule_line())
        head = QHBoxLayout()
        head.addWidget(label(steps[0].said or steps[0].text, "said"), 1)
        head.addWidget(label(say_time(steps[0].when, self.language), "quiet", wrap=False), 0, Qt.AlignmentFlag.AlignTop)
        body.addLayout(head)
        for entry in steps:
            line = QHBoxLayout()
            line.setSpacing(12)
            text = label(entry.text)
            line.addWidget(text, 1)
            if entry.status == UNDONE:
                line.addWidget(label(self.t("undone"), "quiet", wrap=False))
            elif entry.status == DECLINED:
                line.addWidget(label(self.t("not_done"), "quiet", wrap=False))
            elif entry.status == FAILED:
                text.setObjectName("problem")
            elif entry.can_undo:
                line.addWidget(button(self.t("undo"), lambda e=entry: self.undo_entry.emit(e.id), "plain", "undo"))
            body.addLayout(line)
        done = [e for e in steps if e.status == DONE and e.said != "••••"]
        if len(done) > 1:
            line = QHBoxLayout()
            line.addWidget(button(self.t("make_routine"), lambda: self._make_routine(done), "start", "routine"))
            line.addStretch(1)
            body.addLayout(line)

    def _make_routine(self, steps: list[Entry]) -> None:
        name, good = QInputDialog.getText(self, self.t("make_routine"), self.t("routine_name"))
        if good and name.strip():
            self.routines.save(name, [e.action for e in steps])
            self.show_page("routines")

    def _clear_history(self) -> None:
        if self._sure(self.t("clear_sure"), self.t("clear_history")):
            self.history.clear()
            self.refresh()

    def _sure(self, question: str, action: str) -> bool:
        box = QMessageBox(self)
        box.setWindowTitle("Ishara")
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setText(question)
        yes = box.addButton(action, QMessageBox.ButtonRole.DestructiveRole)
        box.setDefaultButton(box.addButton(self.t("cancel"), QMessageBox.ButtonRole.RejectRole))
        box.exec()
        return box.clickedButton() is yes

    # Routines ---------------------------------------------------------------------------------------------

    def _build_routines(self, page: _Page) -> None:
        page.begin(self.t("routines"), self.t("routines_lead"))
        if not self.routines.items:
            page.body.addWidget(label(self.t("routines_empty")))
            return
        for routine in self.routines.items:
            page.body.addWidget(rule_line())
            head = QHBoxLayout()
            head.setSpacing(6)
            head.addWidget(label(routine.name, "said"), 1)
            head.addWidget(button(self.t("run"), lambda r=routine: self.run_routine.emit(r.name), "main", "play"))
            head.addWidget(button(self.t("rename"), lambda r=routine: self._rename(r), "plain", "edit"))
            head.addWidget(button(self.t("delete"), lambda r=routine: self._delete(r), "plain", "trash"))
            page.body.addLayout(head)
            for index, step in enumerate(routine.steps):
                line = QHBoxLayout()
                line.setSpacing(2)
                line.addWidget(label(f"{index + 1}.  {describe(step, self.language)}"), 1)
                for picture, key, move in (("up", "move_up", -1), ("down", "move_down", 1)):
                    arrow = button("", lambda r=routine, i=index, m=move: self._move(r, i, m), "plain", picture)
                    arrow.setAccessibleName(self.t(key))
                    arrow.setToolTip(self.t(key))
                    arrow.setEnabled(0 <= index + move < len(routine.steps))
                    line.addWidget(arrow)
                remove = button("", lambda r=routine, i=index: self._remove_step(r, i), "plain", "close")
                remove.setAccessibleName(self.t("remove_step"))
                remove.setToolTip(self.t("remove_step"))
                remove.setEnabled(len(routine.steps) > 1)
                line.addWidget(remove)
                page.body.addLayout(line)

    def _rename(self, routine: Routine) -> None:
        name, good = QInputDialog.getText(self, self.t("rename"), self.t("routine_name"), text=routine.name)
        if good and name.strip():
            routine.name = name.strip()
            self._routines_changed()

    def _delete(self, routine: Routine) -> None:
        if self._sure(reply("ask_routine_delete", self.language, name=routine.name), self.t("delete")):
            self.routines.remove(routine)
            self.refresh()

    def _move(self, routine: Routine, index: int, by: int) -> None:
        steps = routine.steps
        steps[index], steps[index + by] = steps[index + by], steps[index]
        self._routines_changed()

    def _remove_step(self, routine: Routine, index: int) -> None:
        del routine.steps[index]
        self._routines_changed()

    def _routines_changed(self) -> None:
        self.routines.write()
        self.refresh()

    # What to say ----------------------------------------------------------------------------------------------

    def _build_help(self, page: _Page) -> None:
        page.begin(self.t("help"), self.t("help_lead"))
        topics: dict[str, list[Any]] = {name: [] for name in ("open", "message", "search", "type", "remind", "ask")}  # the most wanted first
        for one in RULES:
            topics.setdefault(one.topic, []).append(one)
        for topic, rules in topics.items():
            chosen = [e for r in rules if (e := self._example(r.examples))]
            if not chosen:
                continue
            page.body.addSpacing(10)
            page.body.addWidget(label(self.t(f"topic_{topic}"), "heading"))
            examples = QVBoxLayout()
            examples.setSpacing(0)
            page.body.addLayout(examples)
            for start in range(0, len(chosen), 2):
                line = QHBoxLayout()
                line.setSpacing(10)
                for example in chosen[start:start + 2]:
                    words = button(f"“{_as_written(example)}”", lambda e=example: self.try_phrase.emit(e), "example")
                    words.setEnabled(not any(name in _NOT_BY_CLICK for name in _actions_of(example, self.language)))
                    words.setToolTip("" if words.isEnabled() else self.t("help_risky"))
                    line.addWidget(words, 1)
                if len(chosen[start:start + 2]) == 1:
                    line.addStretch(1)
                examples.addLayout(line)

    def _example(self, examples: tuple[str, ...]) -> str:
        """The example in the person's language, or in English if there is none."""
        return next((e for e in examples if script_of(e) == self.language), examples[0] if examples else "")

    # Settings -----------------------------------------------------------------------------------------------------

    def _build_settings(self, page: _Page) -> None:
        page.begin(self.t("settings"), "")
        body, s = page.body, self.settings
        self._progress = {}

        self._heading(body, "language", first=True)
        self._choice(body, "language_of_app", list(NAMES.items()), s.language, "language")

        self._heading(body, "listening_heading")
        body.addWidget(label(self.t("languages_heard"), "quiet"))
        for code, name in NAMES.items():
            self._speech_language(body, code, name)
        self._choice(body, "speech_engine", [("offline", self.t("engine_offline"))] + [
            (e, self.t("engine_online", name=n)) for e, n in (("gemini", "Gemini"), ("sarvam", "Sarvam"), ("groq", "Groq"), ("openai", "OpenAI"))],
            s.speech_engine, "speech_engine")
        if s.speech_engine != "offline":
            self._key_box(body, s.speech_engine, {"gemini": "https://aistudio.google.com/apikey", "sarvam": "https://dashboard.sarvam.ai",
                                                  "groq": "https://console.groq.com/keys", "openai": "https://platform.openai.com/api-keys"}[s.speech_engine])
        self._choice(body, "microphone", [("", self.t("default_microphone"))] + [(m, m) for m in self.microphones], s.microphone, "microphone")
        self._tick(body, "hands_free")
        self._tick(body, "speak", "speak_replies")

        self._heading(body, "ai")
        body.addWidget(label(self.t("ai_lead"), "quiet"))
        self._ai(body)

        self._heading(body, "behaviour")
        self._choice(body, "speed", [(k, self.t(k)) for k in ("slow", "normal", "fast")], s.speed, "speed")
        self._tick(body, "start_early")
        self._tick(body, "pause_on_mouse")
        self._tick(body, "careful")
        body.addWidget(label(self.t("always_asks"), "quiet"))
        self._tick(body, "show_button")
        self._tick(body, "show_in_recordings")
        self._choice(body, "hotkey", [(k, k.replace("+", " + ").title()) for k in ("ctrl+alt+space", "ctrl+alt+i", "ctrl+shift+f9", "f8")], s.hotkey, "hotkey")

        self._heading(body, "privacy")
        self._choice(body, "keep_history", [(0, self.t("days_0")), (7, self.t("days_7")), (30, self.t("days_30"))], s.keep_history_days, "keep_history_days")

    def _heading(self, body: QVBoxLayout, key: str, first: bool = False) -> None:
        if not first:
            body.addSpacing(14)
            body.addWidget(rule_line())
            body.addSpacing(4)
        body.addWidget(label(self.t(key), "heading"))

    def _row(self, body: QVBoxLayout, key: str, widget: QWidget) -> None:
        line = QHBoxLayout()
        line.setSpacing(16)
        words = label(self.t(key))
        words.setFixedWidth(210)
        words.setBuddy(widget)
        widget.setAccessibleName(self.t(key))
        line.addWidget(words)
        line.addWidget(widget, 1)
        body.addLayout(line)

    def _choice(self, body: QVBoxLayout, key: str, options: list[tuple[Any, str]], current: Any, name: str) -> QComboBox:
        box = QComboBox()
        for value, text in options:
            box.addItem(text, value)
        box.setCurrentIndex(max(0, box.findData(current)))
        box.activated.connect(lambda _: self._change(name, box.currentData()))
        box.wheelEvent = lambda event: event.ignore()  # scrolling the page must not change it
        self._row(body, key, box)
        return box

    def _tick(self, body: QVBoxLayout, name: str, key: str = "") -> None:
        box = QCheckBox(self.t(key or name))
        box.setChecked(getattr(self.settings, name))
        box.toggled.connect(lambda on: self._change(name, on))
        body.addWidget(box)

    def _change(self, name: str, value: Any) -> None:
        if getattr(self.settings, name) == value:
            return
        setattr(self.settings, name, value)
        self.settings.save()
        self.settings_changed.emit(name)
        if name in ("language", "speech_engine", "ai_provider"):
            self.retranslate()

    def _speech_language(self, body: QVBoxLayout, code: str, name: str) -> None:
        line = QHBoxLayout()
        box = QCheckBox(name)
        box.setChecked(code in self.settings.listen_for)
        box.toggled.connect(lambda on: self._listen_for(code, on))
        line.addWidget(box)
        line.addStretch(1)
        if self.settings.speech_engine == "offline":
            if code in self.speech_ready:
                line.addWidget(label(self.t("downloaded"), "good", wrap=False))
            else:
                bar = QProgressBar()
                bar.setFixedWidth(150)
                bar.hide()
                self._progress[code] = bar
                line.addWidget(bar)
                from ..voice.models import MODELS

                line.addWidget(button(f"{self.t('download')} ({MODELS[code].megabytes} MB)", lambda: self._download(code), "", "down"))
        body.addLayout(line)

    def _listen_for(self, code: str, on: bool) -> None:
        chosen = [c for c in NAMES if (on if c == code else c in self.settings.listen_for)]
        self._change("listen_for", chosen or [self.language])
        if not chosen:
            self.refresh()

    def _download(self, code: str) -> None:
        self._progress[code].show()
        self.get_speech.emit(code)

    def show_progress(self, code: str, part: float) -> None:
        if bar := self._progress.get(code):
            try:
                bar.show()
                bar.setValue(round(part * 100))
            except RuntimeError:
                pass  # the page has been drawn again since

    def _key_box(self, body: QVBoxLayout, provider: str, page_with_keys: str, action: str = "get_key") -> None:
        line = QHBoxLayout()
        line.setSpacing(16)
        words = label(self.t("key"))
        words.setFixedWidth(210)
        box = QLineEdit()
        box.setEchoMode(QLineEdit.EchoMode.Password)
        box.setPlaceholderText("••••••••" if provider in self.saved_keys else "")
        box.setAccessibleName(self.t("key"))
        box.editingFinished.connect(lambda: box.text().strip() and self.key_entered.emit(provider, box.text().strip()))
        line.addWidget(words)
        line.addWidget(box, 1)
        if provider in self.saved_keys:
            line.addWidget(button(self.t("remove_key"), lambda: self.key_entered.emit(provider, ""), "plain"))
        line.addWidget(button(self.t(action), lambda: _browse(page_with_keys), "plain"))
        body.addLayout(line)

    def _ai(self, body: QVBoxLayout) -> None:
        s = self.settings
        options = [("", self.t("ai_none"))] + [(c.id, f"{c.label} ({self.t('free')})" if c.free else c.label) for c in CHOICES.values()]
        service = self._choice(body, "service", options, s.ai_provider, "ai_provider")
        service.activated.connect(lambda _: None)
        choice = CHOICES.get(s.ai_provider)
        if choice is None:
            return
        body.addWidget(label(choice.notes[("en", "hi", "gu").index(self.language)], "quiet"))
        if choice.is_local:
            line = QHBoxLayout()
            line.addWidget(button(self.t("get_program"), lambda: _browse(choice.key_page), "plain"))
            line.addStretch(1)
            body.addLayout(line)
        else:
            self._key_box(body, choice.id, choice.key_page)
        model = QComboBox()
        model.setEditable(True)
        for name, about in choice.models:
            model.addItem(name)
            model.setItemData(model.count() - 1, about, Qt.ItemDataRole.ToolTipRole)
        model.setCurrentText(s.ai_model or choice.models[0][0])
        model.currentTextChanged.connect(lambda text: self._change("ai_model", text.strip()))
        self._row(body, "model", model)
        if choice.needs_address:
            address = QLineEdit(s.ai_address or "http://localhost:1234/v1")
            address.editingFinished.connect(lambda: self._change("ai_address", address.text().strip()))
            self._row(body, "address", address)
        self._choice(body, "share_screen", [(k, self.t(f"share_{k}")) for k in ("ask", "never", "always")], s.share_screen, "share_screen")
        line = QHBoxLayout()
        line.addWidget(button(self.t("test"), self._test, "main"))
        self.test_result = label("")
        line.addWidget(self.test_result, 1)
        body.addLayout(line)

    def _test(self) -> None:
        self.setFocus()  # finishes typing in the key box
        self.show_test(self.t("testing"), None)
        self.test_ai.emit()

    def show_test(self, text: str, good: bool | None) -> None:
        try:
            self.test_result.setObjectName({True: "good", False: "problem", None: "quiet"}[good])
            self.test_result.style().unpolish(self.test_result)
            self.test_result.style().polish(self.test_result)
            self.test_result.setText(text)
        except (RuntimeError, AttributeError):
            pass


def _actions_of(example: str, language: str) -> list[str]:
    from ..language.parser import parse

    return [a.name for a in parse(example, language).actions]


def _as_written(example: str) -> str:
    """The rules are in small letters, because speech has no capitals."""
    return re.sub(r"\bi\b", "I", example)


def _browse(address: str) -> None:
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QDesktopServices

    QDesktopServices.openUrl(QUrl(address))
