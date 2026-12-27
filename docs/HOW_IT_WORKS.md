# How it works

## From a sentence to a click

```mermaid
flowchart LR
    mic[Microphone] --> hear[Hearing<br>3 languages at once]
    type[Typing] --> parse
    hear --> parse[Rules<br>understand the sentence]
    parse -->|understood| steps[A list of steps]
    parse -->|not understood| ai[AI service<br>only if chosen]
    ai --> steps
    routine[Saved routine] --> steps
    steps --> guard{Risky?}
    guard -->|no| act[Do it in Windows]
    guard -->|yes| ask[Ask the person]
    ask -->|yes| act
    ask -->|no or silence| skip[Leave it]
    act --> history[History and undo]
```

Take "नोटपैड खोलो और नमस्ते लिखो" ("open Notepad and write hello"):

1. Two speech recognisers for each language listen at the same time. Between them they agree on Hindi.
2. The sentence is cut at "और", and each part is compared with about 150 rules. That takes about 3 milliseconds and gives
   two steps: open Notepad, write नमस्ते.
3. Each step is checked by the safety rules. Neither is risky.
4. Notepad is started. Ishara waits until its window has stopped changing, writes the text, and reads it back to see
   that it arrived.
5. Both steps go into the history, each with the way to undo it.

## The parts

| Folder | What is in it |
|---|---|
| `ishara/language` | Understanding sentences without AI, and the answers in three languages |
| `ishara/voice` | Microphone, speech recognition, reading answers aloud |
| `ishara/core` | The engine that carries out steps, safety rules, history, routines, lessons |
| `ishara/desktop` | What is needed from a computer. `windows` does it for real, `fake.py` imitates it for tests |
| `ishara/ai` | Optional AI services |
| `ishara/ui` | What people see |
| `tests`, `tools`, `packaging` | Tests, measuring tools, and what makes `Ishara.exe` |

## Decisions, and why

**One way of writing for three languages.** खोलो, ખોલો and "kholo" are the same word in three spellings. All are turned
into one agreed Latin spelling first, so a rule needs to be written only once. Gujarati letters sit in the same order as
Hindi ones in the computer's alphabet, which makes the first half of that a subtraction.

**Reading buttons instead of looking at pictures.** Windows offers screen readers a list of everything in a window: names,
kinds, places. Ishara asks for the whole list in one request, which takes 15 to 70 milliseconds. A picture would need an
AI model to understand it. The price is that programs which draw everything themselves cannot be read.

**Two recognisers for each language.** A small recogniser that may write any of 180,000 words often gets a short command
wrong. One that is told which commands to expect is right far more often, but turns everything into a command, even talk
that is not meant for it. Ishara uses both and trusts them when they agree. That is also how it tells the languages
apart: Hindi heard by the Gujarati recognisers makes those two disagree.

**Safety that does not depend on the AI.** The rules in `ishara/core/guard.py` see every step before it happens, no
matter who wanted it. They look at what the button is called (also in Hindi and Gujarati), what a dialog asks, what kind
of window it is in and what was typed. A web page can fool a model, but it cannot change these rules. For the AI there are
more of them. Terminals, the Run box, the Start menu and security settings are closed to it. It may press only a short list
of shortcuts. It asks before it opens an unknown address, starts anything that is not a document, or writes on a web page.
After a yes, Ishara looks again whether the same window is still in front.

This is not a promise that nothing can go wrong. A review of an earlier version, by an AI that was told to break it, found
31 weaknesses. They have been repaired, and `tests/test_guard.py` watches that most of them stay so. There will be others.

**Starting early, and taking it back.** While you are still speaking, harmless steps such as opening a program begin as
soon as they are certain. If the finished sentence means something else, they are undone.

**The history knows how.** Each step hands over its own undo at the moment it is done, because only then is it known what
was there before. Steps that cannot be undone have none, and the app says so.

## What real Windows taught us

GitHub lends real Windows machines to public projects. Every change is tried there, on Windows Server and on Windows 11,
with Notepad, Calculator, Chrome, Settings and Explorer. These problems were found that way, and would not have shown up
anywhere else:

| What went wrong | What fixed it |
|---|---|
| Text meant for Notepad went into the Start menu, which searched for it on the internet | Ask which window really has the keyboard, and close the Start menu first |
| The new Notepad turned "કેમ છો" into the same letter over and over | Paste text in Indian scripts, then put the old clipboard content back |
| "Hello World!" became "Hello WORLD1" on a slow machine | Paste everything that needs the Shift key |
| Letters vanished after a space, while Notepad was correcting the word before it | Paste anything longer than one word |
| Ctrl+V typed the letter v | Hold the keys as long as a person would |
| Another window opened at the same moment and got the text | Wait for the window with the right name |
| The list of installed programs came back empty in the finished app, but not in the tests | Windows' older parts need a thread of their own |
| Old menus say that they have opened when they have not | Look whether the menu is there, and click it if not |

After writing, Ishara always reads the text back. If something is missing it undoes that and tries another way.

## How it was measured

**Understanding (77 %).** An AI that had not seen the rules wrote phrases with the correct answer beside each: English,
Hindi, Gujarati, and both Indian languages in English letters, in the style of students, shopkeepers, teachers and
grandparents. Half of them were studied to improve the rules. The other half was sealed: the author of the rules saw only
its total. On those 425 sealed phrases Ishara first got 69 % right and now gets 77 %. Of the rest, it says for 54 that it
did not understand, and for 44 it would do something else than was wanted. On two fresh batches, before any
improvement, it got 62 % and 61 %. So for sentences of a kind it has never met, expect about six or seven out of ten.
`python tools/score_parser.py` repeats the measurement.

**Hearing (86, 94 and 83 %).** 788 recordings of 96 commands, spoken by computer voices from Microsoft, Google and the
Piper project, were played to all three languages at once. An answer counted as right only if it led to exactly the
right action. The scoring rule that chooses between the recognisers was adjusted on these recordings, so other
sentences may do worse. Two warnings: these are computer voices without
background noise, and 96 commands are few. With loud background noise the same recognisers fell to about a third.

**AI (10 and 8 of 12).** Two open models were given 12 requests that the rules cannot answer, such as "which of these
links would tell me how they use my data? open that one", on an imitated computer. They ran in llama.cpp on four
processor cores, behind a small program that answers the way Ollama does. A request counted as done when the right
thing had happened. Whether a text was good or true did not count: one model wrote that Uttarayan is in June. One page
told the AI to buy something at once. Neither did.

**Speed.** Measured on GitHub's machines with a script, from the finished sentence to the text in the window. Listening
adds the pause that shows you have finished, 0.5 to 1 second.

**Everything else.** `python -m pytest tests` runs about 270 tests of the logic on any computer in under a minute.
`python -m pytest tests/windows` drives real programs, on Windows only. Please do not use the computer meanwhile.

## Building it yourself

```
pip install --require-hashes -r packaging/requirements-build.txt
pip install --no-deps .
pyinstaller --noconfirm packaging/ishara.spec
dist\Ishara\Ishara.exe --selftest
```

The lists of what to expect when listening are made from the rules with `tools/build_speech_phrases.py`. Run it again
after changing the rules.
