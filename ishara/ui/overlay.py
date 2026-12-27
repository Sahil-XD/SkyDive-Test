"""What Ishara draws over the screen: its pointer, rings, numbers and keys.

Clicks pass straight through to the programs underneath.
"""

from __future__ import annotations

import os
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFontMetricsF, QGuiApplication, QPainter, QPainterPath, QPen, QScreen
from PySide6.QtWidgets import QWidget

from ..desktop.base import Rect
from .dots import paint_dot, paint_ring
from .theme import INDIGO, INDIGO_DEEP, MOON, SEMIBOLD, TURMERIC, faded, font

_FLOATING = (Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool
             | Qt.WindowType.WindowTransparentForInput | Qt.WindowType.WindowDoesNotAcceptFocus | Qt.WindowType.NoDropShadowWindowHint)

_WRAPPED = int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter) | int(Qt.TextFlag.TextWordWrap)


@dataclass
class _Pointer:
    x: float
    y: float
    from_x: float
    from_y: float
    started: float
    seconds: float
    label: str
    press: bool


class Overlay:
    """One transparent sheet over each monitor, all showing the same state."""

    def __init__(self) -> None:
        self.pointer: _Pointer | None = None
        self.ring: tuple[Rect, str] | None = None
        self.ring_since = 0.0
        self.numbers: list[tuple[int, Rect]] = []
        self.keys = ""
        self.keys_until = 0.0
        self.travel = 0.22
        self.calm = False
        self.avoid: Callable[[], QRect | None] = lambda: None  # where the panel is, so that labels keep out of it
        self._sheets: list[_Sheet] = []
        self._timer = QTimer(interval=16)
        self._timer.timeout.connect(self._tick)
        app = QGuiApplication.instance()
        assert isinstance(app, QGuiApplication)
        app.screenAdded.connect(self._rebuild)
        app.screenRemoved.connect(self._rebuild)
        self._rebuild()

    def _rebuild(self, *_: object) -> None:
        for sheet in self._sheets:
            sheet.close()
        self._sheets = [_Sheet(self, screen) for screen in QGuiApplication.screens()]

    # What to show -------------------------------------------------------------------------

    def move_pointer(self, x: int, y: int, label: str, press: bool) -> None:
        old = self.pointer
        start = (old.x, old.y) if old else (x + 90, y + 70)
        self.pointer = _Pointer(x, y, *start, time.monotonic(), 0.001 if self.calm else self.travel, label, press)
        self._wake()

    def show_ring(self, rect: Rect, label: str) -> None:
        if self.ring is None or self.ring[0] != rect:
            self.ring_since = time.monotonic()
        self.ring = rect, label
        self._wake()

    def to_screen(self, rect: Rect) -> tuple[int, int, int, int]:
        """Real pixels to the units that windows are placed in."""
        for screen in QGuiApplication.screens():
            area, ratio = screen.geometry(), screen.devicePixelRatio()
            if QRect(area.x(), area.y(), round(area.width() * ratio), round(area.height() * ratio)).contains(*rect.center):
                return (round(area.x() + (rect.x - area.x()) / ratio), round(area.y() + (rect.y - area.y()) / ratio),
                        round(rect.width / ratio), round(rect.height / ratio))
        return rect.x, rect.y, rect.width, rect.height

    def show_numbers(self, items: list[tuple[int, Rect]]) -> None:
        self.numbers = items
        self._wake()

    def show_keys(self, text: str, seconds: float = 1.6) -> None:
        self.keys, self.keys_until = text, time.monotonic() + seconds
        self._wake()

    def clear(self) -> None:
        self.ring, self.keys = None, ""
        self._wake()

    def clear_all(self) -> None:
        self.pointer, self.numbers = None, []
        self.clear()

    # Drawing -----------------------------------------------------------------------------------

    @property
    def busy(self) -> bool:
        return bool(self.pointer or self.ring or self.numbers or self.keys)

    def _wake(self) -> None:
        for sheet in self._sheets:
            if self.busy and not sheet.isVisible():
                keep_out_of_pictures(sheet)
            sheet.setVisible(self.busy)
            sheet.update()
        if self.busy and not self._timer.isActive():
            self._timer.start()

    def _tick(self) -> None:
        now = time.monotonic()
        if self.keys and now > self.keys_until:
            self.keys = ""
        if self.pointer and now > self.pointer.started + self.pointer.seconds + 1.1:
            self.pointer = None
        if not self.busy:
            self._timer.stop()
            for sheet in self._sheets:
                sheet.hide()
            return
        if self.pointer or self.keys or (self.ring and not self.calm):
            for sheet in self._sheets:
                sheet.update()


class _Sheet(QWidget):
    def __init__(self, overlay: Overlay, screen: QScreen) -> None:
        super().__init__(None, _FLOATING)
        self.overlay = overlay
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setScreen(screen)
        self.setGeometry(screen.geometry())
        self._screen = screen
        keep_out_of_pictures(self)

    def _local(self, x: float, y: float) -> QPointF:
        """Real pixels to this sheet's own units, which display scaling makes bigger."""
        area, ratio = self._screen.geometry(), self._screen.devicePixelRatio()
        return QPointF((x - area.x()) / ratio, (y - area.y()) / ratio)

    def _box(self, rect: Rect) -> QRectF:
        return QRectF(self._local(rect.x, rect.y), self._local(rect.x + rect.width, rect.y + rect.height))

    def paintEvent(self, _: object) -> None:
        state, now = self.overlay, time.monotonic()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        for number, rect in state.numbers:
            self._paint_number(painter, number, self._box(rect))
        if state.ring:
            self._paint_ring(painter, *state.ring, now)
        if state.pointer:
            self._paint_pointer(painter, state.pointer, now)
        if state.keys and self._screen is QGuiApplication.primaryScreen():
            self._paint_keys(painter, state.keys)

    def _paint_ring(self, painter: QPainter, rect: Rect, label: str, now: float) -> None:
        box = self._box(rect)
        if not box.intersects(QRectF(self.rect())):
            return
        age = now - self.overlay.ring_since
        # The dots arrive from a little further out, then wander slowly around.
        arrive = 1.0 if self.overlay.calm else min(1.0, age / 0.28)
        spread = (1 - arrive) ** 2 * 34
        paint_ring(painter, box.adjusted(-spread, -spread, spread, spread), 0 if self.overlay.calm else age * 16, 0.4 + 0.6 * arrive)
        if label and arrive > 0.6:
            self._paint_label(painter, box, label)

    def _paint_label(self, painter: QPainter, box: QRectF, label: str) -> None:
        painter.setFont(font(18, SEMIBOLD))
        room = QRectF(0, 0, min(380.0, self.width() - 40), 300)
        text = QFontMetricsF(painter.font()).boundingRect(room, _WRAPPED, label)
        bubble = QRectF(0, 0, text.width() + 30, text.height() + 20)
        bubble.moveTo(self._free_place(box, bubble.width(), bubble.height()))
        painter.setPen(QPen(faded(MOON, 0.25), 1))
        painter.setBrush(QColor(INDIGO))
        painter.drawRoundedRect(bubble, 12, 12)
        painter.setPen(QColor(MOON))
        painter.drawText(bubble.adjusted(15, 10, -14, -10), _WRAPPED, label)

    def _free_place(self, box: QRectF, width: float, height: float) -> QPointF:
        """Below what is pointed at if there is room, or else above, right or left of it."""
        taken = self.overlay.avoid()
        panel = QRectF(taken.translated(-self._screen.geometry().topLeft())) if taken else QRectF()
        across = min(max(12.0, box.center().x() - width / 2), self.width() - width - 12)
        level = min(max(12.0, box.center().y() - height / 2), self.height() - height - 12)
        inside = QRectF(self.rect()).adjusted(11, 11, -11, -11)
        for x, y in ((across, box.bottom() + 28), (across, box.top() - 28 - height), (box.right() + 28, level), (box.left() - 28 - width, level)):
            place = QRectF(x, y, width, height)
            if inside.contains(place) and not place.intersects(panel):
                return place.topLeft()
        return QPointF(across, 24)  # it fills the screen

    def _paint_pointer(self, painter: QPainter, pointer: _Pointer, now: float) -> None:
        age = now - pointer.started
        part = min(1.0, age / pointer.seconds)
        eased = 1 - (1 - part) ** 3
        start, end = self._local(pointer.from_x, pointer.from_y), self._local(pointer.x, pointer.y)
        fade = max(0.0, 1 - max(0.0, age - pointer.seconds - 0.55) / 0.5)
        for i in range(6, 0, -1):  # where it has just been
            behind = max(0.0, eased - i * 0.07)
            spot = start + (end - start) * behind
            paint_dot(painter, spot.x(), spot.y(), 4.6 - i * 0.55, faded(TURMERIC, 0.5 * fade * (1 - i / 8)))
        spot = start + (end - start) * eased
        if pointer.press and part >= 1:
            wave = min(1.0, (age - pointer.seconds) / 0.38)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(faded(TURMERIC, (1 - wave) * fade), 3))
            painter.drawEllipse(spot, 9 + 24 * wave, 9 + 24 * wave)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(faded(INDIGO_DEEP, 0.92 * fade))
        painter.drawEllipse(spot, 12.5, 12.5)
        paint_dot(painter, spot.x(), spot.y(), 9.5, faded(TURMERIC, fade), faded(INDIGO_DEEP, fade))

    def _paint_number(self, painter: QPainter, number: int, box: QRectF) -> None:
        painter.setFont(font(14, SEMIBOLD))
        text = str(number)
        width = QFontMetricsF(painter.font()).horizontalAdvance(text) + 12
        width = max(21.0, width)
        if box.width() > 90 and box.height() < 70:  # beside a wide button or box, where it hides no words
            tag = QRectF(max(1.0, box.left() - width * 0.6), box.center().y() - 10, width, 20)
        else:
            tag = QRectF(max(1.0, box.left() - 9), max(1.0, box.top() - 15), width, 20)
        painter.setPen(QPen(QColor(INDIGO_DEEP), 1.5))
        painter.setBrush(QColor(TURMERIC))
        painter.drawRoundedRect(tag, 6, 6)
        painter.setPen(QColor(INDIGO_DEEP))
        painter.drawText(tag, Qt.AlignmentFlag.AlignCenter, text)

    def _paint_keys(self, painter: QPainter, text: str) -> None:
        painter.setFont(font(26, SEMIBOLD))
        metrics = QFontMetricsF(painter.font())
        names = [n for n in text.split(" + ") if n]
        widths = [max(56.0, metrics.horizontalAdvance(n) + 34) for n in names]
        gap = 34
        x = (self.width() - sum(widths) - gap * (len(widths) - 1)) / 2
        y = self.height() * 0.62
        for i, (name, width) in enumerate(zip(names, widths, strict=True)):
            cap = QRectF(x, y, width, 58)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(INDIGO_DEEP))
            painter.drawRoundedRect(cap.translated(0, 5), 12, 12)  # the side of the key
            painter.setBrush(QColor(INDIGO))
            painter.drawRoundedRect(cap, 12, 12)
            painter.setPen(QColor(MOON))
            painter.drawText(cap, Qt.AlignmentFlag.AlignCenter, name)
            if i + 1 < len(names):
                paint_dot(painter, x + width + gap / 2, y + 29, 5, TURMERIC, INDIGO_DEEP)
            x += width + gap


def shadow(painter: QPainter, path: QPainterPath, reach: int = 18) -> None:
    """A soft shadow, drawn in steps so that it needs no graphics effect."""
    lower = path.translated(0, 4)
    for i in range(reach, 0, -2):
        colour = faded("#0A0F30", 0.03 * (1 - i / (reach + 2)) + 0.005)
        painter.setPen(QPen(colour, i * 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(colour)
        painter.drawPath(lower)


_in_pictures = bool(os.environ.get("ISHARA_VISIBLE_IN_PICTURES"))


def show_in_pictures(on: bool) -> None:
    """Whether screenshots and screen recordings show Ishara. Takes effect as its windows appear."""
    global _in_pictures
    _in_pictures = on or bool(os.environ.get("ISHARA_VISIBLE_IN_PICTURES"))


def keep_out_of_pictures(widget: QWidget) -> None:
    """Leave Ishara's own drawings out of screenshots and out of what an AI sees, unless the person wants them there."""
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.user32.SetWindowDisplayAffinity(int(widget.winId()), 0 if _in_pictures else 0x11)


def wants_calm() -> bool:
    """True when Windows is set to show fewer animations."""
    if sys.platform != "win32":
        return False
    import ctypes

    on = ctypes.c_int(1)
    ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(on), 0)
    return not on.value

