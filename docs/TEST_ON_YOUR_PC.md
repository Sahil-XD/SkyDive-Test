# Trying it on your own PC

GitHub's test machines have no microphone, loudspeaker, Wi-Fi, screen brightness or WhatsApp, and nobody who speaks. So
these things have never been tried. This list goes through them in order of importance. It takes about 40 minutes.

If something goes wrong, note what you said and what happened, and send the file `ishara.log`. To find it, press
Windows + R and enter `%LOCALAPPDATA%\Ishara`. The log does not contain what you typed or said.

## 1. Start and speak (10 minutes)

- [ ] Start Ishara. Choose a language, tick all three languages to speak, and download them.
- [ ] Press **Ctrl + Alt + Space**. The seven dots move when you talk. If they do not, choose another microphone under
      Settings.
- [ ] Say each of these once, and write down how many were right the first time:

| English | हिन्दी | ગુજરાતી |
|---|---|---|
| open notepad | नोटपैड खोलो | નોટપેડ ખોલો |
| type good morning | सुप्रभात लिखो | કેમ છો લખો |
| increase the volume | आवाज़ बढ़ाओ | અવાજ વધારો |
| what time is it | कितने बजे हैं | કેટલા વાગ્યા |
| open youtube | यूट्यूब खोलो | યુટ્યુબ ખોલો |
| close this window | यह विंडो बंद करो | આ વિન્ડો બંધ કરો |
| undo | वापस करो | પાછું કરો |
| stop | रुको | રોકો |

- [ ] Say one long sentence: "नोटपैड खोलो और नमस्ते दुनिया लिखो". Notepad may open before you have finished. That is
      intended.
- [ ] Ask two or three friends to do the same. Their numbers are the first real measurement of this project, and worth
      more to a jury than anything measured so far.

## 2. Does it stop when it should? (3 minutes)

- [ ] Say "wait 10 seconds" and press Esc twice.
- [ ] Say "wait 10 seconds" and move the mouse. It should pause and offer Continue.
- [ ] Say "wait 10 seconds" and then "stop".

## 3. Does it ask when it should? (5 minutes)

- [ ] Open WhatsApp, choose a chat with yourself, say "type hello" and then "send". It must ask first. Say no.
- [ ] Do it again and say nothing at all. After 45 seconds it must leave the message unsent.
- [ ] Put a file you do not need on the desktop and ask Ishara to delete it. It must ask, and "undo" must bring it back.
- [ ] Say "shut down the computer", and then no.

## 4. Things that only your PC has (8 minutes)

- [ ] "set brightness to 40", then "undo"
- [ ] "volume 30", then "mute", then "undo"
- [ ] "how much battery is left"
- [ ] "open wifi settings"
- [ ] Open Word or Excel by voice and write something
- [ ] "how do i change the wallpaper": follow the rings. Do they sit exactly on the buttons? If they are beside them,
      note your display scaling (Settings, System, Display).
- [ ] If you have two monitors: repeat that on the second one
- [ ] Listen to a Gujarati answer, for example to "કેટલા વાગ્યા". Windows has no Gujarati voice, so the Hindi one reads
      it. Is that understandable? If not, turn off "Read answers aloud". If you hear nothing, add the Hindi voice in
      Windows: Settings, Time and language, Speech.

## 5. Everyday things (7 minutes)

- [ ] "मम्मी को व्हाट्सएप पर नमस्ते भेजो". WhatsApp must open with the text written and ask who gets it. Without the
      WhatsApp app its web page opens instead. Close it without sending.
- [ ] "remind me in 1 minute to drink water". After a minute there must be a sound and a message.
- [ ] "પાંચ મિનિટનું ટાઇમર મૂકો", then "show my reminders", then "undo"
- [ ] "what is 25 times 48" and "2000 ના 15 ટકા કેટલા થાય"
- [ ] Write something in Notepad and say "save this as ishara test on the desktop". The file must be there.
- [ ] Select a sentence on a web page and say "read this to me"

## 6. With AI, if you want it (10 minutes)

- [ ] **Gemini:** Settings, "AI for harder requests", Google Gemini, Get a key. The free plan is enough for trying. Press
      Test.
- [ ] **A model on your own computer:** install [Ollama](https://ollama.com/download), open Terminal and enter
      `ollama pull qwen3.5:4b` (3.3 GB). With 8 GB of memory take `ollama pull lfm3:1.7b` (1.1 GB). Then choose Ollama in
      Settings, and Test. Without a graphics card one request takes about a minute with the first model, and about 15
      seconds with the second.
- [ ] Say "write a short poem about the rain in notepad".
- [ ] Say "મારી બહેન માટે જન્મદિવસની શુભેચ્છા નોટપેડમાં લખી આપો".
- [ ] Open any web page and say "which of these links tells me how they use my data? open it".

The two models have been tried with Ishara on an imitated computer, where they did 10 and 8 of 12 tasks. No service that needs a key has been tried yet, only
imitations of them. What a small model writes may be untrue, so read it before you use it.
