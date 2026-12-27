# Work by others that Ishara uses

Ishara's own code was written for this project. It stands on these, with thanks.

| What | Used for | Licence |
|---|---|---|
| [Qt for Python (PySide6)](https://doc.qt.io/qtforpython-6/) | windows, drawing, fonts | LGPL 3. Used unchanged, as separate library files that can be replaced |
| [Vosk](https://alphacephei.com/vosk/) with [Kaldi](https://kaldi-asr.org/) | speech recognition on the computer | Apache 2.0 |
| [Vosk speech models](https://alphacephei.com/vosk/models) for Indian English, Hindi and Gujarati | the same. Downloaded at the first start, not part of this repository | Apache 2.0 |
| [sounddevice](https://python-sounddevice.readthedocs.io/) and [PortAudio](https://www.portaudio.com/) | the microphone | MIT |
| [comtypes](https://github.com/enthought/comtypes) | talking to Windows UI Automation and to its voices | MIT |
| [mss](https://github.com/BoboTiG/python-mss) | pictures of the screen | MIT |
| [Anthropic's Python library](https://github.com/anthropics/anthropic-sdk-python) and what it needs (httpx, pydantic and others) | optional: requests to Claude | MIT and BSD |
| [Anek typefaces](https://github.com/EkType/Anek) by Ek Type | all text in the app | SIL Open Font License 1.1. Line heights and names changed, see `ishara/ui/fonts/README.md` |
| [Python](https://www.python.org/) | everything runs on it | PSF License |
| [PyInstaller](https://pyinstaller.org/) | making `Ishara.exe` | GPL 2 with an exception for the programs it packages |

## Names of others

Ishara is a student project. It is inspired by the idea of OpenAI's Skydive, uses none of
its code, design or name, and is not connected with OpenAI. Windows, Notepad and other
product names belong to their owners and are used only to say what Ishara works with.
