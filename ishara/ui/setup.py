"""The first start: which language, which ones to listen for, and a first try."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QProgressBar, QStackedWidget, QVBoxLayout, QWidget

from ..core.settings import Settings
from ..voice.models import MODELS
from .dots import app_icon, mark
from .strings import NAMES, tr
from .window import button, empty, label

_TRY = {
    "en": ("open notepad", "open notepad and type hello", "how do i take a screenshot"),
    "hi": ("नोटपैड खोलो", "नोटपैड खोलो और नमस्ते लिखो", "स्क्रीनशॉट कैसे लेते हैं"),
    "gu": ("નોટપેડ ખોલો", "નોટપેડ ખોલો અને કેમ છો લખો", "સ્ક્રીનશોટ કેવી રીતે લેવો"),
}


class Setup(QWidget):
    chosen = Signal(str)  # the language of the interface
    get_speech = Signal(list)  # download these languages
    try_phrase = Signal(str)
    finished = Signal()

    def __init__(self, settings: Settings, hotkey: str, speech_ready: set[str]) -> None:
        super().__init__()
        self.settings, self.hotkey, self.speech_ready = settings, hotkey, speech_ready
        self.setWindowTitle("Ishara")
        self.setWindowIcon(app_icon())
        self.setFixedSize(820, 520)
        side = QWidget()
        side.setObjectName("sidebar")
        side.setFixedWidth(270)
        column = QVBoxLayout(side)
        art = QLabel()
        picture = mark(300, ground=None)
        picture.setDevicePixelRatio(2)
        art.setPixmap(picture)
        column.addStretch(1)
        column.addWidget(art, 0, Qt.AlignmentFlag.AlignHCenter)
        name = label("Ishara", "name", wrap=False)
        name.setStyleSheet("font-size: 34px;")
        column.addWidget(name, 0, Qt.AlignmentFlag.AlignHCenter)
        column.addStretch(1)
        self.pages = QStackedWidget()
        self._bodies = []
        for _ in range(3):
            page = QWidget()
            page.setObjectName("page")
            body = QVBoxLayout(page)
            body.setContentsMargins(48, 44, 48, 36)
            body.setSpacing(12)
            self._bodies.append(body)
            self.pages.addWidget(page)
        whole = QHBoxLayout(self)
        whole.setContentsMargins(0, 0, 0, 0)
        whole.setSpacing(0)
        whole.addWidget(side)
        whole.addWidget(self.pages, 1)
        self._bars: dict[str, QProgressBar] = {}
        self._show_language()

    def t(self, key: str, **details: object) -> str:
        return tr(key, self.settings.language, **details)

    def _begin(self, index: int) -> QVBoxLayout:
        empty(self._bodies[index])
        self.pages.setCurrentIndex(index)
        return self._bodies[index]

    # 1. Language -----------------------------------------------------------------------------

    def _show_language(self) -> None:
        body = self._begin(0)
        for code in NAMES:  # asked in each language, since it is not known yet
            question = label(tr("welcome", code), "said")
            body.addWidget(question)
        body.addSpacing(18)
        for code, name in NAMES.items():
            choice = button(name, lambda c=code: self._choose_language(c), "main")
            choice.setMinimumHeight(54)
            choice.setStyleSheet("font-size: 20px;")
            body.addWidget(choice)
        body.addStretch(1)

    def _choose_language(self, code: str) -> None:
        self.settings.language = code
        self.settings.save()
        self.chosen.emit(code)
        self._show_speech()

    # 2. Speech ---------------------------------------------------------------------------------

    def _show_speech(self) -> None:
        body = self._begin(1)
        body.addWidget(label(self.t("setup_speech"), "heading"))
        body.addWidget(label(self.t("setup_speech_lead"), "quiet"))
        body.addSpacing(10)
        self._boxes: dict[str, QCheckBox] = {}
        self._bars = {}
        for code, name in NAMES.items():
            line = QHBoxLayout()
            box = QCheckBox(name)
            # Hindi speech in this app is mostly mixed with English anyway, so both come together.
            box.setChecked(code in {self.settings.language, "en"} or code in self.speech_ready)
            self._boxes[code] = box
            line.addWidget(box, 1)
            if code in self.speech_ready:
                line.addWidget(label(self.t("downloaded"), "good", wrap=False))
            else:
                bar = QProgressBar()
                bar.setFixedWidth(170)
                bar.hide()
                self._bars[code] = bar
                line.addWidget(bar)
                line.addWidget(label(f"{MODELS[code].megabytes} MB", "quiet", wrap=False))
            body.addLayout(line)
        self.problem = label("", "problem")
        body.addWidget(self.problem)
        body.addStretch(1)
        line = QHBoxLayout()
        self.skip = button(self.t("setup_skip"), lambda: self._show_try(), "plain")
        self.go = button(self.t("download"), self._download, "main")
        line.addWidget(self.skip)
        line.addStretch(1)
        line.addWidget(self.go)
        body.addLayout(line)
        for box in self._boxes.values():
            box.toggled.connect(lambda _: self._update_go())
        self._update_go()

    def _wanted(self) -> list[str]:
        return [code for code, box in self._boxes.items() if box.isChecked()]

    def _update_go(self) -> None:
        missing = [code for code in self._wanted() if code not in self.speech_ready]
        size = sum(MODELS[code].megabytes for code in missing)
        self.go.setText(f"{self.t('download')} ({size} MB)" if missing else self.t("next"))
        self.go.setEnabled(bool(self._wanted()))

    def _download(self) -> None:
        self.settings.listen_for = self._wanted()
        self.settings.save()
        missing = [code for code in self._wanted() if code not in self.speech_ready]
        if not missing:
            self._show_try()
            return
        self.problem.setText("")
        self.go.setEnabled(False)
        for box in self._boxes.values():
            box.setEnabled(False)
        for code in missing:
            self._bars[code].show()
        self.get_speech.emit(missing)

    def show_progress(self, code: str, part: float) -> None:
        if bar := self._bars.get(code):
            bar.setValue(round(part * 100))

    def speech_done(self, ready: set[str], problem: bool) -> None:
        self.speech_ready = ready
        if problem:
            self._show_speech()
            self.problem.setText(self.t("download_failed"))
        elif self.pages.currentIndex() == 1:
            self._show_try()

    # 3. A first try ------------------------------------------------------------------------------

    def _show_try(self) -> None:
        body = self._begin(2)
        body.addWidget(label(self.t("setup_try", hotkey=self.hotkey), "heading"))
        body.addSpacing(6)
        for phrase in _TRY[self.settings.language]:
            line = button(f"“{phrase}”", lambda p=phrase: self.try_phrase.emit(p), "example")
            line.setStyleSheet("font-size: 19px;")
            body.addWidget(line)
        body.addSpacing(10)
        body.addWidget(label(self.t("setup_stop"), "quiet"))
        body.addStretch(1)
        line = QHBoxLayout()
        line.addWidget(button(self.t("back"), self._show_speech, "plain"))
        line.addStretch(1)
        line.addWidget(button(self.t("start"), self.close, "main"))
        body.addLayout(line)

    def closeEvent(self, event: QCloseEvent) -> None:
        self.settings.setup_done = True
        self.settings.save()
        self.finished.emit()
        super().closeEvent(event)

