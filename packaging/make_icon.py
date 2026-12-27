"""Draw packaging/ishara.ico from the same code that draws the mark in the app.

    python packaging/make_icon.py
"""

from __future__ import annotations

import os
import struct
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QBuffer, QByteArray, QIODevice
from PySide6.QtGui import QGuiApplication

from ishara.ui.dots import mark

SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)


def main() -> None:
    application = QGuiApplication([])
    pictures = []
    for size in SIZES:
        data = QByteArray()
        buffer = QBuffer(data)
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        mark(size).save(buffer, "PNG")
        pictures.append(bytes(data.data()))
    # An .ico file is a list of sizes followed by one picture for each.
    offset = 6 + 16 * len(SIZES)
    head = struct.pack("<HHH", 0, 1, len(SIZES))
    for size, picture in zip(SIZES, pictures, strict=True):
        head += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(picture), offset)
        offset += len(picture)
    target = Path(__file__).with_name("ishara.ico")
    target.write_bytes(head + b"".join(pictures))
    print(target, target.stat().st_size, "bytes")
    application.quit()


if __name__ == "__main__":
    main()
