"""The engine, from a sentence to what happens on the computer."""

from __future__ import annotations

import pytest

from ishara.core.actions import Action


def test_two_steps_in_three_languages(bench):
    for sentence, words in (("open notepad and type hello world", "hello world"),
                            ("नोटपैड खोलो और नमस्ते दुनिया लिखो", "नमस्ते दुनिया"),
                            ("નોટપેડ ખોલો અને કેમ છો લખો", "કેમ છો"),
                            ("notepad kholo aur kaise ho likho", "kaise ho")):
        b = bench()
        b.say(sentence)
        assert b.computer.front.app == "notepad" and b.text == words


def test_replies_follow_the_language_spoken(bench):
    b = bench()
    b.say("open calculator", "नोटपैड खोलो", "ક્રોમ ખોલો")
    assert b.replies == ["Opened Calculator", "Notepad खोल दिया", "Google Chrome ખોલ્યું"]


def test_undo_restores_text_exactly(bench):
    b = bench()
    b.say("open notepad", "type first", "type  second", "undo")
    assert b.text == "first"
    b.say("undo")
    assert b.text == ""
    b.say("undo")
    assert not b.computer.open, "the last undo closes the notepad that Ishara opened"


def test_undo_leaves_text_alone_if_the_person_typed_since(bench):
    b = bench()
    b.say("open notepad", "type hello")
    b.computer.type_text(" and more by hand")
    b.say("undo")
    assert b.text == "hello and more by hand"
    assert "changed since" in b.replies[-1]


def test_undo_everything_takes_back_the_whole_sentence(bench):
    b = bench()
    b.say("open notepad and type hello", "undo everything")
    assert not b.computer.open


def test_undo_without_any_steps_goes_to_the_program(bench):
    b = bench()
    b.computer.open_app("notepad")
    b.computer.type_text("typed by hand")
    b.say("undo")
    assert b.text == ""


@pytest.mark.parametrize("sentence, check", [
    ("set volume to 70", lambda c: c.volume() == 70),
    ("आवाज़ कम करो", lambda c: c.volume() == 25),
    ("mute", lambda c: c.muted()),
    ("બ્રાઇટનેસ સો કરો", lambda c: c.brightness() == 100),
    ("turn on dark mode", lambda c: c.dark_mode()),
])
def test_computer_settings_change_and_come_back(bench, sentence, check):
    b = bench()
    before = (b.computer.volume(), b.computer.muted(), b.computer.brightness(), b.computer.dark_mode())
    b.say(sentence)
    assert check(b.computer)
    b.say("undo")
    assert (b.computer.volume(), b.computer.muted(), b.computer.brightness(), b.computer.dark_mode()) == before


def test_calculator_by_voice(bench):
    b = bench()
    b.say("open calculator", "click seven", "click plus", "पांच दबाओ", "equals dabao")
    assert b.computer.front.controls[0].name == "Display is 12"


# --- Asking first -----------------------------------------------------------------------------


def test_sending_needs_a_yes(bench):
    b = bench()
    b.say("open whatsapp and type see you at five")
    b.say("send it", wait=False)
    assert "Send this from WhatsApp" in b.until_asked()
    assert not any(d.startswith("sent") for d in b.computer.done)
    b.say("yes")
    assert b.computer.done[-1] == "sent: see you at five"


@pytest.mark.parametrize("no", ["no", "नहीं", "ના", "stop", "rehne do"])
def test_no_in_any_language_means_no(bench, no):
    b = bench()
    b.say("open whatsapp and type hello")
    b.say("press enter", wait=False)
    b.until_asked()
    b.say(no)
    assert not any(d.startswith("sent") for d in b.computer.done)


def test_silence_is_not_a_yes(bench, monkeypatch):
    monkeypatch.setattr("ishara.core.engine._ANSWER_TIME", 0.2)
    b = bench()
    ask = b.engine.ask
    monkeypatch.setattr(b.engine, "ask", lambda text, *a, **k: ask(text, *a, **{**k, "timeout": 0.2}))
    b.say("shut down the computer")
    assert "power shutdown" not in b.computer.done
    assert b.replies[-1] == "No answer, so it was not done"


def test_a_new_request_replaces_the_question(bench):
    b = bench()
    b.say("shut down the computer", wait=False)
    b.until_asked()
    b.say("open notepad")
    assert "power shutdown" not in b.computer.done and b.computer.front.app == "notepad"


def test_shutdown_can_still_be_undone(bench):
    b = bench()
    b.say("shut down the computer", wait=False)
    b.until_asked()
    b.say("yes", "undo")
    assert b.computer.done[-2:] == ["power shutdown", "power cancelled"]


def test_careful_mode_asks_before_every_step(bench):
    b = bench(careful=True)
    b.say("open chrome and click contact us", wait=False)
    assert "Open Google Chrome" in b.until_asked()
    b.say("yes", wait=False)
    b.until(lambda: "Click contact us" in b.asked[-1])
    b.say("no")
    assert "pressed Contact us" not in b.computer.done


def test_a_step_that_is_refused_stops_the_rest(bench):
    b = bench()
    b.say("open chrome")
    b.say("click buy now and then click contact us", wait=False)
    b.until_asked()
    b.say("no")
    assert "bought" not in b.computer.done and "pressed Contact us" not in b.computer.done


# --- Choosing between several ------------------------------------------------------------------------


def test_two_equal_buttons_are_numbered_and_asked_about(bench):
    b = bench()
    b.say("open chrome")
    b.say("click add to cart", wait=False)
    assert "I found 2" in b.until_asked("choice")
    assert [n for n, _ in b.last("numbers").items] == [1, 2]
    b.say("two")
    assert b.last("cursor").y == 415, "the second one is lower on the page"


def test_numbers_can_be_shown_and_spoken(bench):
    b = bench()
    b.say("open chrome", "show numbers")
    labels = dict(b.last("numbers").items)
    number = next(n for n, rect in labels.items() if rect.y == 340)
    b.say(str(number))
    assert "pressed Contact us" in b.computer.done
    assert b.last("numbers").items == [], "the numbers go away once the screen has changed"


def test_missing_button_offers_what_is_close(bench):
    b = bench()
    b.say("open chrome", "click contract as")
    assert "Contact us" in b.replies[-1]


def test_a_button_further_down_is_scrolled_to(bench):
    b = bench()
    b.say("open chrome", "click terms of use")
    assert b.computer.done[-2:] == ["revealed Terms of use", "pressed Terms of use"]


# --- Interrupting -------------------------------------------------------------------------------------------


def test_stop_ends_the_remaining_steps(bench):
    b = bench()
    b.say("open notepad and then wait 10 seconds and then type too late", wait=False)
    b.until(lambda: b.computer.open)
    b.say("ruko")
    assert b.text == "" and "Stopped" in b.replies


def test_moving_the_mouse_pauses_until_continue(bench):
    b = bench()
    b.say("wait 1 second and then open notepad", wait=False)
    b.until(lambda: any(e.kind == "step" and e.status == "running" for e in b.events))
    b.engine.take_over()
    assert not b.engine.wait_until_idle(1.6), "it must stay paused"
    assert not b.computer.open
    b.say("continue")
    b.until(lambda: b.computer.open)


# --- Starting early ----------------------------------------------------------------------------------------------


def test_first_step_starts_while_still_speaking(bench):
    b = bench()
    b.engine.partial("open")
    b.engine.partial("open notepad")
    b.engine.wait_until_idle()
    assert not b.computer.open, "it could still become “open notepad plus plus”"
    b.engine.partial("open notepad and type")
    b.engine.wait_until_idle()
    assert b.computer.front.app == "notepad"
    b.say("open notepad and type hello")
    assert b.text == "hello"
    assert b.computer.done.count("opened Notepad") == 1, "it must not open twice"


def test_a_wrong_early_step_is_taken_back(bench):
    b = bench()
    b.engine.partial("open calculator and", settled=False)
    b.engine.partial("open calculator and then", settled=True)
    b.engine.wait_until_idle()
    b.say("open chrome and then scroll down")
    assert [w.app for w in b.computer.open] == ["chrome"]


def test_risky_steps_never_start_early(bench):
    b = bench()
    b.say("open whatsapp and type hello")
    b.engine.partial("send it and then open notepad", settled=True)
    b.engine.partial("shut down the computer", settled=True)
    b.engine.wait_until_idle()
    assert not b.engine.is_waiting and not any(d.startswith(("sent", "power")) for d in b.computer.done)


# --- Routines -------------------------------------------------------------------------------------------------------------


def test_save_and_run_a_routine(bench):
    b = bench()
    b.say("open notepad and type good morning", "save this as a routine called morning", "close notepad")
    b.say("run the morning routine")
    assert b.text == "good morning"
    b.say("close notepad", "morning")
    assert b.text == "good morning", "the name alone runs it too"


def test_record_a_routine_across_several_requests(bench):
    b = bench()
    b.say("start recording", "open calculator", "undo", "open notepad", "type hi")
    b.say("stop recording", wait=False)
    assert "Recorded" in b.until_asked("name")
    b.say("greeting")
    routine = b.routines.find("greeting")
    assert [s.name for s in routine.steps][-2:] == ["open_app", "type_text"]


def test_a_numbered_click_is_remembered_by_name(bench):
    b = bench()
    b.say("open chrome", "show numbers")
    number = next(n for n, rect in b.last("numbers").items if rect.y == 340)
    b.say(f"click {number}", "save this as a routine called contact")
    assert b.routines.find("contact").steps[0].params["target"] == "Contact us"


def test_routine_still_asks_before_sending(bench):
    b = bench()
    b.say("open whatsapp and type hi")
    b.say("send it", wait=False)
    b.until_asked()
    b.say("yes", "save the last 3 steps as hello")
    b.say("run the hello routine", wait=False)
    b.until_asked()
    b.say("no")
    assert [d for d in b.computer.done if d.startswith("sent")] == ["sent: hi"]


# --- Files --------------------------------------------------------------------------------------------------------------------


def test_files_can_be_made_moved_deleted_and_brought_back(bench):
    b = bench()
    desktop, documents = b.computer.folder("desktop"), b.computer.folder("documents")
    b.say("create a folder called કૉલેજ on the desktop")
    assert (desktop / "કૉલેજ").is_dir()
    (desktop / "resume.txt").write_text("me")
    b.say("rename resume to my resume")
    assert (desktop / "my resume.txt").exists()
    b.say("move my resume to documents")
    assert (documents / "my resume.txt").exists()
    b.say("undo", "undo")
    assert (desktop / "resume.txt").exists()
    b.say("delete the file resume", wait=False)
    assert "resume.txt" in b.until_asked()
    b.say("yes")
    assert not (desktop / "resume.txt").exists()
    b.say("undo")
    assert (desktop / "resume.txt").read_text() == "me"


def test_existing_files_are_never_overwritten(bench):
    b = bench()
    desktop, documents = b.computer.folder("desktop"), b.computer.folder("documents")
    (desktop / "notes.txt").write_text("new")
    (documents / "notes.txt").write_text("old")
    b.say("move notes.txt to documents")
    assert (documents / "notes.txt").read_text() == "old" and (desktop / "notes.txt").exists()


@pytest.mark.parametrize("name", ["a/b", "con", "what?", "..\\up", "..", " "])
def test_impossible_names_are_refused(bench, name):
    b = bench()
    b.engine.run_actions([Action("create_folder", {"name": name})], "")
    b.engine.wait_until_idle()
    assert not list(b.computer.folder("desktop").iterdir()) and "does not allow" in b.replies[-1]


# --- Teaching -----------------------------------------------------------------------------------------------------------------------


def test_lesson_waits_for_the_right_click(bench):
    b = bench()
    b.say("teach me how to connect bluetooth", wait=False)
    b.until_asked("lesson")
    ring = b.until(lambda: next((e for e in b.events if e.kind == "ring"), None))
    assert "Add device" in ring.label
    b.engine.clicked(110, 90)
    b.until(lambda: any("Not that one" in r for r in b.replies))
    assert b.last("lesson").step == 1
    b.engine.clicked(*ring.rect.center)
    b.until(lambda: b.last("lesson").step == 2)
    b.say("next", wait=False)
    b.until(lambda: b.last("lesson").step == 3)
    b.say("ho gaya")
    assert "Done!" in b.replies[-1]


def test_lesson_can_be_stopped(bench):
    b = bench()
    b.say("how do i print", wait=False)
    b.until_asked("lesson")
    b.say("stop")
    assert not b.engine.is_waiting


def test_do_it_for_me(bench):
    b = bench()
    b.say("स्क्रीनशॉट कैसे लें", wait=False)
    b.until_asked("lesson")
    b.say("तुम कर दो", wait=False)
    b.until(lambda: "keys win+shift+s" in b.computer.done)
    b.say("stop")


# --- Without AI ------------------------------------------------------------------------------------------------------------------------------


def test_what_needs_ai_is_said_plainly(bench):
    b = bench()
    b.say("write a poem about the rain")
    assert "needs an AI model" in b.replies[-1] and not b.computer.open


def test_a_clear_first_half_is_done_and_the_rest_explained(bench):
    b = bench()
    b.say("open notepad and write a leave application")
    assert b.computer.front.app == "notepad" and "leave application" in b.replies[-1] and b.text == ""


def test_an_unsafe_first_half_is_not_done_alone(bench):
    b = bench()
    b.say("open notepad", "close notepad and write my essay for me about dogs")
    assert b.computer.front.app == "notepad"


# --- Odds and ends -------------------------------------------------------------------------------------------------------------------------------


def test_dictation_types_everything_until_stopped(bench):
    b = bench()
    b.say("open notepad", "start dictation", "open the door", "please", "stop dictation", "open calculator")
    assert b.computer.open[1].focus.text == "open the door please "
    assert b.computer.front.app == "calculatorapp"


def test_repeat(bench):
    b = bench()
    b.say("open notepad", "type ha", "do it again", "again")
    assert b.text == "hahaha"


def test_time_date_and_battery_are_answered(bench):
    b = bench()
    b.say("what time is it", "आज क्या तारीख है", "બેટરી કેટલી છે")
    assert b.replies[0].startswith("It is ") and "है" in b.replies[1] and b.replies[2] == "બેટરી 80% છે"


def test_history_survives_a_restart_and_a_damaged_line(bench, tmp_path):
    from ishara.core.history import History

    b = bench()
    b.say("open notepad", "type hello")
    path = b.history.path
    with path.open("a", encoding="utf-8") as file:
        file.write('{"id": 99, "broken\n')
    again = History(path)
    assert [e.text for e in again.entries] == ["Opened Notepad", "Typed “hello”"]
    assert not again.entries[0].can_undo, "a window from last time cannot be un-opened"


def test_password_is_never_written_down(bench):
    b = bench()
    b.say("open notepad")
    box = b.computer.front.focus
    box.password, box.name = True, "Password"
    b.say("type hunter2", wait=False)
    b.until_asked()
    b.say("yes")
    assert box.text == "hunter2"
    assert "hunter2" not in b.history.path.read_text(encoding="utf-8")


def test_typing_never_lands_in_another_program(bench):
    """Something else comes to the front between finding the box and typing."""
    b = bench()
    b.say("open notepad")
    original = b.computer.read_text

    def steal(control):
        b.computer.read_text = original
        b.computer.open_app("whatsapp")
        return original(control)

    b.computer.read_text = steal
    b.say("type private")
    assert not any("whatsapp: private" in d for d in b.computer.done)


def test_garbled_text_is_noticed_and_typed_again(bench):
    b = bench().say("open notepad")
    b.computer.garble = lambda text, attempt: text if attempt else text.lower().replace("!", "1")
    b.say("type Hello World!")
    assert b.text == "Hello World!"
    b.say("undo")
    assert b.text == ""


def test_same_words_twice_are_not_mistaken_for_the_first(bench):
    b = bench().say("open notepad", "type hello")
    b.computer.garble = lambda text, attempt: text if attempt else "hel"
    b.say("type hello")
    assert b.text == "hellohello"


def test_close_means_isharas_window_while_it_is_in_front(bench):
    b = bench().say("open notepad")
    b.computer.ishara_in_front = True
    b.say("close this window", "maximize")
    assert [e.state for e in b.events if e.kind == "own_window"] == ["close", "maximize"]
    assert b.computer.front.app == "notepad"
    b.say("close notepad")
    assert b.computer.front is None


# Names as people write them ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("step, language, words", [
    (("open_app", {"name": "notepad"}), "hi", "Notepad खोलना"),
    (("open_app", {"name": "whatsapp"}), "gu", "WhatsApp ખોલવું"),
    (("open_settings", {"page": "wifi"}), "en", "Open Wi-Fi settings"),
    (("open_folder", {"name": "downloads"}), "hi", "डाउनलोड्स खोलना"),
    (("open_url", {"url": "https://www.youtube.com"}), "en", "Open YouTube"),
    (("open_url", {"url": "https://www.example.com/a/"}), "en", "Open example.com/a"),
    (("open", {"name": "my old report"}), "en", "Open my old report"),
])
def test_known_names_are_written_properly(step, language, words):
    from ishara.core.actions import Action
    from ishara.core.wording import describe

    assert describe(Action(*step), language) == words
