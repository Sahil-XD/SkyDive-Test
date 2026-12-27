"""Sound, brightness, dark mode, power, battery and clipboard."""

from __future__ import annotations

import ctypes
import os
import subprocess
import threading
import time
import winreg
from ctypes import POINTER, c_float, c_void_p
from ctypes import wintypes as w
from pathlib import Path

import comtypes
import comtypes.client
from comtypes import COMMETHOD, GUID, HRESULT, IUnknown

from ..base import Problem
from .api import SYSTEM_POWER_STATUS, WM_SETTINGCHANGE, kernel32, user32
from .keyboard_mouse import press_keys

# --- Sound ------------------------------------------------------------------------
# These interfaces are not in any type library, so their methods are listed in the
# order Windows defines them. Unused ones must stay, to keep the later ones in place.


class IAudioEndpointVolume(IUnknown):
    _iid_ = GUID("{5CDF2C82-841E-4546-9722-0CF74078229A}")
    _methods_ = (
        COMMETHOD([], HRESULT, "RegisterControlChangeNotify", (["in"], c_void_p, "notify")),
        COMMETHOD([], HRESULT, "UnregisterControlChangeNotify", (["in"], c_void_p, "notify")),
        COMMETHOD([], HRESULT, "GetChannelCount", (["out"], POINTER(w.UINT), "count")),
        COMMETHOD([], HRESULT, "SetMasterVolumeLevel", (["in"], c_float, "level"), (["in"], c_void_p, "context")),
        COMMETHOD([], HRESULT, "SetMasterVolumeLevelScalar", (["in"], c_float, "level"), (["in"], c_void_p, "context")),
        COMMETHOD([], HRESULT, "GetMasterVolumeLevel", (["out"], POINTER(c_float), "level")),
        COMMETHOD([], HRESULT, "GetMasterVolumeLevelScalar", (["out"], POINTER(c_float), "level")),
        COMMETHOD([], HRESULT, "SetChannelVolumeLevel", (["in"], w.UINT, "channel"), (["in"], c_float, "level"),
                  (["in"], c_void_p, "context")),
        COMMETHOD([], HRESULT, "SetChannelVolumeLevelScalar", (["in"], w.UINT, "channel"), (["in"], c_float, "level"),
                  (["in"], c_void_p, "context")),
        COMMETHOD([], HRESULT, "GetChannelVolumeLevel", (["in"], w.UINT, "channel"), (["out"], POINTER(c_float), "level")),
        COMMETHOD([], HRESULT, "GetChannelVolumeLevelScalar", (["in"], w.UINT, "channel"),
                  (["out"], POINTER(c_float), "level")),
        COMMETHOD([], HRESULT, "SetMute", (["in"], w.BOOL, "mute"), (["in"], c_void_p, "context")),
        COMMETHOD([], HRESULT, "GetMute", (["out"], POINTER(w.BOOL), "mute")),
    )


class IMMDevice(IUnknown):
    _iid_ = GUID("{D666063F-1587-4E43-81F1-B948E807363F}")
    _methods_ = (
        COMMETHOD([], HRESULT, "Activate", (["in"], POINTER(GUID), "iid"), (["in"], w.DWORD, "context"),
                  (["in"], c_void_p, "parameters"), (["out"], POINTER(POINTER(IUnknown)), "interface")),
    )


class IMMDeviceEnumerator(IUnknown):
    _iid_ = GUID("{A95664D2-9614-4F35-A746-DE8DB63617E6}")
    _methods_ = (
        COMMETHOD([], HRESULT, "EnumAudioEndpoints", (["in"], w.DWORD, "flow"), (["in"], w.DWORD, "states"),
                  (["out"], POINTER(c_void_p), "devices")),
        COMMETHOD([], HRESULT, "GetDefaultAudioEndpoint", (["in"], w.DWORD, "flow"), (["in"], w.DWORD, "role"),
                  (["out"], POINTER(POINTER(IMMDevice)), "device")),
    )


def _speaker() -> IAudioEndpointVolume:
    """The current speakers. Looked up each time, because headphones come and go."""
    try:
        finder = comtypes.CoCreateInstance(GUID("{BCDE0395-E52F-467C-8E3D-C4579291692E}"), IMMDeviceEnumerator,
                                           comtypes.CLSCTX_INPROC_SERVER)
        device = finder.GetDefaultAudioEndpoint(0, 1)
        return device.Activate(IAudioEndpointVolume._iid_, comtypes.CLSCTX_ALL, None).QueryInterface(IAudioEndpointVolume)
    except (comtypes.COMError, OSError) as exc:
        raise Problem("no_speaker") from exc


def volume() -> int | None:
    try:
        return round(_speaker().GetMasterVolumeLevelScalar() * 100)
    except Problem:
        return None


def set_volume(level: int) -> None:
    _speaker().SetMasterVolumeLevelScalar(max(0, min(100, level)) / 100, None)


def muted() -> bool | None:
    try:
        return bool(_speaker().GetMute())
    except Problem:
        return None


def set_muted(on: bool) -> None:
    _speaker().SetMute(on, None)


def media(command: str) -> None:
    press_keys({"play_pause": "playpause", "next": "nexttrack", "previous": "previoustrack", "stop": "stoptrack"}[command])


# --- Screen brightness ----------------------------------------------------------------


def _screen(kind: str) -> object:
    """Built-in laptop screens only. Desktop monitors do not take part in this."""
    try:
        service = comtypes.client.CoGetObject(r"winmgmts:{impersonationLevel=impersonate}!\\.\root\wmi", dynamic=True)
        for item in service.InstancesOf(kind):
            return item
    except (comtypes.COMError, OSError, AttributeError) as exc:
        raise Problem("no_brightness") from exc
    raise Problem("no_brightness")


def brightness() -> int | None:
    try:
        return int(_screen("WmiMonitorBrightness").CurrentBrightness)  # type: ignore[attr-defined]
    except (Problem, comtypes.COMError, AttributeError):
        return None


def set_brightness(level: int) -> None:
    try:
        _screen("WmiMonitorBrightnessMethods").WmiSetBrightness(0, max(0, min(100, level)))  # type: ignore[attr-defined]
    except (comtypes.COMError, AttributeError) as exc:
        raise Problem("no_brightness") from exc


# --- Dark mode ----------------------------------------------------------------------------

_THEME = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"


def dark_mode() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _THEME) as key:
            return winreg.QueryValueEx(key, "AppsUseLightTheme")[0] == 0
    except OSError:
        return False


def set_dark_mode(on: bool) -> None:
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, _THEME, 0, winreg.KEY_SET_VALUE) as key:
        for name in ("AppsUseLightTheme", "SystemUsesLightTheme"):
            winreg.SetValueEx(key, name, 0, winreg.REG_DWORD, 0 if on else 1)
    text = ctypes.create_unicode_buffer("ImmersiveColorSet")
    user32.SendMessageTimeoutW(0xFFFF, WM_SETTINGCHANGE, 0, ctypes.addressof(text), 0x0002, 200, None)


# --- Power -------------------------------------------------------------------------------------

SHUTDOWN_DELAY = 20  # seconds in which "undo" can still stop it


def chime() -> None:
    """The alarm sound of Windows, or a plain beep where it is missing."""
    import winsound

    sound = Path(os.environ.get("SYSTEMROOT", r"C:\Windows")) / "Media" / "Alarm01.wav"
    try:
        if sound.exists():
            winsound.PlaySound(str(sound), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        else:
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
    except RuntimeError:
        pass  # no loudspeaker


def power(command: str, seconds: int | None = None) -> None:
    if command == "lock":
        user32.LockWorkStation()
    elif command == "sleep":
        ctypes.WinDLL("powrprof").SetSuspendState(0, 0, 0)
    elif command == "signout":
        user32.ExitWindowsEx(0, 0)
    else:
        flag = "/r" if command == "restart" else "/s"
        _quietly("shutdown.exe", flag, "/t", str(max(SHUTDOWN_DELAY, min(seconds or 0, 30 * 86400))))


def cancel_power() -> bool:
    return _quietly("shutdown.exe", "/a") == 0


def _quietly(*command: str) -> int:
    return subprocess.run(command, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW, check=False).returncode


def battery() -> tuple[int, bool] | None:
    status = SYSTEM_POWER_STATUS()
    if not kernel32.GetSystemPowerStatus(ctypes.byref(status)) or status.BatteryFlag & 128 or status.BatteryLifePercent > 100:
        return None
    return status.BatteryLifePercent, status.ACLineStatus == 1


# --- Clipboard -------------------------------------------------------------------------------------

_TEXT = 13


class _Clipboard:
    """Opens the clipboard, waiting briefly if another program is using it."""

    def __enter__(self) -> None:
        for _ in range(20):
            if user32.OpenClipboard(None):
                return
            time.sleep(0.02)
        raise Problem("clipboard_busy")

    def __exit__(self, *_: object) -> None:
        user32.CloseClipboard()


def clipboard() -> str:
    with _Clipboard():
        handle = user32.GetClipboardData(_TEXT)
        if not handle:
            return ""
        address = kernel32.GlobalLock(handle)
        try:
            return ctypes.wstring_at(address) if address else ""
        finally:
            kernel32.GlobalUnlock(handle)


def _put(format_: int, data: bytes) -> bool:
    """Add one form of the content. The clipboard must be open."""
    handle = kernel32.GlobalAlloc(0x0002, max(1, len(data)))
    address = kernel32.GlobalLock(handle)
    if not address:
        return False
    ctypes.memmove(address, data, len(data))
    kernel32.GlobalUnlock(handle)
    if not user32.SetClipboardData(format_, handle):
        kernel32.GlobalFree(handle)
        return False
    return True


def set_clipboard(text: str) -> None:
    with _Clipboard():
        user32.EmptyClipboard()
        if text and not _put(_TEXT, text.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-16-le") + b"\0\0"):
            raise Problem("clipboard_busy")


# Forms that are not plain memory. Windows makes them again from the others.
_NOT_MEMORY = {2, 3, 9, 14, 0x80, 0x81, 0x82, 0x83, 0x8E}
_MOST_SAVED = 64 * 1024 * 1024


def _save_clipboard() -> list[tuple[int, bytes]]:
    """Everything on the clipboard: text, pictures, files, formatting."""
    saved, total, format_ = [], 0, 0
    with _Clipboard():
        while format_ := user32.EnumClipboardFormats(format_):
            if format_ in _NOT_MEMORY or 0x200 <= format_ <= 0x3FF:
                continue
            handle = user32.GetClipboardData(format_)
            size = kernel32.GlobalSize(handle) if handle else 0
            address = kernel32.GlobalLock(handle) if size else None
            if not address:
                continue
            try:
                total += size
                if total > _MOST_SAVED:
                    break
                saved.append((format_, ctypes.string_at(address, size)))
            finally:
                kernel32.GlobalUnlock(handle)
    return saved


class Paster:
    """Pastes text and then puts back whatever the person had copied."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._saved: list[tuple[int, bytes]] | None = None
        self._ours = 0  # which change of the clipboard was made here
        self._timer: threading.Timer | None = None

    def paste(self, text: str) -> None:
        with self._lock:
            if self._timer:
                self._timer.cancel()
            if self._saved is None or user32.GetClipboardSequenceNumber() != self._ours:
                self._saved = _save_clipboard()
            with _Clipboard():
                user32.EmptyClipboard()
                good = _put(_TEXT, text.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-16-le") + b"\0\0")
                # Keep it out of clipboard history and away from other devices.
                for name in ("ExcludeClipboardContentFromMonitorProcessing", "CanIncludeInClipboardHistory",
                             "CanUploadToCloudClipboard"):
                    _put(user32.RegisterClipboardFormatW(name), bytes(4))
            self._ours = user32.GetClipboardSequenceNumber()
        if not good:
            self.restore(self._ours)
            raise Problem("clipboard_busy")
        # Every program that watches the clipboard now looks at it for a moment, and one that
        # is told to paste meanwhile finds it occupied and pastes nothing.
        time.sleep(0.04)
        with _Clipboard():
            pass
        press_keys("ctrl+v", hold=0.09)
        # The program fetches the text when it gets round to it, so leave it for a
        # while. Putting the old content back too soon would paste that instead.
        self._timer = threading.Timer(1.5, self.restore, (self._ours,))
        self._timer.daemon = True
        self._timer.start()

    def restore(self, after: int) -> None:
        with self._lock:
            if after != self._ours:
                return  # something else is being pasted already
            saved, self._saved = self._saved, None
            if saved is None or user32.GetClipboardSequenceNumber() != self._ours:
                return  # the person has copied something new in the meantime
            try:
                with _Clipboard():
                    user32.EmptyClipboard()
                    for format_, data in saved:
                        _put(format_, data)
            except Problem:
                pass
