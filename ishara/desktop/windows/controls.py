"""Reading and using the controls of other programs through UI Automation.

UI Automation is the interface Windows gives to screen readers. It names every
button and says where it is, so Ishara does not have to guess from pixels, and
it can press a button without touching the mouse pointer.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from typing import Any

import comtypes
import comtypes.client

from ..base import Control, Rect

log = logging.getLogger(__name__)

ROLES = {
    50000: "button", 50001: "calendar", 50002: "checkbox", 50003: "dropdown", 50004: "text box", 50005: "link",
    50006: "image", 50007: "list item", 50008: "list", 50009: "menu", 50010: "menu bar", 50011: "menu item",
    50012: "progress bar", 50013: "radio button", 50014: "scroll bar", 50015: "slider", 50016: "spinner",
    50017: "status bar", 50018: "tab list", 50019: "tab", 50020: "text", 50021: "toolbar", 50022: "tooltip",
    50023: "tree", 50024: "tree item", 50025: "custom", 50026: "group", 50027: "thumb", 50028: "grid",
    50029: "row", 50030: "document", 50031: "split button", 50032: "window", 50033: "pane", 50034: "header",
    50035: "column header", 50036: "table", 50037: "title bar", 50038: "separator", 50040: "app bar",
}

# Property numbers from UIAutomationClient.h
_NAME, _TYPE, _RECT, _ENABLED, _FOCUS, _ID, _PASSWORD, _OFFSCREEN = 30005, 30003, 30001, 30010, 30008, 30011, 30019, 30022
_HELP = 30013
_VALUE, _READONLY, _TOGGLE, _SELECTED, _EXPANDED = 30045, 30046, 30086, 30079, 30070
_HAS_INVOKE, _HAS_TOGGLE, _HAS_SELECT, _HAS_EXPAND, _HAS_VALUE, _HAS_SCROLL = 30031, 30041, 30036, 30028, 30043, 30034
_PROPERTIES = (_NAME, _TYPE, _RECT, _ENABLED, _FOCUS, _ID, _PASSWORD, _OFFSCREEN, _HELP, _VALUE, _READONLY, _TOGGLE,
               _SELECTED, _EXPANDED, _HAS_INVOKE, _HAS_TOGGLE, _HAS_SELECT, _HAS_EXPAND, _HAS_VALUE, _HAS_SCROLL)

_WHOLE_THINGS = {"button", "split button", "link", "menu item", "checkbox", "radio button", "tab", "list item", "tree item", "dropdown", "text box"}
_MOST_CONTROLS = 1500  # a huge spreadsheet or web page is cut off here
_LONGEST_VALUE = 2000


class Controls:
    """A connection to UI Automation, for use on background threads only."""

    def __init__(self) -> None:
        self._local = threading.local()
        self._module = comtypes.client.GetModule("UIAutomationCore.dll")
        # Pressing a button can block until the dialog it opens is closed, so
        # that is done on helper threads which may be left waiting.
        self._helpers = ThreadPoolExecutor(6, "ishara-press", initializer=_join_com)

    @property
    def _uia(self) -> Any:
        """One client per thread, created on first use."""
        client = getattr(self._local, "client", None)
        if client is None:
            _join_com()
            client = comtypes.client.CreateObject(self._module.CUIAutomation8, interface=self._module.IUIAutomation2)
            # Never let one frozen program freeze Ishara.
            client.ConnectionTimeout, client.TransactionTimeout = 1500, 4000
            self._local.client = client
            self._local.request = self._make_request(client, self._module.TreeScope_Subtree)
            self._local.single = self._make_request(client, self._module.TreeScope_Element)
            self._local.hidden = self._make_request(client, self._module.TreeScope_Subtree, hidden=True)
        return client

    def _make_request(self, client: Any, scope: int, hidden: bool = False) -> Any:
        """Say in advance which properties to fetch, and for how much of the tree."""
        request = client.CreateCacheRequest()
        for number in _PROPERTIES:
            request.AddProperty(number)
        request.TreeScope = scope
        visible = client.CreatePropertyCondition(_OFFSCREEN, False)
        request.TreeFilter = client.ControlViewCondition if hidden else client.CreateAndCondition(
            client.ControlViewCondition, visible)
        return request

    # Reading --------------------------------------------------------------------------

    def read_window(self, handle: int, area: str, start_id: int = 1, hidden: bool = False) -> list[Control]:
        """All visible controls of a window, fetched in a single request.

        Asking for each property separately takes a round trip to the other
        program every time: seconds instead of milliseconds.
        """
        uia = self._uia
        try:
            root = uia.ElementFromHandleBuildCache(handle, self._local.hidden if hidden else self._local.request)
        except comtypes.COMError as exc:
            log.warning("could not read window %#x: %s", handle, exc)
            return []
        controls: list[Control] = []
        pending: list[tuple[Any, int | None]] = [(root, None)]
        while pending and len(controls) < _MOST_CONTROLS:
            element, parent = pending.pop()
            control = self._to_control(element, start_id + len(controls), parent, area)
            if control is not None:
                controls.append(control)
                parent = control.id
            try:
                children = element.GetCachedChildren()
                found = [children.GetElement(i) for i in range(children.Length)] if children else []
            except (comtypes.COMError, ValueError):
                found = []
            pending.extend((child, parent) for child in reversed(found))
        return controls

    def _to_control(self, element: Any, number: int, parent: int | None, area: str) -> Control | None:
        try:
            box = element.CachedBoundingRectangle
            rect = Rect(box.left, box.top, box.right - box.left, box.bottom - box.top)
            role = ROLES.get(element.CachedControlType, "custom")
            get = element.GetCachedPropertyValue
            can = set()
            if get(_HAS_INVOKE):
                can.add("press")
            if get(_HAS_TOGGLE):
                can.add("toggle")
            if get(_HAS_SELECT):
                can.add("select")
            if get(_HAS_EXPAND):
                can.add("expand")
            if get(_HAS_SCROLL):
                can.add("scroll")
            password = bool(element.CachedIsPassword)
            value = ""
            if get(_HAS_VALUE):
                if not get(_READONLY):
                    can.add("write")
                if not password:  # never even look at what is in a password box
                    value = str(get(_VALUE) or "")[:_LONGEST_VALUE]
            elif role in ("text box", "document"):
                can.add("write")
            state = ""
            if "toggle" in can:
                state = {0: "off", 1: "on"}.get(get(_TOGGLE), "")
            elif "select" in can and get(_SELECTED):
                state = "selected"
            elif "expand" in can:
                state = {0: "collapsed", 1: "expanded", 2: "expanded"}.get(get(_EXPANDED), "")
            name = (element.CachedName or "").strip()
            if not name and role in ("button", "image", "link", "menu item", "text box"):
                name = str(get(_HELP) or "").strip()
            return Control(
                id=number, role=role, name=" ".join(name.split())[:200], rect=rect,
                enabled=bool(element.CachedIsEnabled), focused=bool(element.CachedHasKeyboardFocus), value=value,
                password=password, can=frozenset(can), state=state, key=element.CachedAutomationId or "",
                parent=parent, area=area, handle=element)
        except (comtypes.COMError, ValueError) as exc:
            log.debug("skipped a control: %s", exc)
            return None

    def refresh(self, control: Control) -> Control | None:
        """Read one control again. None if it is gone or its name has changed."""
        self._uia  # noqa: B018 - connects this thread if it is new
        try:
            element = control.handle.BuildUpdatedCache(self._local.single)
        except (comtypes.COMError, AttributeError, ValueError):
            return None
        now = self._to_control(element, control.id, control.parent, control.area)
        return now if now and now.name == control.name and now.role == control.role and now.rect.area else None

    def reveal(self, handle: int, matches: Callable[[Control], bool]) -> bool:
        """Find something that is out of sight and ask the program to scroll to it."""
        for control in self.read_window(handle, "window", hidden=True):
            if matches(control):
                try:
                    raw = control.handle.GetCurrentPattern(10017)
                    if raw:
                        raw.QueryInterface(self._module.IUIAutomationScrollItemPattern).ScrollIntoView()
                        return True
                except (comtypes.COMError, ValueError) as exc:
                    log.info("could not scroll to a control: %s", exc)
        return False

    def focused(self) -> Control | None:
        uia = self._uia
        try:
            element = uia.GetFocusedElementBuildCache(self._local.single)
        except (comtypes.COMError, ValueError):
            return None
        return self._to_control(element, 0, None, "window") if element else None

    def at(self, x: int, y: int) -> Control | None:
        """The thing at a point of the screen. For the words on a button, the button."""
        uia = self._uia
        try:
            element = uia.ElementFromPointBuildCache(self._module.tagPOINT(x, y), self._local.single)
            found = self._to_control(element, 0, None, "window") if element else None
            walker, above = uia.ControlViewWalker, found
            for _ in range(4):
                if above is None or above.role in _WHOLE_THINGS:
                    break
                element = walker.GetParentElementBuildCache(element, self._local.single)
                above = self._to_control(element, 0, None, "window") if element else None
        except (comtypes.COMError, ValueError):
            return None
        return above if above is not None and above.role in _WHOLE_THINGS else found

    def process_of(self, control: Control) -> int:
        try:
            return int(control.handle.CurrentProcessId)
        except (comtypes.COMError, AttributeError):
            return 0

    # Using ------------------------------------------------------------------------------

    def press(self, control: Control) -> bool:
        """Activate a control. Tries the gentlest suitable way first."""
        m, element = self._module, control.handle
        ways: list[tuple[str, int, Any, Callable[[Any], Any]]] = [
            ("toggle", 10015, m.IUIAutomationTogglePattern, lambda p: p.Toggle()),
            ("expand", 10005, m.IUIAutomationExpandCollapsePattern, _open_or_shut),
            ("select", 10010, m.IUIAutomationSelectionItemPattern, lambda p: p.Select()),
            ("press", 10000, m.IUIAutomationInvokePattern, lambda p: p.Invoke()),
        ]
        first = {"checkbox": "toggle", "radio button": "select", "tab": "select", "list item": "select",
                 "tree item": "select", "dropdown": "expand", "row": "select",
                 "menu item": "expand" if "expand" in control.can else "press"}.get(control.role, "press")
        for name, number, interface, act in sorted(ways, key=lambda way: way[0] != first):
            if name in control.can and self._use(element, number, interface, act):
                return True
        # Older programs only offer their "default action".
        if control.role in ("button", "link", "menu item", "list item", "split button", "image", "custom"):
            return self._use(element, 10018, m.IUIAutomationLegacyIAccessiblePattern, _default_action)
        return False

    def _use(self, element: Any, number: int, interface: Any, act: Callable[[Any], Any]) -> bool:
        def run() -> bool:
            raw = element.GetCurrentPattern(number)
            if not raw:
                return False
            return act(raw.QueryInterface(interface)) is not False

        future: Future[bool] = self._helpers.submit(run)
        try:
            return future.result(timeout=2.5)
        except FutureTimeout:
            return True  # it opened a dialog and is waiting for it
        except (comtypes.COMError, ValueError, OSError) as exc:
            log.info("pattern %s failed: %s", number, exc)
            return False

    def focus(self, control: Control) -> bool:
        try:
            control.handle.SetFocus()
            return True
        except (comtypes.COMError, AttributeError):
            return False

    def is_focused(self, control: Control) -> bool:
        try:
            return bool(control.handle.CurrentHasKeyboardFocus)
        except (comtypes.COMError, AttributeError):
            return False

    def read_text(self, control: Control) -> str | None:
        """What a text box holds now. None when the program does not say."""
        if control.password:
            return None
        m = self._module
        for number, interface, read in (
            (10002, m.IUIAutomationValuePattern, lambda p: p.CurrentValue),
            (10014, m.IUIAutomationTextPattern, lambda p: p.DocumentRange.GetText(200_000)),
        ):
            try:
                raw = control.handle.GetCurrentPattern(number)
                if raw:
                    return str(read(raw.QueryInterface(interface)) or "").replace("\r\n", "\n").replace("\r", "\n")
            except (comtypes.COMError, ValueError):
                continue
        return None

    def selection(self) -> str:
        """The marked text, where the keyboard is."""
        try:
            element = self._uia.GetFocusedElement()
            raw = element.GetCurrentPattern(10014) if element else None
            if not raw:
                return ""
            ranges = raw.QueryInterface(self._module.IUIAutomationTextPattern).GetSelection()
            return "\n".join(ranges.GetElement(i).GetText(20_000) for i in range(ranges.Length)) if ranges else ""
        except (comtypes.COMError, ValueError):
            return ""

    def write_text(self, control: Control, text: str) -> bool:
        try:
            raw = control.handle.GetCurrentPattern(10002)
            if not raw:
                return False
            pattern = raw.QueryInterface(self._module.IUIAutomationValuePattern)
            if pattern.CurrentIsReadOnly:
                return False
            pattern.SetValue(text)
            return True
        except (comtypes.COMError, ValueError):
            return False

    def scroll(self, control: Control, direction: str, amount: int | None) -> bool:
        """Scroll through UI Automation. False when the control does not allow it."""
        try:
            raw = control.handle.GetCurrentPattern(10004)
            if not raw:
                return False
            pattern = raw.QueryInterface(self._module.IUIAutomationScrollPattern)
            sideways = direction in ("left", "right")
            if not (pattern.CurrentHorizontallyScrollable if sideways else pattern.CurrentVerticallyScrollable):
                return False
            none = -1.0
            if direction in ("top", "bottom"):
                pattern.SetScrollPercent(none, 0.0 if direction == "top" else 100.0)
                return True
            before = pattern.CurrentHorizontalScrollPercent if sideways else pattern.CurrentVerticalScrollPercent
            view = pattern.CurrentHorizontalViewSize if sideways else pattern.CurrentVerticalViewSize
            if not 0 < view < 100:
                return False
            # Move by most of a screenful, or a sixth of one for each small notch.
            pages = 0.85 if amount is None else amount * 0.08
            step = 100 * pages * view / (100 - view)
            after = min(100.0, max(0.0, before + (step if direction in ("down", "right") else -step)))
            pattern.SetScrollPercent(*((after, none) if sideways else (none, after)))
            return True
        except (comtypes.COMError, ValueError):
            return False

    def close(self) -> None:
        self._helpers.shutdown(wait=False, cancel_futures=True)


def _join_com() -> None:
    try:
        comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
    except OSError:
        pass  # this thread has already been set up


def _open_or_shut(pattern: Any) -> None:
    if pattern.CurrentExpandCollapseState == 1:
        pattern.Collapse()
    else:
        pattern.Expand()


def _default_action(pattern: Any) -> bool:
    if not pattern.CurrentDefaultAction:
        return False
    pattern.DoDefaultAction()
    return True
