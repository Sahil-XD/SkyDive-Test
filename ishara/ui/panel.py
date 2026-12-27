"""The floating panel: what Ishara heard, what it is doing, and its questions.

It stays out of the way. It never takes the keyboard from the program in use
unless the person starts typing in it, and it fades once there is nothing to say.
"""

from __future__ import annotations

import time
from collections.abc import Callable

from PySide6.QtCore import QPoint, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QGuiApplication, QKeyEvent, QMouseEvent, QPainter, QPainterPath
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from .dots import Dots, paint_dot
from .overlay import keep_out_of_pictures, shadow
from .strings import tr
from .theme import (
    ASH,
    HENNA,
    ICON_SIZE,
    INDIGO,
    INDIGO_DEEP,
    INDIGO_LIFT,
    MOON,
    SEMIBOLD,
    TURMERIC,
    VERMILION,
    faded,
    font,
    icon,
)

_WIDTH, _MARGIN = 600, 22  # the margin leaves room for the shadow
_TOP = Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool
_STEPS_SHOWN = 5


def _discard(widget: QWidget) -> None:
    """Remove a widget now. Deleting alone waits, and it would be seen until then."""
    widget.hide()
    widget.setParent(None)
    widget.deleteLater()


def _plain_label(text: str = "") -> QLabel:
    """Names of pages and files are shown here. Read as HTML, they could hide words or load pictures."""
    made = QLabel()
    made.setTextFormat(Qt.TextFormat.PlainText)
    made.setText(text)
    return made


class _Icon(QPushButton):
    """A small round button with only a picture, and its name for screen readers."""

    def __init__(self, name: str, label: str) -> None:
        super().__init__()
        self.setFixedSize(38, 38)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.name = name
        self.relabel(label)
        self.setIcon(icon(name, MOON))
        self.setIconSize(ICON_SIZE)
        self.setStyleSheet(f"QPushButton {{ background: transparent; border: 2px solid transparent; border-radius: 19px; }}"
                           f"QPushButton:hover {{ background: {INDIGO_LIFT}; }} QPushButton:focus {{ border-color: {TURMERIC}; }}")

    def relabel(self, label: str) -> None:
        self.setToolTip(label)
        self.setAccessibleName(label)


class _Step(QWidget):
    """One line in the list of steps. Its dot shows how it is going."""

    def __init__(self, text: str) -> None:
        super().__init__()
        self.text, self.status = text, "waiting"
        self.setFixedHeight(28)

    def paintEvent(self, _: object) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        colours = {"waiting": faded(ASH, 0.45), "running": TURMERIC, "done": HENNA, "failed": VERMILION, "declined": ASH, "undone": ASH}
        bright = {"waiting": ASH, "declined": ASH, "undone": ASH}.get(self.status, MOON)
        paint_dot(painter, 11, 14, 6.5 if self.status == "running" else 5.5, colours.get(self.status, ASH), INDIGO)
        painter.setFont(font(16))
        painter.setPen(QColor(bright))
        room = self.rect().adjusted(46, 0, 0, 0)  # in line with the words above
        painter.drawText(room, Qt.AlignmentFlag.AlignVCenter, painter.fontMetrics().elidedText(self.text, Qt.TextElideMode.ElideRight, room.width()))


def _button(text: str, strong: bool = False) -> QPushButton:
    made = QPushButton(text)
    made.setCursor(Qt.CursorShape.PointingHandCursor)
    made.setMinimumHeight(42)
    made.setFont(font(17, SEMIBOLD))
    back, over, colour = (TURMERIC, "#FFCA2E", INDIGO_DEEP) if strong else (INDIGO_LIFT, "#3C4AA6", MOON)
    made.setStyleSheet(f"QPushButton {{ background: {back}; color: {colour}; border: 2px solid transparent; border-radius: 11px; padding: 6px 22px; }}"
                       f"QPushButton:hover {{ background: {over}; }} QPushButton:focus {{ border-color: {MOON}; }}")
    return made


class Panel(QWidget):
    # Nobody can read a question faster than this. A click on Yes before then was
    # meant for something else, such as the question before.
    quickest_yes = 0.7

    talk = Signal()  # start or stop listening
    entered = Signal(str)
    answered = Signal(str)
    stop = Signal()
    resume = Signal()
    open_window = Signal()
    dismissed = Signal()  # closed by the person
    came = Signal()
    gone = Signal()

    def __init__(self, language: str) -> None:
        super().__init__(None, _TOP | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.language = language
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle("Ishara")
        self._steps: list[_Step] = []
        self._asked_at = 0.0
        self._drag: QPoint | None = None
        self._moved_to: QPoint | None = None  # where the person has dragged it: middle of the bottom edge
        self._keep_open = False
        self._at_top = False
        self.hold: Callable[[], bool] = lambda: False  # true while it should stay, such as while listening

        self.dots = Dots(46)
        self.dots.setCursor(Qt.CursorShape.PointingHandCursor)
        self.heard = _plain_label()
        self.heard.setFont(font(21, SEMIBOLD))
        self.heard.setWordWrap(True)
        self.heard.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.box = QLineEdit()
        self.box.setFont(font(20))
        self.box.setStyleSheet(f"QLineEdit {{ background: {INDIGO_DEEP}; color: {MOON}; border: 2px solid {INDIGO_LIFT}; border-radius: 11px;"
                               f" padding: 7px 13px; selection-background-color: {TURMERIC}; selection-color: {INDIGO_DEEP}; }}"
                               f"QLineEdit:focus {{ border-color: {TURMERIC}; }}")
        self.box.returnPressed.connect(self._enter)
        self.box.hide()
        self.stop_button, self.type_button = _Icon("stop", ""), _Icon("keyboard", "")
        self.menu_button, self.hide_button = _Icon("menu", ""), _Icon("close", "")
        self.stop_button.clicked.connect(self.stop)
        self.type_button.clicked.connect(self.start_typing)
        self.menu_button.clicked.connect(self.open_window)
        self.hide_button.clicked.connect(self.dismiss)
        self.stop_button.hide()

        top = QHBoxLayout()
        top.setSpacing(12)
        top.addWidget(self.dots, 0, Qt.AlignmentFlag.AlignTop)
        middle = QVBoxLayout()
        middle.setContentsMargins(0, 8, 0, 4)
        middle.addWidget(self.heard)
        middle.addWidget(self.box)
        top.addLayout(middle, 1)
        buttons = QHBoxLayout()
        buttons.setSpacing(2)
        buttons.setContentsMargins(0, 4, 0, 0)
        for button in (self.stop_button, self.type_button, self.menu_button, self.hide_button):
            buttons.addWidget(button, 0, Qt.AlignmentFlag.AlignTop)
        top.addLayout(buttons)

        self.list = QVBoxLayout()
        self.list.setSpacing(1)
        self.list.setContentsMargins(12, 0, 8, 0)
        self.note = _plain_label()
        self.note.setFont(font(17))
        self.note.setWordWrap(True)
        self.note.setContentsMargins(58, 0, 8, 0)
        self.question = _plain_label()
        self.question.setFont(font(20, SEMIBOLD))
        self.question.setWordWrap(True)
        self.question.setStyleSheet(f"color: {MOON};")
        self.question.setContentsMargins(58, 0, 8, 0)
        self.actions = QHBoxLayout()
        self.actions.setSpacing(10)
        self.actions.setContentsMargins(58, 2, 0, 2)

        whole = QVBoxLayout(self)
        whole.setContentsMargins(_MARGIN + 18, _MARGIN + 12, _MARGIN + 14, _MARGIN + 16)
        whole.setSpacing(10)
        whole.addLayout(top)
        whole.addLayout(self.list)
        whole.addWidget(self.note)
        whole.addWidget(self.question)
        whole.addLayout(self.actions)
        for part in (self.note, self.question):
            part.hide()

        self._fade = QTimer(self, singleShot=True)
        self._fade.timeout.connect(self._leave)
        self.set_language(language)
        keep_out_of_pictures(self)

    # Words -----------------------------------------------------------------------------------------

    def set_language(self, language: str) -> None:
        self.language = language
        self.stop_button.relabel(tr("stop", language))
        self.type_button.relabel(tr("type", language))
        self.menu_button.relabel(tr("open_window", language))
        self.hide_button.relabel(tr("hide", language))
        self.box.setPlaceholderText(tr("type_here", language))
        self.dots.setToolTip(tr("talk", language))

    def show_hint(self, text: str) -> None:
        self.heard.setStyleSheet(f"color: {ASH};")
        self.heard.setFont(font(19))
        self.heard.setText(text)
        self._refresh()

    def show_heard(self, text: str, final: bool = True) -> None:
        """What was understood. Fainter while it can still change."""
        self.heard.setStyleSheet(f"color: {MOON if final else ASH};")
        self.heard.setFont(font(21, SEMIBOLD))
        self.heard.setText(text)
        self._refresh()

    def show_note(self, text: str, tone: str) -> None:
        if any(step.text == text for step in self._steps):
            text = ""  # the list already says so
        colour = {"problem": "#FF9AA6", "good": "#8FE0BA", "question": MOON}.get(tone, MOON)
        self.note.setStyleSheet(f"color: {colour};")
        self.note.setText(text)
        self.note.setVisible(bool(text))
        self._refresh()

    # Steps ------------------------------------------------------------------------------------------------

    def set_steps(self, items: list[str]) -> None:
        for step in self._steps:
            _discard(step)
        self._steps = []
        self.show_note("", "")
        for text in items:
            self._add_step(text)
        self._refresh()

    def _add_step(self, text: str) -> None:
        step = _Step(text)
        self._steps.append(step)
        self.list.addWidget(step)

    def set_step(self, index: int, status: str, text: str) -> None:
        while index >= len(self._steps):  # the AI decides on steps as it goes
            self._add_step(text)
        step = self._steps[index]
        step.status = status
        if status not in ("failed", "declined"):  # the reason is shown below the list
            step.text = text
        step.update()
        # A long task shows its latest steps.
        last = max(index + 1, min(len(self._steps), _STEPS_SHOWN))
        for i, one in enumerate(self._steps):
            one.setVisible(last - _STEPS_SHOWN <= i < last)
        self._refresh()

    # Questions -------------------------------------------------------------------------------------------------

    def ask(self, text: str, wants: str, options: list[str]) -> None:
        self._asked_at = time.monotonic()
        self._clear_actions()
        self.question.setText(text)
        self.question.show()
        self.show_note("", "")
        language = self.language
        if wants == "yes_no":
            self._add_action(tr("yes", language), "yes", strong=True)
            self._add_action(tr("no", language), "no")
        elif wants == "choice":
            for number, _ in enumerate(options[:9], 1):
                self._add_action(str(number), str(number))
        elif wants == "name":
            self.start_typing()
        self._stay()

    def show_lesson(self, text: str, step: int, total: int) -> None:
        self._clear_actions()
        self.question.setText(text)
        self.question.setVisible(bool(text))
        self.show_note("", "")
        if text:
            label = tr("step_of", self.language, step=step, total=total) if total else tr("step", self.language, step=step)
            self.show_hint(label)
            self._add_action(tr("next", self.language), "next", strong=True)
            self._add_action(tr("do_it", self.language), "do")
            self._stay()

    def show_paused(self) -> None:
        self._clear_actions()
        self.question.setText(tr("paused", self.language))
        self.question.show()
        self._add_action(tr("continue", self.language), "continue", strong=True)
        self._add_action(tr("stop", self.language), "stop")
        self._stay()

    def settle_question(self) -> None:
        self._clear_actions()
        self.question.hide()
        self._refresh()

    def _add_action(self, label: str, value: str, strong: bool = False) -> None:
        button = _button(label, strong)
        button.clicked.connect(lambda: self._choose(value))
        self.actions.addWidget(button)
        if self.actions.count() == 1:
            self.actions.addStretch(1)
        else:
            self.actions.removeWidget(button)
            self.actions.insertWidget(self.actions.count() - 1, button)

    def _choose(self, value: str) -> None:
        if value == "yes" and time.monotonic() - self._asked_at < self.quickest_yes:
            return
        if value == "continue":
            self.resume.emit()
        elif value == "stop":
            self.stop.emit()
        else:
            self.answered.emit(value)

    def _clear_actions(self) -> None:
        while self.actions.count():
            if widget := self.actions.takeAt(0).widget():
                _discard(widget)

    # Typing -----------------------------------------------------------------------------------------------------------

    def start_typing(self) -> None:
        """Take the keyboard, which is only right when the person asks for it."""
        self.setWindowFlag(Qt.WindowType.WindowDoesNotAcceptFocus, False)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, False)
        self.heard.hide()
        self.box.show()
        self.appear()
        self._stay()
        self.activateWindow()
        self.raise_()
        self.box.setFocus()

    def stop_typing(self) -> None:
        if self.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus:
            return
        shown = self.isVisible()
        self.box.clear()
        self.box.hide()
        self.heard.show()
        self.setWindowFlag(Qt.WindowType.WindowDoesNotAcceptFocus, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        if shown:
            self.appear()

    def _enter(self) -> None:
        text = self.box.text().strip()
        self.stop_typing()
        if text:
            self.entered.emit(text)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.stop_typing()
            self.dismiss()
        else:
            super().keyPressEvent(event)

    # Coming and going ----------------------------------------------------------------------------------------------------

    def appear(self) -> None:
        self._fade.stop()
        if not self.isVisible():
            self.show()
        self._refresh()

    def fade_after(self, seconds: float) -> None:
        self._keep_open = False
        self._fade.start(round(seconds * 1000))

    def _stay(self) -> None:
        self._keep_open = True
        self.appear()

    def dismiss(self) -> None:
        self.stop_typing()
        self._keep_open = False
        self._fade.stop()
        self.hide()
        self.dismissed.emit()

    def _leave(self) -> None:
        if self.hold():
            self._fade.start(800)
        elif not self._keep_open and not self.box.isVisible():
            self.hide()

    def _refresh(self) -> None:
        """Grow upwards: the bottom edge stays where it is."""
        self.setFixedWidth(min(_WIDTH, QGuiApplication.primaryScreen().availableGeometry().width() - 16) + 2 * _MARGIN)
        self.layout().activate()
        height = self.layout().heightForWidth(self.width()) if self.layout().hasHeightForWidth() else self.sizeHint().height()
        self.resize(self.width(), max(height, self.layout().minimumSize().height()))
        self._place()
        self.update()

    def resizeEvent(self, _: object) -> None:
        self._place()  # it also grows by itself, once new buttons know their size

    def _place(self) -> None:
        if self._moved_to:
            middle = self._moved_to
        else:
            area = QGuiApplication.primaryScreen().availableGeometry()
            middle = QPoint(area.center().x(), area.top() + self.height() - 6 if self._at_top else area.bottom() - 6)
        self.move(middle.x() - self.width() // 2, middle.y() - self.height())

    def make_room(self, spot: QRect) -> None:
        """Move to the other end of the screen if something being pointed at is behind the panel."""
        if not self.isVisible() or self._moved_to is not None:
            return

        def hidden() -> int:
            behind = self.geometry().adjusted(_MARGIN, _MARGIN, -_MARGIN, -_MARGIN).intersected(spot)
            return max(0, behind.width()) * max(0, behind.height())

        if before := hidden():
            for _ in range(2):  # there, and back again if that is no better
                self._at_top = not self._at_top
                self._place()
                if hidden() < before:
                    return

    def hideEvent(self, _: object) -> None:
        self._at_top = False
        self.gone.emit()

    def showEvent(self, _: object) -> None:
        keep_out_of_pictures(self)  # again each time, since Windows forgets it when the window changes kind
        self.came.emit()

    # Drawing and dragging -----------------------------------------------------------------------------------------------------

    def paintEvent(self, _: object) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        body = QPainterPath()
        body.addRoundedRect(QRectF(self.rect()).adjusted(_MARGIN, _MARGIN, -_MARGIN, -_MARGIN), 20, 20)
        shadow(painter, body)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(INDIGO))
        painter.drawPath(body)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            if self.dots.geometry().contains(event.position().toPoint()):
                self.talk.emit()
            else:
                self._drag = event.globalPosition().toPoint() - QPoint(self.x() + self.width() // 2, self.y() + self.height())

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag is not None:
            self._moved_to = event.globalPosition().toPoint() - self._drag
            self._refresh()

    def mouseReleaseEvent(self, _: QMouseEvent) -> None:
        self._drag = None


class Puck(QWidget):
    """A small button that is always there, for people who would rather click than remember a shortcut."""

    clicked = Signal()
    menu = Signal(QPoint)

    def __init__(self) -> None:
        super().__init__(None, _TOP | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFixedSize(78, 78)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName("Ishara")
        self.dots = Dots(40, parent=self)
        self.dots.move(19, 19)
        self.dots.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._press: QPoint | None = None
        self._dragged = False
        area = QGuiApplication.primaryScreen().availableGeometry()
        self.move(area.right() - 84, area.bottom() - 84)
        keep_out_of_pictures(self)

    def paintEvent(self, _: object) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        body = QPainterPath()
        body.addEllipse(QRectF(self.rect()).adjusted(12, 12, -12, -12))
        shadow(painter, body, 10)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(INDIGO))
        painter.drawPath(body)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        self._press, self._dragged = event.globalPosition().toPoint() - self.pos(), False

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._press is not None:
            goal = event.globalPosition().toPoint() - self._press
            if self._dragged or (goal - self.pos()).manhattanLength() > 8:
                self._dragged = True
                self.move(goal)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.RightButton:
            self.menu.emit(event.globalPosition().toPoint())
        elif self._press is not None and not self._dragged:
            self.clicked.emit()
        self._press = None
