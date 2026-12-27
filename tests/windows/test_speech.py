"""Speech on real Windows: a computer voice speaks, and Ishara listens.

This needs no microphone or loudspeaker, because the voices write to memory. English
is spoken by Windows itself. It has no Hindi or Gujarati voice on the test machine,
so the free voices of the Piper project speak those. They are downloaded during the
test and are not a part of Ishara. To run it: pip install piper-tts
"""

from __future__ import annotations

import os
import shutil
import threading
import time
from pathlib import Path

import pytest

from ishara.language.parser import parse
from ishara.voice import models
from ishara.voice.microphone import RATE

VOICES = {"hi": ("hi_IN-rohan-medium", None), "gu": ("gu_IN-google-medium", 6)}


@pytest.fixture(scope="module", autouse=True)
def folder(tmp_path_factory):
    # A user name in Gujarati is a real case, and the speech library cannot open such paths by itself.
    folder = tmp_path_factory.mktemp("ઇશારા")
    before = {name: os.environ.get(name) for name in ("ISHARA_HOME", "PROGRAMDATA")}
    os.environ.update({name: str(folder) for name in before})
    yield folder
    for name, value in before.items():
        if value is None:
            del os.environ[name]
        else:
            os.environ[name] = value


def _recogniser(languages: list[str]):
    from ishara.voice.offline import Offline

    for language in languages:
        kept = Path(os.environ["TEST_MODELS"]) / models.MODELS[language].name if os.environ.get("TEST_MODELS") else None
        if kept and kept.is_dir() and not models.is_ready(language):
            shutil.copytree(kept, models.path_of(language))
        if not models.is_ready(language):
            start = time.perf_counter()
            models.download(language)
            print(f"\ndownloaded {language} in {time.perf_counter() - start:.0f} s to {str(models.path_of(language))!a}")
            if kept:
                shutil.copytree(models.path_of(language), kept)
    start = time.perf_counter()
    made = Offline(languages, languages[0])
    made.wait(90)
    print(f"loaded {', '.join(languages)} in {time.perf_counter() - start:.1f} s")
    return made


@pytest.fixture(scope="module")
def english():
    made = _recogniser(["en"])
    yield made
    made.close()


@pytest.fixture(scope="module")
def all_three():
    made = _recogniser(["en", "hi", "gu"])
    yield made
    made.close()


def windows_says(text: str) -> bytes:
    """What the Windows voice says, as the microphone would deliver it."""
    import comtypes.client

    stream = comtypes.client.CreateObject("SAPI.SpMemoryStream")
    stream.Format.Type = 18  # 16 kHz, 16 bit, one channel
    voice = comtypes.client.CreateObject("SAPI.SpVoice")
    voice.AudioOutputStream = stream
    voice.Speak(text, 0)
    return bytes(bytearray(stream.GetData()))


@pytest.fixture(scope="module")
def piper_says(tmp_path_factory):
    piper = pytest.importorskip("piper_tts")
    import numpy
    from piper_tts.download_voices import download_voice

    voices, folder = {}, Path(os.environ.get("TEST_MODELS") or tmp_path_factory.mktemp("voices"))
    folder.mkdir(exist_ok=True)

    def say(text: str, language: str) -> bytes:
        name, speaker = VOICES[language]
        if name not in voices:
            if not (folder / f"{name}.onnx").exists():
                download_voice(name, folder)
            voices[name] = piper.PiperVoice.load(folder / f"{name}.onnx")
        # Without its usual randomness, so that every run hears the same.
        style = piper.SynthesisConfig(speaker_id=speaker, noise_scale=0.001, noise_w_scale=0.001)
        chunks = list(voices[name].synthesize(text, style))
        sound = numpy.frombuffer(b"".join(chunk.audio_int16_bytes for chunk in chunks), dtype=numpy.int16)
        length = round(len(sound) * RATE / chunks[0].sample_rate)
        return numpy.interp(numpy.linspace(0, len(sound) - 1, length), numpy.arange(len(sound)), sound).astype(numpy.int16).tobytes()

    return say


def listen(recogniser, sentence: str, sound: bytes) -> list[str]:
    """What Ishara would do after hearing this."""
    sound = bytes(9600) + sound + bytes(RATE)
    recogniser.begin()
    start = time.perf_counter()
    for i in range(0, len(sound), 1600):
        recogniser.feed(sound[i:i + 1600])
    heard = recogniser.finish()
    took = time.perf_counter() - start
    print(f"\n  said {sentence!r}, heard {heard and heard.text!r}, sure {heard.sure if heard else 0:.2f}, {took:.2f} s for {len(sound) / 32000:.1f} s of sound")
    return [a.name for a in parse(heard.text, heard.language).actions] if heard and heard.understood else []


@pytest.mark.parametrize("sentence, action", [
    ("open notepad", "open_app"), ("scroll down", "scroll"), ("increase the volume", "change_volume"), ("take a screenshot", "screenshot"),
    ("open calculator", "open_app"), ("close this window", "close_window"), ("show numbers", "show_numbers"),
])
def test_windows_speaks_and_ishara_understands(english, sentence, action):
    assert listen(english, sentence, windows_says(sentence)) == [action]


@pytest.mark.parametrize("language, sentence, action", [
    ("hi", "नोटपैड खोलो", "open_app"), ("hi", "आवाज़ बढ़ाओ", "change_volume"), ("hi", "नीचे स्क्रॉल करो", "scroll"),
    ("hi", "यह विंडो बंद करो", "close_window"), ("hi", "कैलकुलेटर खोलो", "open_app"), ("hi", "वापस करो", "undo"),
    ("gu", "નોટપેડ ખોલો", "open_app"), ("gu", "અવાજ વધારો", "change_volume"), ("gu", "નીચે સ્ક્રોલ કરો", "scroll"),
    ("gu", "આ વિન્ડો બંધ કરો", "close_window"), ("gu", "કેલ્ક્યુલેટર ખોલો", "open_app"), ("gu", "પાછું કરો", "undo"),
])
def test_hindi_and_gujarati_while_all_three_are_listened_for(all_three, piper_says, language, sentence, action):
    assert listen(all_three, sentence, piper_says(sentence, language)) == [action]


def test_voices_that_windows_has():
    from ishara.voice.speaker import Speaker

    speaking = []
    speaker = Speaker(speaking.append)
    assert speaker.wait_until_ready(15)
    print("\nlanguages that can be read aloud:", sorted(speaker.languages))
    assert "en" in speaker.languages
    # A test machine has no loudspeaker. That must not silence Ishara for good.
    speaker.say("Opened Notepad", "en")
    end = time.monotonic() + 8
    while not speaking and time.monotonic() < end:
        time.sleep(0.05)
    time.sleep(0.5)
    assert any(t.name == "ishara-speaking" for t in threading.enumerate()), "the voice is gone for good"
    speaker.close()
    # Without a loudspeaker Windows refuses to speak, which must not break anything.
    assert speaking in ([], [True], [True, False])
