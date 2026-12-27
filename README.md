# Ishara · इशारा · ઇશારો

**Tell your Windows PC what to do, in English, Hindi or Gujarati.** Speak or type, and Ishara opens
programs, clicks, writes and searches for you. It can also teach you to do it yourself, and it can take
back what it did.

![Someone asks in Hindi for Notepad and a greeting. Ishara opens it and writes the words](docs/images/hindi.gif)

The name means a hint or a gesture in Hindi and Gujarati. Everyday commands work without the internet,
without an account and without an AI key.

## What you can say

| | English | हिन्दी | ગુજરાતી |
|---|---|---|---|
| Open and write | open notepad and type hello | नोटपैड खोलो और नमस्ते लिखो | નોટપેડ ખોલો અને કેમ છો લખો |
| Search | search for lofi music on youtube | यूट्यूब पर भजन चलाओ | ગૂગલ પર હવામાન શોધો |
| Click | click save | सेव बटन दबाओ | સેવ બટન દબાવો |
| Windows | put word on the left and chrome on the right | विंडो छोटी करो | આ વિન્ડો બંધ કરો |
| Sound and screen | set brightness to 70 | आवाज़ थोड़ी बढ़ाओ | અવાજ બંધ કરો |
| Learn | how do i change the wallpaper | स्क्रीनशॉट कैसे लें | ફોલ્ડર કેવી રીતે બનાવવું |
| Take back | undo everything | वापस करो | પાછું કરો |
| Remember | save this as a routine called morning | इसे सुबह नाम से याद रखो | સવાર રૂટિન ચલાવો |
| Remind | remind me in 10 minutes to call mummy | दस मिनट बाद दवाई लेना याद दिलाना | પાંચ મિનિટનું ટાઇમર મૂકો |
| Message | send good morning to papa on whatsapp | मम्मी को व्हाट्सएप पर नमस्ते भेजो | રાહુલને વોટ્સએપ પર કેમ છો મોકલો |
| Ask | what is 25 times 48 | आज मौसम कैसा है | આ વાંચી સંભળાવો |

Hindi and Gujarati typed in English letters work too: `whatsapp kholo`, `avaj vadharo`. The "What to say"
page inside the app lists everything.

Messages are only prepared: WhatsApp opens with the text written, and you choose the person and press Send. Reminders
appear while Ishara is running, and one that came due in the meantime appears at the next start. For the weather, news
and other questions it opens a web search.

## Start it

You need Windows 10 (version 2004 or later) or Windows 11.

**From the source code.** Install [Python 3.13](https://www.python.org/downloads/), and tick "Add python.exe
to PATH" while installing. Download this repository with the green Code button, unpack it, and double-click
`start.bat`. The first start takes a few minutes.

**As a finished program.** Every change to this repository is built and tested on Windows by GitHub. Open the
[latest run](../../actions), scroll to Artifacts and download `Ishara-windows`. Unpack it and start
`Ishara.exe`. You must be signed in to GitHub. The program is not signed, so Windows warns the first time:
choose More info, then Run anyway.

At the first start you choose a language and download the speech recognition for the languages you speak
(36 to 103 MB each, once). Then press **Ctrl + Alt + Space** and talk.

To stop at any moment, press **Esc twice**, say "stop", "रुको" or "રોકો", or simply move the mouse.

To close Ishara, right-click the yellow dots on the desktop, or its icon near the clock, and choose Quit Ishara. The same
menu hides the dots. The shortcut works without them.

## What it can do beyond commands

**It teaches.** Ask "how do I…" and it points at the real button with a ring of dots, says what to do in your
language, and waits until you have done it. 25 lessons are built in.

![Teach mode pointing at a control in Windows Settings](docs/images/teach.png)

**It remembers and takes back.** Every step is listed under History, and the ones that can be undone have an
Undo button. A sent message cannot be undone, and Ishara says so.

**It repeats.** Steps you use often can be saved under a name and run with one sentence.

**It asks first.** Before sending, buying, deleting or shutting down it always asks, and silence means no. This
holds for your own requests, for routines and for AI. It is checked by fixed rules on your computer.

![Ishara asks in Gujarati before it presses Send](docs/images/asks-first.png)

**AI if you want it.** For requests the rules do not cover ("write a leave application and put it in Word"), you
can connect Gemini, Claude, OpenAI, Groq, Grok or OpenRouter with your own key, or a model on your own computer with
Ollama. Without one, Ishara tells you what it did not understand. Two models for Ollama have been tried, see below. The
services that need a key have only been tested against imitations of them.

## Privacy

- Speech is recognised on your computer. If you choose an online service for it, sentences your computer is unsure
  about and words to be written are sent there, and only when they were meant for Ishara: after the shortcut, a
  question, or the word "computer".
- Nothing is sent to an AI unless you choose a service. Then your request is sent with the text of the window in
  front, including messages and what is written in boxes. Passwords, codes and card numbers are left out where Ishara
  recognises them. Pictures are sent only if you allow it, by default for one window at a time.
- Password boxes are never read. A password that you have Ishara type is not stored. Keys for AI services are encrypted
  by Windows.
- History stays on your computer in readable form. You choose for how long.
- The microphone is open only while Ishara is listening, unless you turn on hands-free mode.

## How well it works

These are measurements, not promises. How they were made is described in
[How it works](docs/HOW_IT_WORKS.md#how-it-was-measured).

| What | Result |
|---|---|
| Typed requests it had never seen, written by an AI in five styles | 77 % right (327 of 425). It did not understand 13 % and would have done something else for 10 % |
| Spoken commands, computer voices, all three languages listened for at once | English 86 %, Hindi 94 %, Gujarati 83 % right |
| "Open Notepad and write…" from the sentence to the finished text, on Windows | under one second |
| Clicking a button by name | about 0.05 seconds, without moving your mouse |
| Harder requests with a model on the same computer, 12 tasks | qwen3.5:4b did 10, lfm3:1.7b did 8. Without a graphics card, about 55 and 12 seconds each |

**Not measured yet:** real people speaking, and rooms with noise. Expect speech to be less accurate there than
with computer voices. That is the most useful thing to test next.

## What it cannot do

- Programs that draw everything themselves, such as games, do not say where their buttons are. There, only an AI
  that sees a picture of the screen can help.
- It cannot control programs that run as administrator. Windows does not allow it.
- Windows has no Gujarati voice, so Gujarati answers are read by the Hindi voice.
- Without an AI service it understands commands, not open conversation.

## More

- [What was learned from OpenAI's Skydive](docs/SKYDIVE_AUDIT.md), and what others had already built
- [How it works](docs/HOW_IT_WORKS.md) and how it was tested
- [Trying it on your own PC](docs/TEST_ON_YOUR_PC.md), a checklist
- [Showing it to others](docs/DEMO.md)
- [Work by others that it uses](THIRD_PARTY.md)

Ishara is a student project. It was inspired by OpenAI's Skydive, shares no code, name or design with it, and has
no connection to OpenAI. Most of its code and documents were written with Claude Code, an AI programming tool.
