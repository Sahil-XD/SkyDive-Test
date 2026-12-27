"""Declarations for the Windows functions Ishara calls directly.

Argument types are always declared. Without them Python would cut 64-bit window
handles down to 32 bits, which works on some machines and crashes on others.
"""

from __future__ import annotations

import ctypes
import winreg
from ctypes import wintypes as w

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)
dwmapi = ctypes.WinDLL("dwmapi", use_last_error=True)
ole32 = ctypes.WinDLL("ole32", use_last_error=True)
shlwapi = ctypes.WinDLL("shlwapi", use_last_error=True)

ULONG_PTR = ctypes.c_size_t
LRESULT = ctypes.c_ssize_t


class WINDOWPLACEMENT(ctypes.Structure):
    _fields_ = [("length", w.UINT), ("flags", w.UINT), ("showCmd", w.UINT), ("ptMinPosition", w.POINT),
                ("ptMaxPosition", w.POINT), ("rcNormalPosition", w.RECT)]


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", w.DWORD), ("rcMonitor", w.RECT), ("rcWork", w.RECT), ("dwFlags", w.DWORD)]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", w.LONG), ("dy", w.LONG), ("mouseData", w.DWORD), ("dwFlags", w.DWORD), ("time", w.DWORD),
                ("dwExtraInfo", ULONG_PTR)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", w.WORD), ("wScan", w.WORD), ("dwFlags", w.DWORD), ("time", w.DWORD),
                ("dwExtraInfo", ULONG_PTR)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT)]


class INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", w.DWORD), ("u", _INPUTUNION)]


class SYSTEM_POWER_STATUS(ctypes.Structure):
    _fields_ = [("ACLineStatus", ctypes.c_ubyte), ("BatteryFlag", ctypes.c_ubyte),
                ("BatteryLifePercent", ctypes.c_ubyte), ("SystemStatusFlag", ctypes.c_ubyte),
                ("BatteryLifeTime", w.DWORD), ("BatteryFullLifeTime", w.DWORD)]


class SHFILEOPSTRUCTW(ctypes.Structure):
    _fields_ = [("hwnd", w.HWND), ("wFunc", w.UINT), ("pFrom", ctypes.c_void_p), ("pTo", ctypes.c_void_p),
                ("fFlags", ctypes.c_ushort), ("fAnyOperationsAborted", w.BOOL), ("hNameMappings", ctypes.c_void_p),
                ("lpszProgressTitle", w.LPCWSTR)]


class GUID(ctypes.Structure):
    _fields_ = [("Data1", w.DWORD), ("Data2", w.WORD), ("Data3", w.WORD), ("Data4", ctypes.c_ubyte * 8)]


EnumWindowsProc = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)


def _declare(library: ctypes.WinDLL, name: str, result: object, *arguments: object) -> None:
    function = getattr(library, name)
    function.restype, function.argtypes = result, list(arguments)


for _name, _result, *_arguments in (
    ("EnumWindows", w.BOOL, EnumWindowsProc, w.LPARAM),
    ("IsWindow", w.BOOL, w.HWND),
    ("IsWindowVisible", w.BOOL, w.HWND),
    ("IsIconic", w.BOOL, w.HWND),
    ("IsZoomed", w.BOOL, w.HWND),
    ("IsHungAppWindow", w.BOOL, w.HWND),
    ("GetWindowTextW", ctypes.c_int, w.HWND, w.LPWSTR, ctypes.c_int),
    ("GetClassNameW", ctypes.c_int, w.HWND, w.LPWSTR, ctypes.c_int),
    ("GetWindowRect", w.BOOL, w.HWND, ctypes.POINTER(w.RECT)),
    ("GetWindowThreadProcessId", w.DWORD, w.HWND, ctypes.POINTER(w.DWORD)),
    ("GetWindow", w.HWND, w.HWND, w.UINT),
    ("GetAncestor", w.HWND, w.HWND, w.UINT),
    ("GetForegroundWindow", w.HWND),
    ("SetForegroundWindow", w.BOOL, w.HWND),
    ("BringWindowToTop", w.BOOL, w.HWND),
    ("ShowWindow", w.BOOL, w.HWND, ctypes.c_int),
    ("ShowWindowAsync", w.BOOL, w.HWND, ctypes.c_int),
    ("SetWindowPos", w.BOOL, w.HWND, w.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, w.UINT),
    ("GetWindowPlacement", w.BOOL, w.HWND, ctypes.POINTER(WINDOWPLACEMENT)),
    ("SetWindowPlacement", w.BOOL, w.HWND, ctypes.POINTER(WINDOWPLACEMENT)),
    ("MonitorFromWindow", w.HMONITOR, w.HWND, w.DWORD),
    ("GetMonitorInfoW", w.BOOL, w.HMONITOR, ctypes.POINTER(MONITORINFO)),
    ("GetWindowLongPtrW", LRESULT, w.HWND, ctypes.c_int),
    ("PostMessageW", w.BOOL, w.HWND, w.UINT, w.WPARAM, w.LPARAM),
    ("SendMessageTimeoutW", LRESULT, w.HWND, w.UINT, w.WPARAM, w.LPARAM, w.UINT, w.UINT, ctypes.c_void_p),
    ("FindWindowW", w.HWND, w.LPCWSTR, w.LPCWSTR),
    ("FindWindowExW", w.HWND, w.HWND, w.HWND, w.LPCWSTR, w.LPCWSTR),
    ("SendInput", w.UINT, w.UINT, ctypes.POINTER(INPUT), ctypes.c_int),
    ("MapVirtualKeyW", w.UINT, w.UINT, w.UINT),
    ("VkKeyScanW", ctypes.c_short, w.WCHAR),
    ("VkKeyScanExW", ctypes.c_short, w.WCHAR, ctypes.c_void_p),
    ("MapVirtualKeyExW", w.UINT, w.UINT, w.UINT, ctypes.c_void_p),
    ("GetKeyboardLayout", ctypes.c_void_p, w.DWORD),
    ("GetKeyState", ctypes.c_short, ctypes.c_int),
    ("GetAsyncKeyState", ctypes.c_short, ctypes.c_int),
    ("GetCursorPos", w.BOOL, ctypes.POINTER(w.POINT)),
    ("SetCursorPos", w.BOOL, ctypes.c_int, ctypes.c_int),
    ("GetSystemMetrics", ctypes.c_int, ctypes.c_int),
    ("LockWorkStation", w.BOOL),
    ("ExitWindowsEx", w.BOOL, w.UINT, w.DWORD),
    ("RegisterHotKey", w.BOOL, w.HWND, ctypes.c_int, w.UINT, w.UINT),
    ("UnregisterHotKey", w.BOOL, w.HWND, ctypes.c_int),
    ("GetMessageW", w.BOOL, ctypes.POINTER(w.MSG), w.HWND, w.UINT, w.UINT),
    ("PostThreadMessageW", w.BOOL, w.DWORD, w.UINT, w.WPARAM, w.LPARAM),
    ("OpenClipboard", w.BOOL, w.HWND),
    ("CloseClipboard", w.BOOL),
    ("EmptyClipboard", w.BOOL),
    ("GetClipboardData", w.HANDLE, w.UINT),
    ("SetClipboardData", w.HANDLE, w.UINT, w.HANDLE),
    ("EnumClipboardFormats", w.UINT, w.UINT),
    ("RegisterClipboardFormatW", w.UINT, w.LPCWSTR),
    ("GetClipboardSequenceNumber", w.DWORD),
    ("SetProcessDpiAwarenessContext", w.BOOL, ctypes.c_void_p),
):
    _declare(user32, _name, _result, *_arguments)

for _name, _result, *_arguments in (
    ("OpenProcess", w.HANDLE, w.DWORD, w.BOOL, w.DWORD),
    ("CloseHandle", w.BOOL, w.HANDLE),
    ("QueryFullProcessImageNameW", w.BOOL, w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)),
    ("GetCurrentThreadId", w.DWORD),
    ("GlobalAlloc", w.HGLOBAL, w.UINT, ctypes.c_size_t),
    ("GlobalLock", w.LPVOID, w.HGLOBAL),
    ("GlobalUnlock", w.BOOL, w.HGLOBAL),
    ("GlobalFree", w.HGLOBAL, w.HGLOBAL),
    ("GlobalSize", ctypes.c_size_t, w.HGLOBAL),
    ("GetSystemPowerStatus", w.BOOL, ctypes.POINTER(SYSTEM_POWER_STATUS)),
):
    _declare(kernel32, _name, _result, *_arguments)

_declare(shell32, "ShellExecuteW", w.HINSTANCE, w.HWND, w.LPCWSTR, w.LPCWSTR, w.LPCWSTR, w.LPCWSTR, ctypes.c_int)
_declare(shell32, "SHFileOperationW", ctypes.c_int, ctypes.POINTER(SHFILEOPSTRUCTW))
_declare(shell32, "SHGetKnownFolderPath", ctypes.HRESULT, ctypes.POINTER(GUID), w.DWORD, w.HANDLE,
         ctypes.POINTER(ctypes.c_void_p))
_declare(ole32, "CoTaskMemFree", None, ctypes.c_void_p)
_declare(shlwapi, "AssocQueryStringW", ctypes.c_long, w.DWORD, w.DWORD, w.LPCWSTR, w.LPCWSTR, w.LPWSTR, ctypes.POINTER(w.DWORD))
_declare(dwmapi, "DwmGetWindowAttribute", ctypes.HRESULT, w.HWND, w.DWORD, ctypes.c_void_p, w.DWORD)

SW_RESTORE, SW_MINIMIZE, SW_MAXIMIZE, SW_SHOWNORMAL = 9, 6, 3, 1
WM_CLOSE, WM_SETTINGCHANGE, WM_HOTKEY, WM_QUIT = 0x0010, 0x001A, 0x0312, 0x0012
GW_OWNER, GA_ROOTOWNER = 4, 3
GWL_EXSTYLE, WS_EX_TOOLWINDOW, WS_EX_APPWINDOW, WS_EX_NOACTIVATE = -20, 0x80, 0x40000, 0x08000000
DWMWA_EXTENDED_FRAME_BOUNDS, DWMWA_CLOAKED = 9, 14


def use_real_pixels() -> None:
    """Ask Windows for true screen coordinates on scaled and mixed displays.

    Harmless when Qt has already done it.
    """
    user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))


def opens_links(address: str) -> bool:
    """Whether a program is there for this kind of link, such as "whatsapp:". Without one,
    Windows puts up a box that says so and lets no other window come to the front."""
    scheme = address.partition(":")[0]
    try:
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, scheme) as key:
            winreg.QueryValueEx(key, "URL Protocol")
    except OSError:
        return False
    size = w.DWORD(1024)
    name = ctypes.create_unicode_buffer(size.value)
    # 0x1000: scheme is that of a link. 4: the name of the program.
    return shlwapi.AssocQueryStringW(0x1000, 4, scheme, None, name, ctypes.byref(size)) == 0 and bool(name.value)


def shell_open(target: str, arguments: str | None = None) -> bool:
    """Open a file, address or program the way double-clicking it would."""
    return (shell32.ShellExecuteW(None, "open", target, arguments, None, SW_SHOWNORMAL) or 0) > 32
