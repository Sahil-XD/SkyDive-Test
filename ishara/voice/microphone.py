"""The microphone, as a stream of short pieces of sound."""

from __future__ import annotations

import logging
import queue
import sys
from typing import Any

from ..desktop.base import Problem

log = logging.getLogger(__name__)

RATE = 16_000  # what speech recognition wants
PIECE = 0.05  # seconds


def _sounddevice() -> Any:
    try:
        import sounddevice
    except (ImportError, OSError) as exc:  # the audio library itself may be missing
        log.warning("no audio library: %s", exc)
        raise Problem("no_microphone") from None
    return sounddevice


def names() -> list[str]:
    """Microphones to choose from. Windows lists each one several times, so keep one of each."""
    try:
        sd = _sounddevice()
        wasapi = _wasapi(sd)
        devices = [d for d in sd.query_devices() if d["max_input_channels"] > 0]
    except Exception:  # an audio driver can fail in ways of its own
        return []
    if wasapi is not None:
        devices = [d for d in devices if d["hostapi"] == wasapi]
    return list(dict.fromkeys(d["name"] for d in devices))


def _wasapi(sd: Any) -> int | None:
    """The modern audio system of Windows. The older ones shorten names and are slower to start."""
    if sys.platform != "win32":
        return None
    return next((i for i, api in enumerate(sd.query_hostapis()) if "WASAPI" in api["name"]), None)


class Microphone:
    """Open while in use only, so that Windows shows its microphone sign only then."""

    def __init__(self, name: str = "") -> None:
        self.name = name
        self._pieces: queue.Queue[bytes] = queue.Queue()
        self._stream: Any = None

    def start(self) -> None:
        if self._stream is not None:
            return
        sd = _sounddevice()
        self._pieces = queue.Queue()
        failure: Exception | None = None
        for device, extra in self._ways(sd):
            try:
                stream = sd.RawInputStream(samplerate=RATE, blocksize=round(RATE * PIECE), device=device, channels=1, dtype="int16",
                                           callback=self._heard, extra_settings=extra)
                stream.start()
            except Exception as exc:  # PortAudioError, or ValueError for a device that has gone
                failure = exc
                log.info("microphone %s did not open: %s", device, exc)
                continue
            self._stream = stream
            return
        log.warning("no microphone could be opened: %s", failure)
        raise Problem("no_microphone")

    def _ways(self, sd: Any) -> list[tuple[int | None, Any]]:
        """Devices to try, best first: the chosen one, then what Windows uses."""
        ways: list[tuple[int | None, Any]] = []
        wasapi = _wasapi(sd)
        if wasapi is not None:
            # Microphones run at their own rate. Let Windows convert it.
            converted = sd.WasapiSettings(auto_convert=True)
            chosen = [i for i, d in enumerate(sd.query_devices())
                      if self.name and d["name"] == self.name and d["hostapi"] == wasapi and d["max_input_channels"] > 0]
            ways += [(i, converted) for i in chosen]
            usual = sd.query_hostapis(wasapi)["default_input_device"]
            if usual >= 0:
                ways.append((usual, converted))
        return [*ways, (None, None)]

    def _heard(self, data: Any, _frames: int, _time: Any, _status: Any) -> None:
        self._pieces.put(bytes(data))

    def read(self, timeout: float = 1.0) -> bytes | None:
        """The next piece of sound. None if none came, as when the microphone was unplugged."""
        try:
            return self._pieces.get(timeout=timeout)
        except queue.Empty:
            return None

    def stop(self) -> None:
        stream, self._stream = self._stream, None
        if stream is not None:
            try:
                stream.stop()
                stream.close()
            except Exception as exc:
                log.info("closing the microphone: %s", exc)
