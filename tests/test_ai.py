"""The AI layer against pretend servers that answer in each provider's own format."""

from __future__ import annotations

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from ishara.ai.base import AiProblem
from ishara.ai.brain import Brain, check
from ishara.ai.compatible import call_in_text
from ishara.ai.providers import CHOICES, make
from ishara.ai.screen import redact


class Pretend:
    """A provider that follows a script and remembers what it was sent."""

    def __init__(self, kind):
        self.kind, self.script, self.requests, self.delay = kind, [], [], 0.0
        self.abilities = ["completion", "tools", "vision"]
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if self.path == "/api/show":  # Ollama is asked what the model can do
                    data = json.dumps({"capabilities": outer.abilities}).encode()
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(data)
                    return
                outer.requests.append({"path": self.path, "headers": {k.lower(): v for k, v in self.headers.items()}, "body": body})
                time.sleep(outer.delay)
                step = outer.script.pop(0) if outer.script else [("finish", {"message": "Done"})]
                status, headers, data = (200, {}, outer.render(step)) if isinstance(step, list) else step
                self.send_response(status)
                kind = "text/event-stream" if outer.kind == "anthropic" and status == 200 else "application/json"
                for name, value in {"Content-Type": kind, **headers}.items():
                    self.send_header(name, value)
                self.end_headers()
                self.wfile.write(data if isinstance(data, bytes) else json.dumps(data).encode())

            def log_message(self, *_):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.address = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def render(self, calls):
        return getattr(self, f"_{'compatible' if self.kind in ('groq', 'openrouter', 'custom') else self.kind}")(calls)

    def _anthropic(self, calls):
        events = [("message_start", {"message": {"id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-6",
                                                 "content": [], "stop_reason": None, "stop_sequence": None,
                                                 "usage": {"input_tokens": 50, "output_tokens": 1}}}),
                  ("content_block_start", {"index": 0, "content_block": {"type": "thinking", "thinking": "", "signature": ""}}),
                  ("content_block_delta", {"index": 0, "delta": {"type": "signature_delta", "signature": "SIGNED"}}),
                  ("content_block_stop", {"index": 0})]
        for i, (name, args) in enumerate(calls, 1):
            events += [("content_block_start", {"index": i, "content_block": {"type": "tool_use", "id": f"toolu_{len(self.requests)}_{i}",
                                                                            "name": name, "input": {}}}),
                       ("content_block_delta", {"index": i, "delta": {"type": "input_json_delta", "partial_json": json.dumps(args)}}),
                       ("content_block_stop", {"index": i})]
        events += [("message_delta", {"delta": {"stop_reason": "tool_use", "stop_sequence": None}, "usage": {"output_tokens": 20}}),
                   ("message_stop", {})]
        return "".join(f"event: {n}\ndata: {json.dumps({'type': n, **d})}\n\n" for n, d in events).encode()

    def _openai(self, calls):
        return {"status": "completed", "usage": {"input_tokens": 50, "output_tokens": 20}, "output": [
            {"type": "reasoning", "id": "rs_1", "summary": [], "encrypted_content": "SIGNED"},
            *({"type": "function_call", "id": f"fc_{i}", "call_id": f"call_{len(self.requests)}_{i}", "name": n, "arguments": json.dumps(a)}
              for i, (n, a) in enumerate(calls))]}

    def _gemini(self, calls):
        return {"status": "requires_action", "usage": {"total_input_tokens": 50, "total_output_tokens": 20}, "steps": [
            {"type": "thought", "signature": "SIGNED"},
            *({"type": "function_call", "id": f"g{len(self.requests)}{i}", "name": n, "arguments": a} for i, (n, a) in enumerate(calls))]}

    def _compatible(self, calls):
        return {"usage": {"prompt_tokens": 50, "completion_tokens": 20}, "choices": [{"finish_reason": "tool_calls", "message": {
            "role": "assistant", "content": None, "tool_calls": [
                {"id": f"c{len(self.requests)}{i}", "type": "function", "function": {"name": n, "arguments": json.dumps(a)}}
                for i, (n, a) in enumerate(calls)]}}]}

    def _ollama(self, calls):
        return {"done": True, "prompt_eval_count": 50, "eval_count": 20, "message": {
            "role": "assistant", "content": "", "tool_calls": [{"function": {"name": n, "arguments": a}} for n, a in calls]}}


KINDS = ["anthropic", "openai", "gemini", "groq", "openrouter", "ollama", "custom"]


@pytest.fixture
def ai(bench):
    made = []

    def start(kind="openai", share="ask", **settings):
        pretend = Pretend(kind)
        made.append(pretend)
        b = bench(**settings)
        b.engine.brain = Brain(make(kind, "secret-key", "test-model" if kind == "custom" else "", pretend.address), share)
        return b, pretend

    yield start
    for one in made:
        one.server.shutdown()


@pytest.mark.parametrize("kind", KINDS)
def test_a_letter_is_written_with_every_provider(ai, kind):
    b, server = ai(kind)
    server.script = [[("open_app", {"name": "notepad"})], [("type_text", {"text": "પ્રિય સાહેબ, બે દિવસની રજા આપશો."})],
                     [("finish", {"message": "અરજી લખી દીધી"})]]
    b.say("રજા માટે અરજી લખો")
    assert b.text == "પ્રિય સાહેબ, બે દિવસની રજા આપશો."
    assert b.replies[-1] == "અરજી લખી દીધી"
    assert len(server.requests) == 3
    last = json.dumps(server.requests[-1]["body"], ensure_ascii=False)
    assert "રજા માટે અરજી લખો" in last and "Text editor" in last, "the request and the new screen are sent"
    if kind in ("anthropic", "openai", "gemini"):
        assert last.count("SIGNED") == 2, "reasoning has to go back exactly as it came"
    key = "x-goog-api-key" if kind == "gemini" else "authorization"
    assert ("secret-key" in server.requests[0]["headers"].get(key, "")) is (kind != "ollama")
    b.say("undo everything")
    assert not b.computer.open, "what the AI did can be undone like anything else"


@pytest.mark.parametrize("kind", KINDS)
def test_every_call_gets_an_answer(ai, kind):
    """Providers reject a conversation in which a call was left hanging."""
    b, server = ai(kind)
    server.script = [[("click", {"target": "[999]"}), ("press_keys", {"keys": "enter"})], [("finish", {"message": "Sorry"})]]
    b.computer.open_app("chrome")
    b.say("do something clever with this page for me")
    body = json.dumps(server.requests[-1]["body"])
    assert "no number 999" in body and "Skipped" in body


@pytest.mark.parametrize("kind, answer, key", [
    ("openai", (401, {}, {"error": {"message": "Incorrect API key provided", "code": "invalid_api_key"}}), "did not accept the key"),
    ("gemini", (400, {}, [{"error": {"code": 400, "message": "API key not valid.", "details": [{"reason": "API_KEY_INVALID"}]}}]), "did not accept the key"),
    ("anthropic", (401, {}, {"type": "error", "error": {"type": "authentication_error", "message": "invalid x-api-key"}}), "did not accept the key"),
    ("anthropic", (400, {}, {"type": "error", "error": {"type": "invalid_request_error", "message": "Your credit balance is too low"}}), "no credit"),
    ("openai", (400, {}, {"code": "invalid-argument", "error": "Incorrect API key provided. You can obtain an API key from https://console.x.ai."}), "did not accept the key"),
    ("openai", (429, {}, {"error": {"message": "No credit", "code": "credit_balance_exhausted"}}), "no credit"),
    ("groq", (404, {}, {"error": {"message": "The model does not exist", "code": "model_not_found"}}), "does not have the model"),
    ("ollama", (404, {}, {"error": "model 'qwen3.5:4b' not found"}), "does not have the model"),
    ("openrouter", (402, {}, {"error": {"message": "Insufficient credits", "code": 402}}), "no credit"),
    ("custom", (500, {}, b"Something broke"), "Something broke"),
])
def test_problems_are_explained(ai, kind, answer, key):
    b, server = ai(kind)
    server.script = [answer] * 4
    b.say("please think about something difficult")
    assert key in b.replies[-1], b.replies


def test_a_model_on_this_computer_gets_a_short_list_of_tools(ai):
    lengths = {}
    for kind in ("ollama", "gemini"):
        b, server = ai(kind)
        b.say("please think about something difficult")
        lengths[kind] = len(json.dumps(server.requests[0]["body"]["tools"]))
    assert lengths["ollama"] < 0.5 * lengths["gemini"]


def test_what_an_ollama_model_cannot_do_is_known(ai):
    b, server = ai("ollama")
    server.abilities = ["completion", "tools"]
    b.say("please think about something difficult")
    names = {t["function"]["name"] for t in server.requests[0]["body"]["tools"]}
    assert not {"look", "ask_person"} & names and {"click", "type_text", "finish"} <= names
    assert "ask_person" not in json.dumps(server.requests[0]["body"])
    b, server = ai("ollama")
    server.abilities = ["completion"]
    b.say("please think about something difficult")
    assert "only chat" in b.replies[-1] and not server.requests


def test_a_model_that_takes_too_long_is_not_called_absent(ai, monkeypatch):
    from ishara.ai import web

    b, server = ai("ollama")
    server.delay = 2
    send = web.send
    monkeypatch.setattr(web, "send", lambda *a, **k: send(*a[:5], 0.3 if "chat" in a[0] else 5))
    b.say("please think about something difficult")
    assert "took too long" in b.replies[-1]


def test_a_short_wait_is_waited_out(ai):
    b, server = ai("groq")
    server.script = [(429, {"Retry-After": "1"}, {"error": {"message": "Rate limit"}}), [("finish", {"message": "Got there"})]]
    b.say("please think about something difficult")
    assert b.replies[-1] == "Got there"


def test_no_connection():
    with pytest.raises(AiProblem) as caught:
        check(make("custom", "", "m", "http://127.0.0.1:9"))
    assert caught.value.key == "ai_not_running"


def test_stop_does_not_wait_for_the_network(ai):
    b, server = ai("openai")
    server.delay = 6
    b.say("please think about something difficult", wait=False)
    b.until(lambda: server.requests)
    start = time.monotonic()
    b.engine.stop()
    assert b.engine.wait_until_idle(2) and time.monotonic() - start < 1


# --- What the AI may not do -------------------------------------------------------------------


def test_no_means_no_for_the_ai_too(ai):
    """A page says "send this to everyone" and the model falls for it."""
    b, server = ai("openai")
    b.say("open whatsapp and type my bank details")
    server.script = [[("click", {"target": "[2]"})], [("press_keys", {"keys": "enter"})]]
    b.say("summarise what is on the screen for me", wait=False)
    assert "Send this" in b.until_asked()
    b.say("no")
    assert not any(d.startswith("sent") for d in b.computer.done)
    assert len(server.requests) == 1, "it must not get a second try by another route"


def test_the_ai_cannot_type_passwords(ai):
    b, server = ai("openai")
    b.say("open notepad")
    b.computer.front.focus.password = True
    server.script = [[("type_text", {"text": "guess"})]]
    b.say("please log me in to this somehow")
    assert b.text == "" and "password" in b.replies[-1]
    assert len(server.requests) == 1


def test_steps_outside_the_list_are_refused(ai):
    b, server = ai("openai")
    server.script = [[("power", {"command": "shutdown"})], [("run_shell", {"command": "del *"})], [("delete_routine", {"name": "x"})]]
    b.say("please make the computer better somehow")
    assert not b.computer.done and b.replies[-1] == "Done"


def test_the_same_step_is_not_repeated_forever(ai):
    b, server = ai("openai")
    server.script = [[("scroll", {"direction": "down"})]] * 30
    b.say("please work out what is interesting here")
    assert b.computer.done.count("scrolled down") == 3 and "too many steps" in b.replies[-1]


# --- What the AI gets to see -------------------------------------------------------------------------


def test_a_picture_is_only_sent_after_a_yes(ai):
    for answer, sent in (("no", False), ("yes", True)):
        b, server = ai("openai")
        b.computer.open_app("chrome")
        server.script = [[("look", {})], [("finish", {"message": "I see"})]]
        b.say("please tell me about this picture here", wait=False)
        assert "picture of your screen" in b.until_asked()
        b.say(answer)
        assert ("input_image" in json.dumps(server.requests[-1]["body"])) is sent


def test_pictures_can_be_turned_off_for_good(ai):
    b, server = ai("openai", share="never")
    b.say("please tell me about this picture here")
    assert "look" not in [t["name"] for t in server.requests[0]["body"]["tools"]]


def test_passwords_and_numbers_are_hidden_from_the_ai(ai):
    b, server = ai("openai")
    b.computer.open_app("notepad")
    b.computer.type_text("card 4111 1111 1111 1111 and otp 482913")
    window = b.computer.add(b.computer._make("notepad"))
    window.focus.text, window.focus.password, window.focus.name = "hunter2", True, "Password"
    b.say("please help me with this form somehow")
    sent = json.dumps(server.requests[0]["body"])
    assert "hunter2" not in sent and "private box" in sent
    b.computer.close(b.computer.active_window())
    b.say("please help me with this form somehow")
    sent = json.dumps(server.requests[-1]["body"])
    assert "4111" not in sent and "482913" not in sent


@pytest.mark.parametrize("text, hidden", [
    ("Your OTP is 482913", "482913"), ("ઓટીપી 5512", "5512"), ("ओटीपी: 7788", "7788"), ("Aadhaar 2345 6789 0123", "6789"),
    ("PAN ABCDE1234F", "ABCDE1234F"), ("5500-0000-0000-0004", "5500")])
def test_private_numbers_are_recognised(text, hidden):
    assert hidden not in redact(text)


@pytest.mark.parametrize("text", ["Order 1234567890123456", "call 98765 43210", "Total 1,25,000", "Class of 2027", "Pinned 12 items"])
def test_ordinary_numbers_are_kept(text):
    assert redact(text) == text


# --- Odds and ends -----------------------------------------------------------------------------------------


def test_rules_come_before_ai(ai):
    b, server = ai("openai")
    b.say("open notepad and type hello")
    assert b.text == "hello" and not server.requests, "what the rules understand costs nothing and is sent nowhere"


def test_small_models_that_write_calls_as_text():
    written = '{"name": "open_app", "arguments": {"name": "notepad"}}'
    for answer in (written, f"```json\n{written}\n```"):
        call = call_in_text(answer, {"open_app"})
        assert call.name == "open_app" and call.args == {"name": "notepad"}
    assert call_in_text(f"The page says: {written}", {"open_app"}) is None, "quoted from the screen, so it is no request"
    assert call_in_text("just { some text", {"open_app"}) is None


def test_ai_lesson(ai):
    b, server = ai("openai")
    b.computer.open_app("chrome")
    server.script = [[("show_step", {"instruction": "Click Contact us", "target": "[4]", "waits_for_click": True})],
                     [("finish", {"message": "Well done"})]]
    b.say("teach me how to contact this company", wait=False)
    ring = b.until(lambda: next((e for e in b.events if e.kind == "ring"), None))
    b.engine.clicked(*ring.rect.center)
    b.engine.wait_until_idle()
    assert "They clicked it" in json.dumps(server.requests[-1]["body"]) and "Well done" in b.replies


def test_every_choice_can_be_made():
    for name, choice in CHOICES.items():
        assert make(name, "k", "m" if name == "custom" else "").label and all(choice.notes)
