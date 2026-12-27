"""Very short utterances that must be recognised instantly.

"Stop" has to work while something else is happening, so these are checked
before a sentence is parsed as a command.
"""

from __future__ import annotations

from .text import normalize, roman, tokenize

SPOKEN: dict[str, str] = {}  # as written, for teaching the speech recogniser


def _forms(name: str, phrases: str) -> frozenset[str]:
    SPOKEN[name] = phrases
    return frozenset(" ".join(roman(w) for w in normalize(p).split()) for p in phrases.split(",") if p.strip())


_STOP = _forms(
    "stop",
    "stop, stop it, stop that, stop now, cancel, cancel it, cancel that, abort, wait stop, no stop, hold on, enough, "
    "रुको, रुक जाओ, रुक, रोको, रोक दो, बस, बस करो, बंद करो ये, कैंसिल, कैंसिल करो, रद्द करो, ठहरो, "
    "રોકો, રોકી દો, અટકો, અટકી જાઓ, બસ, બસ કરો, ઊભા રહો, ઉભા રહો, થોભો, રદ કરો, કેન્સલ, કેન્સલ કરો, "
    "ruko, ruk jao, ruk, roko, rok do, bas, bas karo, thehro, atko, atki jao, thobho, ubha raho, cancel karo, stop karo, radd karo")
_YES = _forms(
    "yes",
    "yes, yeah, yep, yup, sure, ok, okay, do it, go ahead, confirm, yes please, yes do it, correct, right, of course, please do, "
    "हां, हाँ, जी, जी हां, जी हाँ, हां जी, ठीक है, कर दो, करो, हां कर दो, हां करो, बिल्कुल, सही है, ओके, चलेगा, "
    "હા, હા જી, જી, ઠીક છે, કરો, કરી દો, હા કરો, હા કરી દો, બરાબર, ચાલશે, ઓકે, ભલે, "
    "haan, ha, haa, han, haan ji, ji, ji haan, theek hai, thik hai, kar do, karo, haan karo, haan kar do, bilkul, sahi hai, "
    "ha karo, ha kari do, kari do, barabar, chalse, bhale, thik che, theek chhe")
# "OK" and "right" turn up in any conversation. When only the microphone was
# listening, and something is about to be sent or deleted, the word itself is needed.
_CLEAR_YES = _forms(
    "clear_yes",
    "yes, yes please, yes do it, yes go ahead, yes send it, yes delete it, "
    "हां, हाँ, जी हां, जी हाँ, हां जी, हां कर दो, हां करो, हाँ भेज दो, હા, હા જી, જી હા, હા કરો, હા કરી દો, હા મોકલી દો, "
    "haan, haa, han, haan ji, ji haan, haan karo, haan kar do, ha karo, ha kari do")
_NO = _forms(
    "no",
    "no, nope, nah, don't, do not, don't do it, no don't, never mind, nevermind, leave it, not now, no thanks, "
    "नहीं, ना, नही, मत करो, रहने दो, नहीं नहीं, जाने दो, अभी नहीं, नहीं मत करो, "
    "ના, નહીં, નહિ, ના ના, રહેવા દો, ના કરો, નથી કરવું, જવા દો, હમણાં નહીં, ના કરશો, "
    "nahi, nahin, na, nahi nahi, mat karo, rehne do, jaane do, abhi nahi, na karo, na na, raheva do, java do, nai")
_CONTINUE = _forms(
    "continue",
    "continue, go on, carry on, resume, keep going, proceed, "
    "जारी रखो, आगे बढ़ो, चलो, चालू रखो, आगे करो, ચાલુ રાખો, આગળ વધો, ચાલો, આગળ કરો, "
    "jaari rakho, jari rakho, aage badho, chalo, chalu rakho, chaalu raakho, aagal vadho")
_NEXT = _forms(
    "next",
    "next, next step, done, i did it, okay done, finished, skip, skip this, what next, and then, "
    "अगला, आगे, हो गया, कर दिया, अब क्या, अगला कदम, छोड़ो, आगे क्या, "
    "આગળ, પછી, થઈ ગયું, થઇ ગયું, કરી દીધું, હવે શું, આગલું, આગળ શું, છોડો, "
    "agla, aage, ho gaya, kar diya, ab kya, aage kya, thai gayu, kari didhu, have shu, aagal, chhodo")
_DO_IT_FOR_ME = _forms(
    "do_it_for_me",
    "do it for me, you do it, do it yourself, just do it, "
    "तुम कर दो, आप कर दो, खुद कर दो, तुम ही करो, मेरे लिए कर दो, તમે કરી દો, તમે કરો, તું કરી દે, મારા માટે કરી દો, "
    "tum kar do, aap kar do, tum karo, khud kar do, tame kari do, tame karo, mara mate kari do")


def _is(text: str, forms: frozenset[str]) -> bool:
    words = [t.roman for t in tokenize(text)[1] if not t.is_break]
    return " ".join(words) in forms if 0 < len(words) <= 5 else False


def is_stop(text: str) -> bool:
    return _is(text, _STOP)


def is_yes(text: str) -> bool:
    return _is(text, _YES)


def is_clear_yes(text: str) -> bool:
    return _is(text, _CLEAR_YES)


def is_no(text: str) -> bool:
    return _is(text, _NO) or is_stop(text)


def is_continue(text: str) -> bool:
    return _is(text, _CONTINUE)


def is_next(text: str) -> bool:
    return _is(text, _NEXT)


def is_do_it_for_me(text: str) -> bool:
    return _is(text, _DO_IT_FOR_ME)
