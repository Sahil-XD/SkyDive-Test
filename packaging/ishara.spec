# Builds dist/Ishara/Ishara.exe:  pyinstaller --noconfirm packaging/ishara.spec
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules

here = Path(SPECPATH)

analysis = Analysis(
    [str(here / "start.py")],
    pathex=[str(here.parent)],
    # The speech library loads these itself, so nothing in the code points to them.
    binaries=collect_dynamic_libs("vosk"),
    datas=[*collect_data_files("ishara"), (str(here.parent / "THIRD_PARTY.md"), ".")],
    hiddenimports=[*collect_submodules("ishara"), "comtypes.stream"],
    # Large parts of the libraries that Ishara never uses.
    excludes=["tkinter", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtPdf", "PySide6.QtTest", "pytest", "IPython", "matplotlib", "PIL"],
)
archive = PYZ(analysis.pure)
program = EXE(
    archive, analysis.scripts, exclude_binaries=True, name="Ishara", console=False,
    icon=str(here / "ishara.ico"), version=str(here / "version.txt"),
)
COLLECT(program, analysis.binaries, analysis.datas, name="Ishara")
