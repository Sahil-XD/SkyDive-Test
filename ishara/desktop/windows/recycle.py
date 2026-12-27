"""Personal folders, File Explorer and the Recycle Bin."""

from __future__ import annotations

import ctypes
import logging
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import url2pathname

import comtypes.client

from ..base import Problem
from . import shell
from .api import GUID, SHFILEOPSTRUCTW, ole32, shell32

log = logging.getLogger(__name__)

_FOLDERS = {
    "desktop": "B4BFCC3A-DB2C-424C-B029-7FE99A87C641", "documents": "FDD39AD0-238F-46AF-ADB4-6C85480369C7",
    "downloads": "374DE290-123F-4565-9164-39C4925E467B", "pictures": "33E28130-4E1E-4676-835A-98395C3BC3BB",
    "music": "4BD8D571-6D19-48D3-BE97-422220080E43", "videos": "18989B1D-99B5-455B-841C-AB7C74E4DDFC",
}


def folder(name: str) -> Path:
    """Ask Windows, because OneDrive and people move these folders."""
    guid = GUID.from_buffer_copy(uuid.UUID(_FOLDERS[name]).bytes_le)
    address = ctypes.c_void_p()
    try:
        shell32.SHGetKnownFolderPath(ctypes.byref(guid), 0, None, ctypes.byref(address))
        return Path(ctypes.wstring_at(address.value or 0))
    except OSError as exc:
        raise Problem("folder_not_found", name=name) from exc
    finally:
        ole32.CoTaskMemFree(address)


class _BinInfo(ctypes.Structure):
    _fields_ = [("size", ctypes.c_uint32), ("bytes", ctypes.c_int64), ("things", ctypes.c_int64)]


def bin_count() -> int:
    """How many things are in the Recycle Bin, on all disks together."""
    def look() -> int:
        info = _BinInfo(size=ctypes.sizeof(_BinInfo))
        # Windows reports an error when there has never been anything in it.
        return int(info.things) if ctypes.windll.shell32.SHQueryRecycleBinW(None, ctypes.byref(info)) == 0 else 0  # type: ignore[attr-defined]

    return shell.run(look, timeout=6)


def empty_bin() -> None:
    without_asking_showing_or_sound = 0x1 | 0x2 | 0x4  # Ishara has asked already
    shell.run(lambda: ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, without_asking_showing_or_sound), timeout=60)  # type: ignore[attr-defined]


def explorer_folder(handle: int, title: str = "") -> Path | None:
    """The folder an open File Explorer window is showing. None for places like "This PC"."""
    def look() -> list[tuple[str, str]]:
        # In Windows 11 every tab of the window is listed, all with the same handle.
        open_windows = shell.application().Windows()
        found = (open_windows.Item(i) for i in range(open_windows.Count))
        return [(str(w.LocationName), str(w.LocationURL)) for w in found if w is not None and handle == w.HWND]

    try:
        tabs = shell.run(look, timeout=4)
    except (OSError, AttributeError, ValueError) as exc:
        log.info("the folder on screen could not be read: %s", exc)
        return None
    # The window's title begins with the name of the tab in front.
    tabs.sort(key=lambda tab: not (tab[0] and title.startswith(tab[0])))
    address = urlsplit(tabs[0][1]) if tabs else None
    if address is None or address.scheme != "file":
        return None
    path = Path(f"//{address.netloc}{url2pathname(address.path)}" if address.netloc else url2pathname(address.path))
    return path if path.is_dir() else None


def recycle(path: Path) -> None:
    """Delete to the Recycle Bin. Never permanently."""
    source = ctypes.create_unicode_buffer(str(path) + "\0")  # a list, so it ends with two zeros
    silent, no_questions, allow_undo, no_error_box = 0x0004, 0x0010, 0x0040, 0x0400
    # Refuse rather than destroy when a file is too big for the bin or on a drive without one.
    warn_before_destroying = 0x4000
    job = SHFILEOPSTRUCTW(
        wFunc=3, pFrom=ctypes.addressof(source),
        fFlags=silent | no_questions | allow_undo | no_error_box | warn_before_destroying)
    if shell32.SHFileOperationW(ctypes.byref(job)) or job.fAnyOperationsAborted or path.exists():
        raise Problem("cannot_delete", name=path.name)


_SHELL_LIBRARY = ("{50A7E9B0-70EF-11D1-B75A-00A0C90564FE}", 1, 0)


def unrecycle(path: Path) -> bool:
    """Put back the most recently deleted item that used to be at this path."""
    if path.exists() or not shell.run(_undelete, path):
        return False
    end = time.monotonic() + 3
    while not path.exists() and time.monotonic() < end:
        time.sleep(0.05)
    return path.exists()


def _undelete(path: Path) -> bool:
    details = comtypes.client.GetModule(_SHELL_LIBRARY).FolderItem2
    items = shell.application().NameSpace(10).Items()
    newest, newest_time = None, None
    for i in range(items.Count):
        item = items.Item(i).QueryInterface(details)
        came_from = item.ExtendedProperty("System.Recycle.DeletedFrom")
        name = item.ExtendedProperty("System.ItemNameDisplay") or item.Name
        # Explorer may be set to hide file endings.
        if came_from and Path(came_from) == path.parent and name in (path.name, path.stem):
            when = item.ExtendedProperty("System.Recycle.DateDeleted")
            if newest is None or when > newest_time:
                newest, newest_time = item, when
    if newest is None:
        return False
    newest.InvokeVerb("undelete")
    return True
