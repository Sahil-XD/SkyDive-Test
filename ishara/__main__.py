"""Start Ishara: python -m ishara

    --say "open notepad"   do this one thing and close again. Can be repeated
    --demo                 use a pretend computer, to look at the interface anywhere
    --selftest             check that every part can be loaded, then close
"""

from __future__ import annotations

import argparse
import contextlib
import logging
import logging.handlers
import os
import sys
import time
from pathlib import Path

from . import APP_NAME, __version__
from .core.settings import data_folder

_HELLO = b"ishara"


def _channel() -> str:
    """A name for this person's Ishara. Several people may be signed in to one computer."""
    import hashlib

    return "ishara-" + hashlib.sha256(str(data_folder()).encode()).hexdigest()[:16]


def _start_log() -> None:
    handler = logging.handlers.RotatingFileHandler(data_folder() / "ishara.log", maxBytes=500_000, backupCount=1, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(handler)
    if sys.stderr is None:  # started without a console window
        sys.stderr = sys.stdout = Path(os.devnull).open("w", encoding="utf-8")  # noqa: SIM115
    logging.getLogger("comtypes").setLevel(logging.WARNING)


def main() -> int:
    parser = argparse.ArgumentParser(prog="ishara", description="Control a Windows PC by talking or typing, in English, Hindi or Gujarati.")
    parser.add_argument("--say", action="append", metavar="SENTENCE", help="do this and close again")
    parser.add_argument("--demo", action="store_true", help="use a pretend computer")
    parser.add_argument("--selftest", action="store_true", help="check that every part loads")
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {__version__}")
    arguments = parser.parse_args()
    _start_log()
    if arguments.selftest:
        return _selftest()
    if arguments.say:
        return _say(arguments.say, arguments.demo)
    return _run(arguments.demo)


def _run(demo: bool) -> int:
    from PySide6.QtNetwork import QLocalServer, QLocalSocket

    from .app import App, make_application, make_desktop

    application = make_application(sys.argv)
    other = QLocalSocket()
    other.connectToServer(_channel())
    if other.waitForConnected(200) and other.waitForReadyRead(1500) and bytes(other.readAll().data()).startswith(_HELLO):
        return 0  # it is running already, and has just come forward
    QLocalServer.removeServer(_channel())  # left behind if it was ended by force
    server = QLocalServer()
    server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
    server.listen(_channel())
    app = App(make_desktop(demo))

    def somebody_calls() -> None:
        if caller := server.nextPendingConnection():
            caller.write(_HELLO)
            caller.flush()
            caller.disconnected.connect(caller.deleteLater)
        app.show_page("history")

    server.newConnection.connect(somebody_calls)
    app.start()
    return application.exec()


def _say(sentences: list[str], demo: bool) -> int:
    """For scripts and tests. Prints what Ishara answers."""
    from .app import make_desktop
    from .core.engine import Engine
    from .core.routines import Routines
    from .core.settings import Settings

    for stream in (sys.stdout, sys.stderr):
        with contextlib.suppress(AttributeError, OSError):
            stream.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    folder = data_folder()
    engine = Engine(make_desktop(demo), Settings.load(folder / "settings.json"), None, Routines(folder / "routines.json"))
    failed = []

    def tell(event: object) -> None:
        if event.kind in ("say", "ask", "lesson") and event.text:  # type: ignore[attr-defined]
            print(event.text, flush=True)  # type: ignore[attr-defined]
        if event.kind == "ask":  # type: ignore[attr-defined]
            engine.answer("no")  # nobody is there to answer
        if event.kind == "step" and event.status in ("failed", "declined"):  # type: ignore[attr-defined]
            failed.append(event.text)  # type: ignore[attr-defined]

    engine.events.listen(tell)
    for sentence in sentences:
        engine.submit(sentence)
        engine.wait_until_idle(120)
    time.sleep(0.1)
    engine.desktop.close_all()
    engine.close()
    return 1 if failed else 0


def _selftest() -> int:
    """Used on the packaged program, where a missing file shows only when it is needed."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    problems = []
    report = (data_folder() / "selftest.txt").open("w", encoding="utf-8")  # the packaged program has no console

    def print(text: str) -> None:
        for out in (report, sys.stdout):
            with contextlib.suppress(OSError, UnicodeError):
                out.write(text + "\n")
                out.flush()

    def check(name: str, act: object) -> None:
        try:
            result = act()  # type: ignore[operator]
            print(f"good  {name}{f': {result}' if result is not None else ''}")
        except Exception as exc:
            problems.append(name)
            logging.exception("%s", name)
            print(f"BAD   {name}: {type(exc).__name__}: {exc}")

    def fonts() -> str:
        from PySide6.QtGui import QFontDatabase

        from .app import make_application
        from .ui.theme import FAMILIES

        make_application(["ishara"])
        missing = [f for f in FAMILIES[:3] if f not in QFontDatabase.families()]
        assert not missing, f"missing {missing}"
        return "3 families"

    def pictures() -> None:
        from .ui.theme import icon_picture

        assert not icon_picture("mic", "#000000").toImage().isNull()
        from PySide6.QtGui import QImageReader

        assert b"svg" in [bytes(f) for f in QImageReader.supportedImageFormats()]

    def language() -> str:
        from .language.parser import parse

        return str([a.name for a in parse("નોટપેડ ખોલો અને કેમ છો લખો").actions])

    def speech() -> str:
        import vosk

        from .voice.phrases import usual

        vosk.SetLogLevel(-1)
        return f"vosk, {len(usual('gu'))} Gujarati phrases"

    def sound() -> str:
        from .voice.microphone import names

        import sounddevice  # isort: skip

        return f"{sounddevice.get_portaudio_version()[1]}, microphones: {len(names())}"

    def services() -> str:
        from .ai.providers import CHOICES, make

        for choice in CHOICES.values():
            make(choice.id, "test", "", "http://localhost:1/v1" if choice.needs_address else "")
        return ", ".join(CHOICES)

    def windows() -> str:
        from .app import make_desktop

        desktop = make_desktop()
        return f"{len(desktop.windows())} windows open"

    def secret() -> None:
        from .desktop.windows.secrets import protect, unprotect

        assert unprotect(protect(b"key")) == b"key"

    def voices() -> str:
        from .voice.speaker import Speaker

        speaker = Speaker()
        speaker.wait_until_ready(10)
        speaker.close()
        return ", ".join(sorted(speaker.languages)) or "none"

    for name, act in (("fonts", fonts), ("pictures", pictures), ("language", language), ("speech", speech), ("sound", sound),
                      ("AI services", services), ("computer", windows),
                      *((("secrets", secret), ("voices", voices)) if sys.platform == "win32" else ())):
        check(name, act)
    print("everything works" if not problems else f"problems with: {', '.join(problems)}")
    report.close()
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
