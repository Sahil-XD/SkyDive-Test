"""Windows encrypts these for the signed-in person. Copied to another computer
or read by another account, they are useless."""

from __future__ import annotations

import ctypes
from ctypes import wintypes as w

_crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)


class _Blob(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("data", ctypes.POINTER(ctypes.c_char))]


for _name in ("CryptProtectData", "CryptUnprotectData"):
    _function = getattr(_crypt32, _name)
    _function.argtypes = [ctypes.POINTER(_Blob), ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, w.DWORD,
                          ctypes.POINTER(_Blob)]
    _function.restype = w.BOOL
_kernel32.LocalFree.argtypes = [ctypes.c_void_p]
_kernel32.LocalFree.restype = ctypes.c_void_p
_NO_QUESTIONS = 0x1


def _run(function: ctypes._CFuncPtr, data: bytes) -> bytes:  # type: ignore[name-defined]
    buffer = ctypes.create_string_buffer(data, len(data))
    given, made = _Blob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char))), _Blob()
    if not function(ctypes.byref(given), None, None, None, None, _NO_QUESTIONS, ctypes.byref(made)):
        raise OSError(ctypes.get_last_error(), "Windows could not encrypt or decrypt this")
    try:
        return ctypes.string_at(made.data, made.size)
    finally:
        _kernel32.LocalFree(made.data)


def protect(data: bytes) -> bytes:
    return _run(_crypt32.CryptProtectData, data)


def unprotect(data: bytes) -> bytes:
    return _run(_crypt32.CryptUnprotectData, data)
