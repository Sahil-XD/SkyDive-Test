"""Listening, without a microphone or a speech model."""

from __future__ import annotations

import hashlib
import http.server
import io
import json
import math
import random
import threading
import time
import zipfile
from array import array

import pytest

from ishara.desktop.base import Problem
from ishara.voice import models, online
from ishara.voice.choose import Guess, Heard, choose
from ishara.voice.listener import Listener, without_wake_word
from ishara.voice.microphone import PIECE, RATE
from ishara.voice.phrases import as_written, expected, usual
from ishara.voice.silence import Voice
from ishara.voice.speaker import speakable

SAMPLES = round(RATE * PIECE)
_noise = random.Random(3)


def quiet(level=12):
    return array("h", [_noise.randint(-level, level) for _ in range(SAMPLES)]).tobytes()


def loud(pitch=220, level=6000):
    return array("h", [round(level * math.sin(2 * math.pi * pitch * i / RATE)) + _noise.randint(-300, 300) for i in range(SAMPLES)]).tobytes()


# Speech and silence ----------------------------------------------------------------------------


def test_speech_is_told_from_a_quiet_room():
    voice = Voice(PIECE)
    for _ in range(20):
        voice.feed(quiet())
    assert voice.spoke == 0 and voice.waited == pytest.approx(1.0)
    for _ in range(10):
        voice.feed(loud())
    assert voice.spoke > 0.4 and voice.quiet_for == 0 and voice.level > 0.3
    for _ in range(12):
        voice.feed(quiet())
    assert voice.quiet_for == pytest.approx(0.6, abs=0.11)


def test_a_noisy_fan_is_the_room_and_not_speech():
    voice = Voice(PIECE)
    for _ in range(60):
        voice.feed(loud(pitch=50, level=2500))  # the hum of a fan on Indian mains
    assert voice.spoke == 0
    for _ in range(8):
        voice.feed(loud(pitch=900, level=9000))
    assert voice.spoke > 0.2


def test_a_single_knock_is_not_speech():
    voice = Voice(PIECE)
    for _ in range(10):
        voice.feed(quiet())
    voice.feed(loud())
    for _ in range(5):
        voice.feed(quiet())
    assert voice.spoke == 0


# The listener ---------------------------------------------------------------------------------------


class PretendMicrophone:
    """Plays pieces of sound as fast as they are asked for, then silence."""

    def __init__(self, pieces):
        self.pieces, self.opened, self.open_now = list(pieces), 0, False

    def __call__(self):
        return self

    def start(self):
        self.opened += 1
        self.open_now = True

    def read(self, timeout=1.0):
        time.sleep(0.0005)
        return self.pieces.pop(0) if self.pieces else quiet()

    def stop(self):
        self.open_now = False


class PretendRecogniser:
    """Hears the next sentence of a script, one word for every loud piece."""

    ready = True

    def __init__(self, *sentences, language="en"):
        self.sentences, self.language, self.words = list(sentences), language, 0
        self.names = None

    def begin(self, names=()):
        self.words, self.names = 0, tuple(names)

    def feed(self, piece):
        self.words += max(array("h", piece)) > 3000

    def so_far(self):
        said = " ".join(self.sentences[0].split()[:self.words]) if self.sentences else ""
        return Heard(said, self.language, True, 1.5) if said else None

    def finish(self, meant=True):
        return Heard(self.sentences.pop(0), self.language, True, 1.5) if self.sentences and self.words else None

    def close(self):
        pass


def speech(words, pause=1.2):
    return [loud() for _ in range(words)] + [quiet() for _ in range(round(pause / PIECE))]


@pytest.fixture
def listen(monkeypatch):
    """Runs a listener at the speed of the computer instead of the clock."""
    made = []
    clock = [1000.0]
    monkeypatch.setattr("ishara.voice.listener.time.monotonic", lambda: clock[0])

    def start(pieces, recogniser, **options):
        microphone = PretendMicrophone([quiet() for _ in range(6)] + pieces)
        real_read = microphone.read

        def read(timeout=1.0):
            clock[0] += PIECE
            return real_read(timeout)

        microphone.read = read
        listener = Listener(recogniser, microphone=microphone, **options)
        listener.heard, listener.partials, listener.problems, listener.states = [], [], [], []
        listener.on_sentence = listener.heard.append
        listener.on_partial = lambda heard, settled: listener.partials.append((heard.text, settled))
        listener.on_problem = listener.problems.append
        listener.on_state = listener.states.append
        listener.mic = microphone
        made.append(listener)
        return listener

    yield start
    for listener in made:
        listener.close()


def until(check, seconds=5.0):
    end = time.perf_counter() + seconds
    while not check():
        assert time.perf_counter() < end, "never happened"
        time.sleep(0.002)


def test_a_sentence_is_heard_and_the_microphone_closes_again(listen):
    listener = listen(speech(3), PretendRecogniser("open the notepad"), names=lambda: ("Save",))
    listener.listen(patience=2)
    until(lambda: listener.states == [True, False])
    assert [h.text for h in listener.heard] == ["open the notepad"]
    assert ("open the", False) in listener.partials
    assert ("open the notepad", True) in listener.partials, "a pause makes the words settled"
    assert not listener.mic.open_now and listener.recogniser.names == ("Save",)


def test_two_sentences_need_the_shortcut_only_once(listen):
    listener = listen(speech(2) + speech(3), PretendRecogniser("open notepad", "type good morning"))
    listener.listen()
    until(lambda: listener.states[-1:] == [False])
    assert [h.text for h in listener.heard] == ["open notepad", "type good morning"]
    assert listener.mic.opened == 1


def test_a_pause_after_and_does_not_end_the_sentence(listen):
    listener = listen([*(loud() for _ in range(3)), *(quiet() for _ in range(20)), *speech(2)], PretendRecogniser("open notepad and type hello"))
    listener.listen()
    until(lambda: listener.heard)
    assert listener.heard[0].text == "open notepad and type hello"
    assert ("open notepad and type hello", True) in listener.partials


def test_nothing_said_turns_it_off(listen):
    listener = listen([], PretendRecogniser())
    listener.listen(patience=3)
    until(lambda: listener.states == [True, False])
    assert listener.heard == [] and listener.problems == []


def test_talk_that_follows_a_command_is_left_alone(listen):
    class Unsure(PretendRecogniser):
        def finish(self, meant=True):
            heard = super().finish()
            return heard and (Heard(heard.text, "en", True, 0.3) if heard.text == "mute" else heard)

    listener = listen(speech(2) + speech(2) + speech(2), Unsure("mute", "mute", "open notepad"))
    ignored = []
    listener.on_ignored = ignored.append
    listener.listen()
    until(lambda: listener.states[-1:] == [False])
    assert [h.text for h in listener.heard] == ["mute", "open notepad"], "the first was expected, the second only might be meant"
    assert [h.text for h in ignored] == ["mute"]


def test_hands_free_only_acts_after_the_wake_word(listen):
    listener = listen(speech(3) + speech(3) + speech(2), PretendRecogniser("what a day", "computer open notepad", "type hello"))
    listener.set_hands_free(True)
    until(lambda: len(listener.heard) == 2)
    assert [h.text for h in listener.heard] == ["open notepad", "type hello"], "the next sentence needs no wake word"
    listener.set_hands_free(False)
    listener.stop()
    until(lambda: listener.states[-1:] == [False])


@pytest.mark.parametrize("said, rest", [
    ("computer open notepad", "open notepad"), ("hey computer, open notepad", "open notepad"), ("कंप्यूटर नोटपैड खोलो", "नोटपैड खोलो"),
    ("કમ્પ્યુટર નોટપેડ ખોલો", "નોટપેડ ખોલો"), ("ઇશારા અવાજ વધારો", "અવાજ વધારો"), ("computer", ""), ("open the computer settings", None), ("", None),
])
def test_wake_word(said, rest):
    assert without_wake_word(said) == rest


def test_ishara_does_not_listen_to_itself(listen):
    listener = listen(speech(4), PretendRecogniser("this is the answer"))
    listener.hush(True)
    listener.listen(patience=1.5)
    until(lambda: listener.states == [True, False])
    assert listener.heard == []


def test_a_dead_microphone_is_noticed(listen):
    listener = listen([bytes(SAMPLES * 2)] * 100, PretendRecogniser("never heard"))
    listener.listen()
    until(lambda: listener.problems)
    assert listener.problems[0].key == "microphone_silent" and not listener.listening


def test_a_missing_microphone_is_reported_once():
    class Missing:
        def start(self):
            raise Problem("no_microphone")

    listener = Listener(PretendRecogniser(), microphone=Missing)
    problems = []
    listener.on_problem = problems.append
    listener.listen()
    until(lambda: problems)
    time.sleep(0.05)
    assert [p.key for p in problems] == ["no_microphone"]
    listener.close()


# Choosing between guesses ----------------------------------------------------------------------------------


def test_agreement_gives_the_language_away():
    heard = choose([Guess("en", (("mute", 60.0),), "no pet call oh", 0.4), Guess("hi", (("नोटपैड खोलो", 90.0),), "नोटपैड खोलो", 0.9),
                    Guess("gu", (("નોટપેડ ખોલો", 80.0),), "લોટ પેટ ખોળો", 0.5)])
    assert (heard.text, heard.language, heard.understood) == ("नोटपैड खोलो", "hi", True)


def test_the_language_spoken_lately_decides_what_sounds_the_same_in_two():
    same = [Guess("hi", (("नोटपैड खोलो", 90.0),), "नोटपैड खोलो", 0.9), Guess("gu", (("નોટપેડ ખોલો", 80.0),), "નોટપેડ ખોલો", 0.8)]
    assert not choose(same, "en").clear
    assert choose(same, "en", lately="gu").text == "નોટપેડ ખોલો"
    assert choose(same, "en", lately="hi").text == "नोटपैड खोलो"
    assert choose(same, "gu", lately="hi").language == "gu", "the language of the settings comes first"
    english_too = [Guess("en", (("notepad hello", 80.0),), "not a bad hello", 0.6), same[0]]
    assert choose(english_too, "en").text == "नोटपैड खोलो", "English shares only names with Hindi"
    only_gujarati = [Guess("hi", (("वापस जाओ", 50.0),), "अवाज बदा रो", 0.4), Guess("gu", (("અવાજ વધારો", 80.0),), "અવાજ વધારો", 0.8)]
    assert choose(only_gujarati, "en").clear and choose(only_gujarati, "en").language == "gu"


def test_a_known_name_beats_an_unknown_one():
    heard = choose([Guess("gu", (("કામ ખોલો", 101.0), ("ક્રોમ ખોલો", 100.0)), "ક્રોમ ખોલો", 0.7)])
    assert heard.text == "ક્રોમ ખોલો"


def test_words_to_write_come_from_the_free_recogniser():
    heard = choose([Guess("en", (("type word", 90.0),), "type hello world", 0.95)])
    assert heard.text == "type hello world" and heard.free_text


def test_ordinary_talk_is_not_a_command():
    heard = choose([Guess("en", (("mute", 60.0),), "the bus was late again this morning", 0.9),
                    Guess("hi", (("वापस जाओ", 50.0),), "बस लेट हो गई", 0.3)])
    assert not heard.understood or heard.sure <= 0
    assert heard.text == "the bus was late again this morning"
    assert choose([]) is None


# Phrases -------------------------------------------------------------------------------------------------------


def test_respelled_words_come_back():
    assert as_written("open note pad and why fi settings") == "open notepad and wifi settings"
    assert as_written("नोटपैड खोलो") == "नोटपैड खोलो"


@pytest.mark.parametrize("language", ["en", "hi", "gu"])
def test_every_language_has_phrases_that_the_rules_understand(language):
    from ishara.language import quick
    from ishara.language.parser import parse

    phrases = sorted(set(usual(language)))
    assert len(phrases) > 2000
    sample = random.Random(1).sample(phrases, 150)
    good = [p for p in sample if parse(as_written(p), language).clauses or quick._is(p, frozenset().union(quick._YES, quick._NO, quick._STOP, quick._NEXT, quick._CONTINUE))
            or without_wake_word(p) is not None or len(p.split()) <= 2]
    assert len(good) > 130


def test_names_on_the_screen_are_expected_if_the_model_knows_the_words():
    known = {"save", "details", "note", "pad"}
    phrases = expected("en", ["Save details", "Zxqv", "Notepad", "સાચવો"], lambda word: word in known)
    assert "click save details" in phrases and "note pad" in phrases
    assert not any("zxqv" in p or "સાચવો" in p for p in phrases)


def test_speakable_text_has_no_odd_signs():
    assert speakable("Opened “https://www.example.com/a/b?c=1” *now*") == "Opened example.com now"


# Online services, imitated -----------------------------------------------------------------------------------------


@pytest.fixture
def service():
    """A pretend service. Remembers what it was sent and gives a fixed answer."""
    seen = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            seen.update(path=self.path, headers={k.lower(): v for k, v in self.headers.items()}, body=self.rfile.read(int(self.headers["Content-Length"])))
            answer = json.dumps(seen["answer"]).encode()
            self.send_response(seen.get("status", 200))
            self.end_headers()
            self.wfile.write(answer)

        def log_message(self, *_):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    seen["address"] = f"http://127.0.0.1:{server.server_port}"
    yield seen
    server.shutdown()


@pytest.mark.parametrize("name, answer, path, header", [
    ("gemini", {"steps": [{"content": [{"type": "text", "text": "નોટપેડ ખોલો"}]}]}, "/interactions", "x-goog-api-key"),
    ("openai", {"text": "નોટપેડ ખોલો"}, "/audio/transcriptions", "authorization"),
    ("groq", {"text": "નોટપેડ ખોલો"}, "/audio/transcriptions", "authorization"),
    ("sarvam", {"transcript": "નોટપેડ ખોલો", "language_code": "gu-IN"}, "/speech-to-text", "api-subscription-key"),
])
def test_each_service_gets_the_recording(service, name, answer, path, header):
    service["answer"] = answer
    recogniser = online.Online(name, "secret", ["en", "gu"], "gu", address=service["address"], names=lambda: ["Study mode"])
    recogniser.begin(["Study mode", "Chat with the bank"])
    recogniser.feed(loud())
    heard = recogniser.finish()
    assert (heard.text, heard.language, heard.understood) == ("નોટપેડ ખોલો", "gu", True)
    assert service["path"] == path and "secret" in service["headers"][header]
    assert b"RIFF" in service["body"] or b"UklGR" in service["body"], "a WAV file, plain or in base64"
    assert b"Study mode" in service["body"] and b"the bank" not in service["body"]


def test_talk_in_the_room_is_never_sent_out(service):
    """Only what follows the shortcut, a question or the word "computer" may leave this computer."""
    class Local(PretendRecogniser):
        said = "report me kya aaya"

        def finish(self, meant=True):
            return Heard(self.said, "hi", False, -0.4)

    service["answer"] = {"text": "something else"}
    recogniser = online.Online("openai", "secret", ["hi"], offline=Local(), address=service["address"])
    for said, meant, goes_out in (("report me kya aaya", False, False), ("computer kuch bhi", False, True), ("kuch bhi", True, True)):
        service.pop("path", None)
        Local.said = said
        recogniser.begin()
        recogniser.feed(loud())
        recogniser.finish(meant)
        assert ("path" in service) == goes_out, said


def test_a_clear_command_is_never_sent_out(service):
    class Local(PretendRecogniser):
        def finish(self, meant=True):
            return Heard("open notepad", "en", True, 1.4)

    service["answer"] = {"text": "should not be asked"}
    recogniser = online.Online("openai", "secret", ["en"], offline=Local(), address=service["address"])
    recogniser.begin()
    recogniser.feed(loud())
    assert recogniser.finish().text == "open notepad"
    assert "path" not in service


def test_a_failing_service_falls_back_and_says_why(service):
    service.update(answer={"error": {"message": "Invalid key", "code": "invalid_api_key"}}, status=401)
    problems = []
    recogniser = online.Online("groq", "wrong", ["hi"], on_problem=problems.append, address=service["address"])
    recogniser.begin()
    recogniser.feed(loud())
    assert recogniser.finish() is None
    assert problems[0].key == "ai_bad_key"


# Downloading ---------------------------------------------------------------------------------------------------------


@pytest.fixture
def shop(tmp_path, monkeypatch):
    """Serves a tiny made-up model from this computer."""
    monkeypatch.setenv("ISHARA_HOME", str(tmp_path / "home"))
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr("tiny/am/final.mdl", "model")
    data = archive.getvalue()

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *_):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(models.Model, "address", property(lambda self: f"http://127.0.0.1:{server.server_port}/tiny.zip"))
    yield hashlib.md5(data).hexdigest()
    server.shutdown()


def test_download_unpacks_and_reports_progress(shop, monkeypatch):
    monkeypatch.setitem(models.MODELS, "en", models.Model("tiny", 1, shop))
    parts = []
    assert not models.is_ready("en")
    models.download("en", parts.append)
    assert models.is_ready("en") and parts[-1] == 1.0 and parts == sorted(parts)
    assert [p.name for p in models.models_folder().iterdir()] == ["tiny"]


@pytest.mark.parametrize("can_go_on", [True, False])
def test_a_download_goes_on_where_it_broke_off(tmp_path, monkeypatch, can_go_on):
    monkeypatch.setenv("ISHARA_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(models, "_PAUSE", 0)
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr("tiny/am/final.mdl", "model" * 60_000)
    data, asked = archive.getvalue(), []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            begin = int((self.headers.get("Range") or "bytes=0-")[6:-1])
            asked.append(begin)
            begin = begin if can_go_on else 0
            self.send_response(206 if begin else 200)
            self.send_header("Content-Length", str(len(data) - begin))
            self.end_headers()
            self.wfile.write(data[begin:begin + 70_000] if len(asked) < 3 else data[begin:])  # twice the line breaks

        def log_message(self, *_):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(models.Model, "address", property(lambda self: f"http://127.0.0.1:{server.server_port}/tiny.zip"))
    monkeypatch.setitem(models.MODELS, "en", models.Model("tiny", 1, hashlib.md5(data).hexdigest()))
    models.download("en")
    server.shutdown()
    assert models.is_ready("en") and len(asked) == 3 and asked[0] == 0 < asked[1] <= asked[2]


def test_a_damaged_download_leaves_nothing_behind(shop, monkeypatch):
    monkeypatch.setitem(models.MODELS, "en", models.Model("tiny", 1, "0" * 32))
    with pytest.raises(OSError):
        models.download("en")
    assert not models.is_ready("en") and not list(models.models_folder().iterdir())
