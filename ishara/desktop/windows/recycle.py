"""Personal folders and the Recycle Bin."""

from __future__ import annotations

import ctypes
import uuid
from pathlib import Path

import comtypes.client

from ..base import Problem
from .api import GUID, SHFILEOPSTRUCTW, ole32, shell32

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


def unrecycle(path: Path) -> bool:
    """Put back the most recently deleted item that used to be at this path."""
    bin_ = comtypes.client.CreateObject("Shell.Application").NameSpace(10)
    newest, newest_time = None, None
    for i in range(bin_.Items().Count):
        item = bin_.Items().Item(i)
        came_from = item.ExtendedProperty("System.Recycle.DeletedFrom")
        name = item.ExtendedProperty("System.ItemNameDisplay") or item.Name
        if came_from and Path(came_from) == path.parent and name in (path.name, path.stem):
            when = item.ExtendedProperty("System.Recycle.DateDeleted")
            if newest is None or when > newest_time:
                newest, newest_time = item, when
    if newest is None or path.exists():
        return False
    newest.InvokeVerb("undelete")
    return path.exists()
