"""Finding, moving and closing windows."""

from __future__ import annotations

import ctypes
import os
import time
from ctypes import wintypes as w
from functools import lru_cache

from ..base import Problem, Rect, Window
from . import api
from .api import dwmapi, kernel32, user32

# Parts of Windows itself that look like windows but are not ones to list.
_SHELL_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd", "Windows.UI.Core.CoreWindow",
                  "ForegroundStaging", "XamlExplorerHostIslandWindow", "TopLevelWindowForOverflowXamlIsland"}
# The Start menu and Windows Search. They take over the keyboard without being
# ordinary windows, and text typed into them is searched for on the internet.
_START_PROGRAMS = {"searchhost", "startmenuexperiencehost", "searchapp", "searchui", "shellexperiencehost"}
START = "start menu"
_SENSITIVE_PROGRAMS = {"systemsettings", "sechealthui"}
# Menus and drop-down lists open as separate windows of their own.
_POPUP_CLASSES = ("#32768", "Xaml_WindowedPopupClass", "ComboLBox", "DropDown", "Chrome_WidgetWin_1", "Popup",
                  "Microsoft.UI.Content.PopupWindowSiteBridge", "NUIDialog", "Net UI Tool Window")


def class_name(handle: int) -> str:
    buffer = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(handle, buffer, 256)
    return buffer.value


def title(handle: int) -> str:
    buffer = ctypes.create_unicode_buffer(512)
    user32.GetWindowTextW(handle, buffer, 512)
    return buffer.value


def process_id(handle: int) -> int:
    pid = w.DWORD()
    user32.GetWindowThreadProcessId(handle, ctypes.byref(pid))
    return pid.value


@lru_cache(maxsize=512)
def _program(pid: int, _minute: int) -> str:
    process = kernel32.OpenProcess(0x1000, False, pid)  # only enough access to read its name
    if not process:
        return ""
    try:
        size = w.DWORD(1024)
        buffer = ctypes.create_unicode_buffer(size.value)
        if not kernel32.QueryFullProcessImageNameW(process, 0, buffer, ctypes.byref(size)):
            return ""
        return buffer.value
    finally:
        kernel32.CloseHandle(process)


def program_path(pid: int) -> str:
    # Process numbers get reused, so do not remember one for long.
    return _program(pid, int(time.monotonic() // 60))


def bounds(handle: int) -> Rect:
    """The visible frame, without the invisible border Windows adds for resizing."""
    rect = w.RECT()
    try:
        dwmapi.DwmGetWindowAttribute(handle, api.DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(rect), ctypes.sizeof(rect))
    except OSError:  # it may have closed a moment ago
        user32.GetWindowRect(handle, ctypes.byref(rect))
    return Rect(rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top)


def _is_cloaked(handle: int) -> bool:
    """True for windows that exist but are not shown, such as suspended Store apps."""
    value = w.DWORD()
    try:
        dwmapi.DwmGetWindowAttribute(handle, api.DWMWA_CLOAKED, ctypes.byref(value), ctypes.sizeof(value))
    except OSError:
        return False
    return bool(value.value)


def all_handles() -> list[int]:
    found: list[int] = []

    @api.EnumWindowsProc
    def visit(handle: int, _: int) -> bool:
        found.append(handle)
        return True

    user32.EnumWindows(visit, 0)
    return found


def describe(handle: int) -> Window:
    pid = process_id(handle)
    path = program_path(pid)
    app = os.path.splitext(os.path.basename(path))[0].lower()
    name = title(handle)
    if app in _START_PROGRAMS:
        app, name = START, name or "Start"
    if app == "applicationframehost":  # every Store app shares this program
        app = name.lower()
        # The name depends on the language of Windows, so look inside for the ones that matter for safety.
        inner = user32.FindWindowExW(handle, None, "Windows.UI.Core.CoreWindow", None)
        program = os.path.splitext(os.path.basename(program_path(process_id(inner))))[0].lower() if inner else ""
        if program in _SENSITIVE_PROGRAMS:
            app = program
    state = "minimized" if user32.IsIconic(handle) else "maximized" if user32.IsZoomed(handle) else "normal"
    return Window(handle, name, app, bounds(handle), state, pid, class_name(handle))


def is_ordinary(handle: int) -> bool:
    if not user32.IsWindowVisible(handle) or not title(handle) or _is_cloaked(handle):
        return False
    style = user32.GetWindowLongPtrW(handle, api.GWL_EXSTYLE)
    if style & api.WS_EX_TOOLWINDOW and not style & api.WS_EX_APPWINDOW:
        return False
    return class_name(handle) not in _SHELL_CLASSES and process_id(handle) != os.getpid()


def is_question(handle: int) -> bool:
    """A box without a title that something has put up on its own, such as Windows' "We can't open
    this link". It is not worth listing, but it gets the keys while it is there."""
    return (bool(user32.IsWindowVisible(handle)) and not _is_cloaked(handle) and class_name(handle) not in _SHELL_CLASSES
            and process_id(handle) != os.getpid() and bounds(handle).area > 20_000)


def windows() -> list[Window]:
    return [describe(h) for h in all_handles() if is_ordinary(h)]


def foreground() -> int:
    return user32.GetForegroundWindow() or 0


def start_is_open() -> bool:
    front = foreground()
    path = program_path(process_id(front)) if front else ""
    return os.path.splitext(os.path.basename(path))[0].lower() in _START_PROGRAMS


def close_start(patience: float = 1.5) -> bool:
    """Close the Start menu. Windows refuses to bring anything else forward while it is open."""
    from .keyboard_mouse import press_keys

    end = time.monotonic() + patience
    while start_is_open():
        if time.monotonic() > end:
            return False
        press_keys("escape")
        pause = time.monotonic() + 0.25
        while start_is_open() and time.monotonic() < pause:
            time.sleep(0.02)
    return True


def popups_of(window: Window) -> list[int]:
    """Open menus and drop-downs that belong to a window, topmost first."""
    found = []
    for handle in all_handles():
        if handle == window.handle:
            break  # everything after this lies behind the window
        if not user32.IsWindowVisible(handle) or process_id(handle) != window.pid or _is_cloaked(handle):
            continue
        if class_name(handle) in _POPUP_CLASSES or user32.GetWindow(handle, api.GW_OWNER) == window.handle:
            if bounds(handle).area > 100:
                found.append(handle)
    return found


def activate(handle: int) -> None:
    """Bring a window to the front.

    Windows only lets the program that received the last input do this. A tap of
    an unused key makes Ishara that program.
    """
    from .keyboard_mouse import _key, _send

    if foreground() == handle:
        return
    close_start()
    if user32.IsIconic(handle):
        user32.ShowWindow(handle, api.SW_RESTORE)
    for attempt in range(4):
        if foreground() == handle:
            return
        if attempt == 1:
            _send([_key(0xFC), _key(0xFC, up=True)])  # a key code that no program uses
        elif attempt:
            # Some boxes forbid others to come forward until Alt is pressed. The other
            # key in between keeps Alt from opening a menu.
            _send([_key(0x12), _key(0xFC), _key(0xFC, up=True), _key(0x12, up=True)])
        user32.SetForegroundWindow(handle)
        user32.BringWindowToTop(handle)
        end = time.monotonic() + 0.25
        while time.monotonic() < end:
            if foreground() == handle:
                return
            time.sleep(0.01)
    # A dialog of the same program may rightly be in front of its main window.
    if process_id(foreground()) != process_id(handle):
        raise Problem("cannot_activate", name=title(handle))


def close(handle: int, patience: float = 1.5) -> bool:
    user32.PostMessageW(handle, api.WM_CLOSE, 0, 0)
    end = time.monotonic() + patience
    while time.monotonic() < end:
        if not user32.IsWindow(handle) or not user32.IsWindowVisible(handle):
            return True
        time.sleep(0.03)
    return False


def placement(handle: int) -> tuple[int, tuple[int, int, int, int]]:
    info = api.WINDOWPLACEMENT(length=ctypes.sizeof(api.WINDOWPLACEMENT))
    user32.GetWindowPlacement(handle, ctypes.byref(info))
    r = info.rcNormalPosition
    return info.showCmd, (r.left, r.top, r.right, r.bottom)


def restore_placement(handle: int, saved: tuple[int, tuple[int, int, int, int]]) -> None:
    show, normal = saved
    info = api.WINDOWPLACEMENT(length=ctypes.sizeof(api.WINDOWPLACEMENT), showCmd=show, rcNormalPosition=w.RECT(*normal))
    user32.SetWindowPlacement(handle, ctypes.byref(info))


def set_state(handle: int, state: str) -> None:
    command, is_done = {
        "minimize": (api.SW_MINIMIZE, lambda: user32.IsIconic(handle)),
        "maximize": (api.SW_MAXIMIZE, lambda: user32.IsZoomed(handle)),
        "restore": (api.SW_RESTORE, lambda: not user32.IsIconic(handle)),
    }.get(state, (None, None))
    if command is not None:
        user32.ShowWindow(handle, command)
        end = time.monotonic() + 1.0  # a busy program takes a moment to obey
        while not is_done() and time.monotonic() < end:
            time.sleep(0.02)
        return
    # Half of the screen the window is on, leaving the taskbar free.
    if user32.IsZoomed(handle) or user32.IsIconic(handle):
        user32.ShowWindow(handle, api.SW_RESTORE)
    info = api.MONITORINFO(cbSize=ctypes.sizeof(api.MONITORINFO))
    user32.GetMonitorInfoW(user32.MonitorFromWindow(handle, 2), ctypes.byref(info))
    work = info.rcWork
    half = (work.right - work.left) // 2
    left = work.left + (half if state == "right" else 0)
    outer = w.RECT()
    user32.GetWindowRect(handle, ctypes.byref(outer))
    inner = bounds(handle)
    edge_left, edge_right = inner.x - outer.left, outer.right - (inner.x + inner.width)
    edge_top, edge_bottom = inner.y - outer.top, outer.bottom - (inner.y + inner.height)
    user32.SetWindowPos(handle, None, left - edge_left, work.top - edge_top, half + edge_left + edge_right,
                        work.bottom - work.top + edge_top + edge_bottom, 0x0014)
