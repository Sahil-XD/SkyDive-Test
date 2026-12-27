"""Report what a Windows machine lets us automate.

Run this first on any new machine. It answers the questions the rest of the
project depends on: is there a real desktop, does UI Automation work, how fast
is it, and do synthetic keys and clicks arrive?

    python tools/windows_probe.py [output-folder]

It opens Notepad and Calculator, looks at them, and closes them again.
"""

from __future__ import annotations

import ctypes
import json
import os
import platform
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "test-output/probe")
OUT.mkdir(parents=True, exist_ok=True)
report: dict[str, object] = {}


def section(name):
    """Run a check and record its result, or the error, without stopping."""

    def wrap(fn):
        start = time.perf_counter()
        try:
            report[name] = fn()
        except Exception as exc:  # noqa: BLE001 - a probe reports every failure
            report[name] = {"error": f"{type(exc).__name__}: {exc}"}
        elapsed = round((time.perf_counter() - start) * 1000)
        print(f"\n=== {name} ({elapsed} ms)")
        print(json.dumps(report[name], indent=2, ensure_ascii=False, default=str))
        return fn

    return wrap


user32 = ctypes.WinDLL("user32", use_last_error=True)
user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))


@section("machine")
def machine():
    return {
        "platform": platform.platform(),
        "version": platform.version(),
        "python": sys.version.split()[0],
        "session": os.environ.get("SESSIONNAME"),
        "screen": [user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)],
        "dpi": user32.GetDpiForSystem(),
        "foreground_window": user32.GetForegroundWindow(),
        "admin": bool(ctypes.windll.shell32.IsUserAnAdmin()),
    }


@section("uia_start")
def uia_start():
    global uia, mod
    import comtypes
    import comtypes.client

    mod = comtypes.client.GetModule("UIAutomationCore.dll")
    uia = comtypes.client.CreateObject(mod.CUIAutomation8, interface=mod.IUIAutomation2)
    uia.ConnectionTimeout = 2000
    uia.TransactionTimeout = 5000
    root = uia.GetRootElement()
    children = root.FindAll(mod.TreeScope_Children, uia.CreateTrueCondition())
    return {
        "comtypes": comtypes.__version__,
        "top_level": [
            f"{children.GetElement(i).CurrentClassName} | {children.GetElement(i).CurrentName}"
            for i in range(children.Length)
        ],
    }


def describe_tree(hwnd, limit=80):
    """Read a whole window in one cross-process call and time it."""
    request = uia.CreateCacheRequest()
    for prop in (
        mod.UIA_NamePropertyId,
        mod.UIA_ControlTypePropertyId,
        mod.UIA_BoundingRectanglePropertyId,
        mod.UIA_AutomationIdPropertyId,
        mod.UIA_ClassNamePropertyId,
        mod.UIA_IsEnabledPropertyId,
        mod.UIA_IsOffscreenPropertyId,
        mod.UIA_IsPasswordPropertyId,
        mod.UIA_IsInvokePatternAvailablePropertyId,
        mod.UIA_IsValuePatternAvailablePropertyId,
    ):
        request.AddProperty(prop)
    request.TreeScope = mod.TreeScope_Subtree
    request.TreeFilter = uia.ControlViewCondition
    start = time.perf_counter()
    root = uia.ElementFromHandleBuildCache(hwnd, request)
    cached_ms = (time.perf_counter() - start) * 1000

    rows, stack = [], [(root, 0)]
    start = time.perf_counter()
    while stack:
        element, depth = stack.pop()
        rows.append(
            f"{'  ' * depth}{element.CachedLocalizedControlType if False else element.CachedControlType}"
            f" name={element.CachedName!r} id={element.CachedAutomationId!r}"
            f" class={element.CachedClassName!r} off={bool(element.CachedIsOffscreen)}"
        )
        try:
            kids = element.GetCachedChildren()
        except Exception:  # noqa: BLE001
            kids = None
        if kids:
            for i in reversed(range(kids.Length)):
                stack.append((kids.GetElement(i), depth + 1))
    walk_ms = (time.perf_counter() - start) * 1000
    return {
        "nodes": len(rows),
        "read_ms": round(cached_ms, 1),
        "walk_ms": round(walk_ms, 1),
        "tree": rows[:limit],
    }


def windows_now():
    found = {}

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(hwnd, _):
        if user32.IsWindowVisible(hwnd):
            text = ctypes.create_unicode_buffer(512)
            user32.GetWindowTextW(hwnd, text, 512)
            if text.value:
                found[hwnd] = text.value
        return True

    user32.EnumWindows(visit, 0)
    return found


def open_and_find(command, seconds=15):
    before = set(windows_now())
    subprocess.Popen(command, shell=True)
    end = time.time() + seconds
    while time.time() < end:
        new = {h: t for h, t in windows_now().items() if h not in before}
        if new:
            time.sleep(1.0)
            return next(iter(new.items()))
        time.sleep(0.1)
    raise TimeoutError(f"no new window after {command!r}; have {list(windows_now().values())}")


def screenshot(name):
    import mss
    import mss.tools

    with mss.mss() as grabber:
        shot = grabber.grab(grabber.monitors[0])
        mss.tools.to_png(shot.rgb, shot.size, output=str(OUT / f"{name}.png"))
        return list(shot.size)


@section("desktop_screenshot")
def desktop_screenshot():
    return screenshot("1-desktop")


@section("taskbar_tree")
def taskbar_tree():
    return describe_tree(user32.FindWindowW("Shell_TrayWnd", None), 60)


@section("notepad")
def notepad():
    hwnd, title = open_and_find("notepad.exe")
    result = {"title": title, "foreground": user32.GetForegroundWindow() == hwnd}
    result["uia"] = describe_tree(hwnd)
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    for char in "Hello નમસ્તે नमस्ते":
        send_char(char)
        time.sleep(0.01)
    time.sleep(0.5)
    focused = uia.GetFocusedElement()
    result["focused"] = {
        "type": focused.CurrentControlType,
        "class": focused.CurrentClassName,
        "name": focused.CurrentName,
    }
    pattern = focused.GetCurrentPattern(mod.UIA_ValuePatternId)
    if pattern:
        result["typed_value"] = pattern.QueryInterface(mod.IUIAutomationValuePattern).CurrentValue
    text = focused.GetCurrentPattern(mod.UIA_TextPatternId)
    if text:
        result["typed_text"] = (
            text.QueryInterface(mod.IUIAutomationTextPattern).DocumentRange.GetText(200)
        )
    screenshot("2-notepad")
    subprocess.run("taskkill /f /im notepad.exe", shell=True, capture_output=True)
    return result


@section("calculator")
def calculator():
    hwnd, title = open_and_find("calc.exe", 25)
    result = {"title": title, "uia": describe_tree(hwnd, 70)}
    screenshot("3-calculator")
    subprocess.run("taskkill /f /im CalculatorApp.exe", shell=True, capture_output=True)
    subprocess.run("taskkill /f /im win32calc.exe", shell=True, capture_output=True)
    return result


@section("apps_folder")
def apps_folder():
    import comtypes.client

    shell = comtypes.client.CreateObject("Shell.Application")
    items = shell.NameSpace("shell:AppsFolder").Items()
    names = [(items.Item(i).Name, items.Item(i).Path) for i in range(items.Count)]
    return {"count": len(names), "sample": names[:60]}


@section("voices")
def voices():
    import comtypes.client

    voice = comtypes.client.CreateObject("SAPI.SpVoice")
    tokens = voice.GetVoices()
    return [tokens.Item(i).GetDescription() for i in range(tokens.Count)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class _Union(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("pad", ctypes.c_byte * 32)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _Union)]


def send_char(char):
    units = char.encode("utf-16-le")
    for i in range(0, len(units), 2):
        code = int.from_bytes(units[i : i + 2], "little")
        for flags in (0x0004, 0x0006):
            event = INPUT(type=1)
            event.u.ki = KEYBDINPUT(0, code, flags, 0, 0)
            user32.SendInput(1, ctypes.byref(event), ctypes.sizeof(INPUT))


(OUT / "probe.json").write_text(
    json.dumps(report, indent=2, ensure_ascii=False, default=str), encoding="utf-8"
)
print("\nSaved", OUT / "probe.json")
