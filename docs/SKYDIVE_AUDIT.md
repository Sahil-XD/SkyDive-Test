# What was learned from Skydive

This is the study that Ishara was built on. It was done on 27 December 2026, thirteen days after Skydive appeared.

## What was looked at, and how

Only public sources were used: OpenAI's six pages about Skydive, reviews by people who used it, and the projects of
others who built something similar. The app itself was not installed, taken apart or tested. Where something below is
a conclusion and not a quotation, it says so.

| Short name | Source |
|---|---|
| Launch post | <https://openai.com/index/meet-skydive/> |
| Help page | <https://help.openai.com/en/articles/20001745-using-skydive-on-mac-and-windows> |
| Feature page | <https://learn.chatgpt.com/docs/features/skydive> |
| Safety report | <https://deploymentsafety.openai.com/gpt-6-1-terra/skydive> |
| Holiday offer | <https://help.openai.com/en/articles/20001753-skydive-holiday-promo> |
| Rate card | <https://help.openai.com/en/articles/12642688-chatgpt-rate-card-plus-and-pro-plans> |

## What Skydive is

A feature of the ChatGPT desktop app, released on 14 December 2026 for Mac and on 18 December for Windows. You talk or
type, and a model watches the whole screen as a live video and moves the mouse and keyboard for you.

| What it does | Where that is stated |
|---|---|
| Sees "a live video feed of the entire desktop", also while it acts | Launch post |
| Often starts the first step while you are still speaking | Launch post |
| Can draw on the screen and circle where you should click, so it can teach | Launch post |
| Answers 17 times faster than the same model with OpenAI's earlier way of using a computer (26 times on the fastest setting) | Launch post. No sample size is given |
| Needs about 2 minutes for a task in a public test where the earlier way needed 11 | Launch post. Accuracy is called "similar", without a number |
| Stops with a button, or with Esc twice within a second | Help and feature pages |
| Asks and "pauses for a few seconds" before actions such as sending a message or permanently deleting files | Launch post |
| Does not keep pictures, video or sound. It may keep a transcript, a text summary of the screen and a record of actions if a safety check raises a concern | Launch post |
| Costs: 5, 10 or 25 hours a week on the plans at 100, 200 and 500 dollars | Launch post |

## Where the pages disagree or say nothing

- **Who has the mouse.** The launch post says it "will always prioritize user inputs". The help page says that moving
  the mouse "can pause Skydive, but some actions may continue".
- **What stopping does.** One page says it ends the task, another that it cancels the current action.
- **The question before risky steps.** No page lists which actions are covered, how long the pause is, or what happens
  if you do not answer.
- **Languages.** No page says which languages it understands.
- **Not mentioned anywhere:** undo, a history that you can look through, saved routines, use without the internet.

"Not mentioned" does not mean that it is missing.

## What its safety report shows

OpenAI had people attack Skydive before the release. After repairs, 24 of the attacks were tried again. Six still caused
harm, two partly, sixteen no longer did. The report itself says that the tests do not show resistance against all
attacks.

The conclusion drawn here: a model that is told to be careful is not enough. Whether a step is dangerous should be
decided by something that text on a web page cannot talk to.

## What people who used it reported

Most reviewers found it impressively fast. These were the complaints, each from one or two people, so they show what can
happen and not how often:

- It overwrote a file, and changed capital letters in program code
  ([review](https://networked.substack.com/p/early-impressions-of-openais-skydive)).
- The same reviewer could not tell what it had recorded, and could not use the computer during long tasks.
- "It's not always clear when a task is done" ([review](https://analythical.com/blog/chatgpt-skydive-review)).
- It began before the instruction was finished
  ([review](https://www.xda-developers.com/tried-openais-skydive-everything-i-thought-chatgpt-would-be-four-years-ago/)).
- The time it listens in silence counts towards the weekly limit
  ([feature page](https://learn.chatgpt.com/docs/features/skydive)).

No test of Hindi, Gujarati or mixed speech was found, good or bad. A demonstration in Kannada is reported to have worked
([article](https://sagarhugar.substack.com/p/talking-to-your-computer-changes)).

## What Ishara does about it

| Observation | Decision |
|---|---|
| A video of the screen needs a large model, a subscription and the internet | Read the names and places of buttons from Windows itself, the way screen readers do. It takes about 30 milliseconds and stays on the computer |
| It shares your mouse pointer | Press buttons through Windows, without the pointer, wherever a program allows it |
| Unclear what happens if you do not answer a question | Silence means no |
| Text on a page can influence the model | Fixed rules on the computer judge every step, whoever asked for it |
| Unclear what it did, and when it is done | A list of steps that turn green one by one, and a history |
| Something was overwritten | Undo for every step that can be undone, and a plain "this cannot be undone" for the rest |
| It starts too early | Only harmless steps start early. If the finished sentence turns out different, they are taken back |
| Pages disagree about who has the mouse | Moving the mouse pauses it. It goes on only when told |
| Languages are not stated, and computers in Gujarat are used by people who speak Gujarati, Hindi and English mixed | All three are listened for at the same time, and the answer comes in the language that was spoken |

## What others had already built

Every single idea in Ishara exists somewhere. These come closest, judged by their own descriptions. None was installed.

| Project | What it already has | What its description does not mention |
|---|---|---|
| [ZEHEN](https://github.com/priyanshusta/ZEHEN) | Hindi and Hinglish on Windows, a teach mode that waits for you, saved workflows | Gujarati, undo |
| [WINDOLIVE](https://github.com/mustafabushra/WINDOLIVE) | commands without AI, undo of 20 steps, routines | Hindi, Gujarati |
| [Opensky](https://github.com/saadkamal/opensky) | five offline phrases in Gujarati and Hindi, saved workflows, presses buttons without the mouse | undo, a teach mode that waits |
| [openSkydive](https://github.com/ThinkFlowLab/openSkydive) | guide mode, task history, undo of text it typed over | Hindi, Gujarati |
| Windows Voice Access | control of the whole PC by voice, offline | Hindi and Gujarati are not on its [language list](https://support.microsoft.com/en-us/accessibility/windows/voice-access/set-up-voice-access) |

So the honest claim is about the combination:

> As of 27 December 2026, we found no single Windows tool that combines Gujarati, Hindi and Hinglish commands without an
> AI key, a teach mode that waits for the user's own click, an undo history over several steps, and named routines.

GitHub listed 246 projects under "skydive-alternative" that day, and not all were read. Search again before repeating
the claim.

**Please do not say** that Ishara is the first or only one for Hindi or Gujarati, that Skydive cannot teach or does not
understand Indian languages, that Microsoft has no Gujarati speech at all (its dictation does), that Ishara is faster or
more accurate than Skydive, or that everything can be undone. None of that is true or known.

## Why Gujarat

| Fact | Source |
|---|---|
| 5.55 crore people named Gujarati as their mother tongue | Census 2011, [language tables](https://censusindia.gov.in/nada/index.php/catalog/42458/download/46089/C-16_25062018.pdf) |
| In Gujarat, 71.1 % of people aged 15 and over had used the internet in the last three months, but only 16.2 % could make a document in a word processor. In villages it was 8.2 % | [NSS Report 593](https://www.mospi.gov.in/sites/default/files/publication_reports/CMST_report_m.pdf), January to March 2025, tables 3 and 9 |
| 10.5 % of households in Gujarat had a computer, 2.7 % in villages | [NSS Report 590](https://www.mospi.gov.in/sites/default/files/publication_reports/CAMS%20Report_October_N.pdf), 2022-23, table 22 |

The last line matters. Few homes have a PC, so the people Ishara can help first are students, and those who use a computer
in a lab, a shop, an office or a service centre.

Open each source and check the number before printing it.
