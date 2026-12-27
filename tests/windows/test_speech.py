"""Speech on real Windows: its own voice speaks, and Ishara listens.

This needs no microphone or loudspeaker. The voice writes to memory. Only English
can be tested this way, since the test machine has no Hindi or Gujarati voice.
"""

from __future__ import annotations

import time

import pytest

from ishara.voice import models
from ishara.voice.microphone import RATE


@pytest.fixture(scope="module")
def recogniser(tmp_path_factory):
    import os

    # A user name in Gujarati is a real case, and the speech library cannot open such paths by itself.
    folder = tmp_path_factory.mktemp("ઇશારા")
    os.environ["ISHARA_HOME"] = str(folder)
    os.environ["PROGRAMDATA"] = str(folder)
    try:
        start = time.perf_counter()
        models.download("en")
        print(f"\ndownloaded in {time.perf_counter() - start:.0f} s to {str(models.path_of('en'))!a}")
        from ishara.voice.offline import Offline

        start = time.perf_counter()
        made = Offline(["en"], "en")
        made.wait(60)
        print(f"loaded in {time.perf_counter() - start:.1f} s")
        yield made
        made.close()
    finally:
        del os.environ["ISHARA_HOME"]


def spoken(text: str) -> bytes:
    """What the Windows voice says, as the microphone would deliver it."""
    import comtypes.client

    stream = comtypes.client.CreateObject("SAPI.SpMemoryStream")
    stream.Format.Type = 18  # 16 kHz, 16 bit, one channel
    voice = comtypes.client.CreateObject("SAPI.SpVoice")
    voice.AudioOutputStream = stream
    voice.Speak(text, 0)
    return bytes(bytearray(stream.GetData()))


@pytest.mark.parametrize("sentence, action", [
    ("open notepad", "open_app"), ("scroll down", "scroll"), ("increase the volume", "change_volume"), ("take a screenshot", "screenshot"),
    ("open calculator", "open_app"), ("close this window", "close_window"), ("show numbers", "show_numbers"),
])
def test_windows_speaks_and_ishara_understands(recogniser, sentence, action):
    from ishara.language.parser import parse

    sound = bytes(9600) + spoken(sentence) + bytes(RATE)
    recogniser.begin()
    start = time.perf_counter()
    for i in range(0, len(sound), 1600):
        recogniser.feed(sound[i:i + 1600])
    heard = recogniser.finish()
    print(f"\n  said {sentence!r}, heard {heard and heard.text!r}, sure {heard.sure:.2f}, {time.perf_counter() - start:.2f} s for {len(sound) / 32000:.1f} s of sound")
    assert heard and heard.understood
    assert [a.name for a in parse(heard.text).actions] == [action]


def test_voices_that_windows_has():
    from ishara.voice.speaker import Speaker

    speaking = []
    speaker = Speaker(speaking.append)
    assert speaker.wait_until_ready(15)
    print("\nlanguages that can be read aloud:", sorted(speaker.languages))
    assert "en" in speaker.languages
    speaker.say("Opened Notepad", "en")
    end = time.monotonic() + 8
    while not speaking and time.monotonic() < end:
        time.sleep(0.05)
    speaker.close()
    # Without a loudspeaker Windows refuses to speak, which must not break anything.
    assert speaking in ([], [True], [True, False])
