"""Colours, type and icons.

The look comes from bandhani, the tie-dye of Gujarat, in which pictures are made
of thousands of small tied dots. Dots are the one ornament here, and they always
mean something: Ishara listening, thinking or pointing. Everything else is kept
plain. Indigo and turmeric are two of the craft's oldest dyes.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

INDIGO, INDIGO_DEEP, INDIGO_LIFT = "#1F2A6E", "#161E52", "#2F3C8C"
TURMERIC, VERMILION, HENNA = "#F7B801", "#D7263D", "#1F8A5B"
MOON, ASH, MIST = "#F4F6FF", "#A9B2DE", "#7C86B8"  # on indigo
PAPER, WASH, LINE = "#FFFFFF", "#F1F3FD", "#D9DEF4"  # light surfaces
INK, SLATE = "#151B40", "#5A6390"  # text on light surfaces

# One family drawn for all three scripts, so mixed sentences look like one voice.
FAMILIES = ["Ishara Latin", "Ishara Devanagari", "Ishara Gujarati", "Nirmala UI", "Segoe UI"]


def load_fonts() -> None:
    for path in sorted((Path(__file__).parent / "fonts").glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(path))


def font(size: int, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
    chosen = QFont()
    chosen.setFamilies(FAMILIES)
    chosen.setPixelSize(size)
    chosen.setWeight(weight)
    return chosen


SEMIBOLD, BOLD = QFont.Weight.DemiBold, QFont.Weight.Bold

_ICONS = {
    "mic": '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v3"/>',
    "keyboard": '<rect x="2.5" y="6" width="19" height="12" rx="2.5"/><path d="M6 10h.01M9.5 10h.01M13 10h.01M16.5 10h.01M8 14h8"/>',
    "close": '<path d="M6 6l12 12M18 6L6 18"/>',
    "stop": '<rect x="6.5" y="6.5" width="11" height="11" rx="2" fill="{c}"/>',
    "menu": '<path d="M4 7h16M4 12h16M4 17h10"/>',
    "undo": '<path d="M8 5L4 9l4 4"/><path d="M4 9h9.5a5.5 5.5 0 0 1 0 11H9"/>',
    "play": '<path d="M8 5.5v13l10.5-6.5z" fill="{c}"/>',
    "history": '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
    "routine": '<path d="M5 7h9M5 12h9M5 17h6"/><path d="M17 13.5v6l4-3z" fill="{c}"/>',
    "speech": '<path d="M4 5.5h16v10.5H11l-4.5 4v-4H4z"/>',
    "settings": '<path d="M4 7.5h9M17 7.5h3M4 16.5h3M11 16.5h9"/><circle cx="15" cy="7.5" r="2"/><circle cx="9" cy="16.5" r="2"/>',
    "trash": '<path d="M5 7h14M10 7V4.5h4V7M7 7l.8 12.5h8.4L17 7"/>',
    "edit": '<path d="M5 19l1-4L16.5 4.5l3 3L9 18z"/>',
    "check": '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    "up": '<path d="M12 18V6M7 11l5-5 5 5"/>',
    "down": '<path d="M12 6v12M7 13l5 5 5-5"/>',
    "next": '<path d="M5 12h13M13 7l5 5-5 5"/>',
}


def icon_picture(name: str, colour: str, size: int = 22, scale: float = 2.0) -> QPixmap:
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{colour}" stroke-width="1.9" '
           f'stroke-linecap="round" stroke-linejoin="round">{_ICONS[name].replace("{c}", colour)}</svg>')
    picture = QPixmap(round(size * scale), round(size * scale))
    picture.fill(Qt.GlobalColor.transparent)
    painter = QPainter(picture)
    QSvgRenderer(QByteArray(svg.encode())).render(painter)
    painter.end()
    picture.setDevicePixelRatio(scale)
    return picture


def icon(name: str, colour: str, size: int = 22) -> QIcon:
    made = QIcon()
    for scale in (1.0, 1.5, 2.0, 3.0):
        made.addPixmap(icon_picture(name, colour, size, scale))
    return made


def faded(colour: str, strength: float) -> QColor:
    made = QColor(colour)
    made.setAlphaF(max(0.0, min(1.0, strength)))
    return made


def style() -> str:
    """Widget styles for the main window. The panel paints itself."""
    families = ", ".join(f'"{f}"' for f in FAMILIES)
    art = (Path(__file__).parent / "art").as_posix()
    return f"""
    * {{ font-family: {families}; font-size: 16px; color: {INK}; }}
    QToolTip {{ background: {INDIGO_DEEP}; color: {MOON}; border: none; padding: 6px 9px; font-size: 14px; }}
    #page, #content, QScrollArea, QScrollArea > QWidget > QWidget {{ background: {PAPER}; }}
    #sidebar {{ background: {INDIGO}; }}
    #sidebar QPushButton {{ color: {ASH}; background: transparent; border: none; border-radius: 10px; padding: 11px 14px;
        text-align: left; font-size: 17px; }}
    #sidebar QPushButton:hover {{ color: {MOON}; background: {INDIGO_LIFT}; }}
    #sidebar QPushButton:checked {{ color: {MOON}; background: {INDIGO_LIFT}; font-weight: 600; }}
    #sidebar QPushButton:focus {{ outline: none; border: 2px solid {TURMERIC}; padding: 9px 12px; }}
    #name {{ color: {MOON}; font-size: 25px; font-weight: 700; }}
    #title {{ font-size: 32px; font-weight: 700; }}
    #lead {{ color: {SLATE}; font-size: 17px; }}
    #heading {{ font-size: 20px; font-weight: 600; }}
    #said {{ font-size: 19px; font-weight: 600; }}
    #quiet {{ color: {SLATE}; font-size: 15px; }}
    #problem {{ color: {VERMILION}; }}
    #good {{ color: {HENNA}; }}
    QPushButton {{ background: {WASH}; border: 2px solid transparent; border-radius: 10px; padding: 8px 16px; font-weight: 600; }}
    QPushButton:hover {{ background: {LINE}; }}
    QPushButton:focus {{ border-color: {INDIGO_LIFT}; }}
    QPushButton:disabled {{ color: {MIST}; }}
    QPushButton#main {{ background: {INDIGO}; color: {MOON}; }}
    QPushButton#main:hover {{ background: {INDIGO_LIFT}; }}
    QPushButton#main:focus {{ border-color: {TURMERIC}; }}
    QPushButton#main:disabled {{ background: {LINE}; color: {MIST}; }}
    QPushButton#plain, QPushButton#start {{ background: transparent; padding: 6px 8px; color: {INDIGO_LIFT}; }}
    QPushButton#start {{ margin-left: -10px; }}  /* so that its picture lines up with the text above */
    QPushButton#plain:hover, QPushButton#start:hover {{ background: {WASH}; }}
    QPushButton#example {{ background: transparent; border-radius: 8px; padding: 3px 8px; margin-left: -8px; color: {INDIGO_LIFT};
        text-align: left; font-weight: 400; }}
    QPushButton#example:hover {{ background: {WASH}; }}
    QPushButton#example:disabled {{ color: {INK}; }}
    QLineEdit, QComboBox, QPlainTextEdit {{ background: {PAPER}; border: 2px solid {LINE}; border-radius: 10px; padding: 8px 12px;
        selection-background-color: {INDIGO_LIFT}; selection-color: {MOON}; }}
    QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus {{ border-color: {INDIGO_LIFT}; }}
    QComboBox::drop-down {{ border: none; width: 36px; }}
    QComboBox::down-arrow {{ image: url("{art}/chevron.svg"); width: 15px; height: 15px; }}
    QComboBox QAbstractItemView {{ background: {PAPER}; border: 1px solid {LINE}; selection-background-color: {WASH};
        selection-color: {INK}; padding: 4px; outline: none; }}
    QCheckBox, QRadioButton {{ spacing: 10px; padding: 5px 0; }}
    QCheckBox::indicator, QRadioButton::indicator {{ width: 20px; height: 20px; border: 2px solid {MIST}; background: {PAPER}; }}
    QCheckBox::indicator {{ border-radius: 6px; }}
    QRadioButton::indicator {{ border-radius: 12px; }}
    QCheckBox::indicator:checked, QRadioButton::indicator:checked {{ background: {INDIGO}; border-color: {INDIGO}; }}
    QCheckBox::indicator:checked {{ image: url("{art}/check.svg"); }}
    QCheckBox::indicator:focus, QRadioButton::indicator:focus {{ border-color: {TURMERIC}; }}
    QProgressBar {{ background: {WASH}; border: none; border-radius: 5px; height: 10px; text-align: center; color: transparent; }}
    QProgressBar::chunk {{ background: {TURMERIC}; border-radius: 5px; }}
    QScrollBar:vertical {{ background: transparent; width: 12px; margin: 2px; }}
    QScrollBar::handle:vertical {{ background: {LINE}; border-radius: 4px; min-height: 36px; }}
    QScrollBar::handle:vertical:hover {{ background: {MIST}; }}
    QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background: none; height: 0; }}
    #rule {{ background: {LINE}; max-height: 1px; min-height: 1px; }}
    """


ICON_SIZE = QSize(22, 22)
