"""The satbundi: seven tied dots, one in the middle and six around it.

It is Ishara's mark and also its face. The same dots swell with the person's
voice, take turns while it is thinking, and gather in a ring around whatever it
points at.
"""

from __future__ import annotations

import math
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QWidget

from .theme import INDIGO, INDIGO_DEEP, TURMERIC, faded


def paint_dot(painter: QPainter, x: float, y: float, radius: float, colour: QColor | str, centre: QColor | str | None = None) -> None:
    """One tied dot: a ring of dye with a small mark where the thread was."""
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(colour))
    painter.drawEllipse(QPointF(x, y), radius, radius)
    if centre is not None and radius >= 2.6:
        painter.setBrush(QColor(centre))
        painter.drawEllipse(QPointF(x, y), radius * 0.32, radius * 0.32)


def seven(cx: float, cy: float, reach: float) -> list[tuple[float, float]]:
    """Where the dots sit: the middle first, then clockwise from the top."""
    around = [(cx + reach * math.sin(math.radians(60 * i)), cy - reach * math.cos(math.radians(60 * i))) for i in range(6)]
    return [(cx, cy), *around]


def mark(size: int, colour: str = TURMERIC, ground: str | None = INDIGO) -> QPixmap:
    """The mark as a picture, for the taskbar and the corner of the window."""
    picture = QPixmap(size, size)
    picture.fill(Qt.GlobalColor.transparent)
    painter = QPainter(picture)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    if ground:
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(ground))
        painter.drawRoundedRect(QRectF(0, 0, size, size), size * 0.24, size * 0.24)
    for x, y in seven(size / 2, size / 2, size * 0.27):
        paint_dot(painter, x, y, size * 0.092, colour, ground or INDIGO)
    painter.end()
    return picture


def app_icon() -> QIcon:
    made = QIcon()
    for size in (16, 20, 24, 32, 48, 64, 128, 256):
        made.addPixmap(mark(size))
    return made


class Dots(QWidget):
    """The living mark. mode is idle, listening, thinking or off."""

    def __init__(self, size: int = 44, ground: str = INDIGO, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(size, size)
        self._ground = ground
        self.mode = "idle"
        self.calm = False  # the person asked Windows for less movement
        self._level = 0.0
        self._sizes = [1.0] * 7
        self._timer = QTimer(self, interval=16)
        self._timer.timeout.connect(self._tick)

    def set_mode(self, mode: str) -> None:
        if mode != self.mode:
            self.mode = mode
            moving = mode in ("listening", "thinking")
            self._timer.start() if moving else self._timer.stop()
            if not moving:
                self._sizes = [1.0] * 7
            self.update()

    def set_level(self, level: float) -> None:
        """How loud the microphone is, from 0 to 1."""
        self._level = max(self._level * 0.6, min(1.0, level))

    def _tick(self) -> None:
        now = time.monotonic()
        for i in range(7):
            if self.mode == "listening":
                # Each dot answers the voice a little differently, so they seem to dance.
                sway = 0.0 if self.calm else 0.06 * math.sin(now * 2.1 + i * 1.3)
                target = 0.82 + sway + self._level * (0.95 if i == 0 else 0.45 + 0.35 * math.sin(now * 9 + i * 2.4) ** 2)
            else:
                turn = (now * 1.5) % 1 * 6
                distance = min(abs((i - 1) - turn), 6 - abs((i - 1) - turn)) if i else 3
                target = 0.62 + 0.62 * max(0.0, 1 - distance / 1.6)
            self._sizes[i] += (target - self._sizes[i]) * 0.35
        self._level *= 0.93
        self.update()

    def paintEvent(self, _: object) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        size = self.width()
        strength = 0.35 if self.mode == "off" else 1.0
        for i, (x, y) in enumerate(seven(size / 2, size / 2, size * 0.3)):
            paint_dot(painter, x, y, size * 0.098 * self._sizes[i], faded(TURMERIC, strength), self._ground)


def ring_points(rect: QRectF, spacing: float = 15.0, shift: float = 0.0) -> list[QPointF]:
    """Evenly spaced points around a rounded rectangle, moved along it by shift."""
    path = QPainterPath()
    corner = min(16.0, rect.height() / 2, rect.width() / 2)
    path.addRoundedRect(rect, corner, corner)
    length = path.length()
    count = max(8, min(160, round(length / spacing)))
    return [path.pointAtPercent(path.percentAtLength((i / count * length + shift) % length)) for i in range(count)]


def paint_ring(painter: QPainter, rect: QRectF, shift: float = 0.0, grow: float = 1.0) -> None:
    """The ring of dots. The dark edge keeps it visible on any background."""
    around = rect.adjusted(-11, -11, 11, 11)
    for i, point in enumerate(ring_points(around, shift=shift)):
        radius = (5.2 if i % 2 == 0 else 3.6) * grow
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(faded(INDIGO_DEEP, 0.9))
        painter.drawEllipse(point, radius + 2.0, radius + 2.0)
        paint_dot(painter, point.x(), point.y(), radius, TURMERIC, INDIGO_DEEP)
