"""A thread for the Windows shell: the app list, Explorer's windows and the recycle bin.

These objects only work on a thread of the older, "single-threaded" kind, while UI
Automation wants the other kind. On the wrong one they do not fail loudly, they
just come back empty, so everything that uses them goes through here.
"""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from typing import Any, TypeVar

import comtypes
import comtypes.client

T = TypeVar("T")
_thread = ThreadPoolExecutor(1, "ishara-shell", initializer=comtypes.CoInitialize)


def run(act: Callable[..., T], *args: Any, timeout: float = 20.0) -> T:
    """Do something with shell objects and return its result. Raises OSError if Windows does not answer."""
    try:
        return _thread.submit(act, *args).result(timeout)
    except FutureTimeout:
        raise OSError("the Windows shell did not answer") from None
    except comtypes.COMError as exc:  # which is not an OSError by itself
        raise OSError(f"the Windows shell refused: {exc}") from exc


def application() -> Any:
    """The shell itself. Only for use inside run()."""
    return comtypes.client.CreateObject("Shell.Application")
