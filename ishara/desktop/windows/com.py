"""Getting hold of the parts of Windows that are written as COM objects.

For each kind the comtypes library writes a small Python file at the first use. If two
threads need the same one at the same moment, one reads what the other has half
written, and Ishara would not start. So everybody has to come through here.
"""

from __future__ import annotations

import logging
import random
import threading
import time
from collections.abc import Callable
from typing import Any

import comtypes
import comtypes.client

log = logging.getLogger(__name__)
_one_at_a_time = threading.RLock()


def module(library: str) -> Any:
    """The Python side of a library such as "UIAutomationCore.dll"."""
    return _patiently(lambda: comtypes.client.GetModule(library))


def create(name: Any, **more: Any) -> Any:
    """A new object. Raises OSError or COMError when Windows has none."""
    return _patiently(lambda: comtypes.client.CreateObject(name, **more))


def _patiently(make: Callable[[], Any]) -> Any:
    for attempt in range(6):
        with _one_at_a_time:
            try:
                return make()
            except (OSError, comtypes.COMError):
                raise
            except Exception as exc:  # another Ishara, started a moment ago, is still writing the file
                if attempt == 5:
                    raise
                log.warning("trying again, because %s: %s", type(exc).__name__, exc)
        time.sleep(0.2 + random.random())  # not in step with the other one
    raise AssertionError("not reached")
