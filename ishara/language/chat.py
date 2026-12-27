"""Small talk, and telling questions about the world from requests. Used when there is no AI to ask."""

from __future__ import annotations

from .text import normalize, roman, tokenize


def _forms(phrases: str) -> frozenset[str]:
    return frozenset(" ".join(roman(w) for w in normalize(p).split()) for p in phrases.split(",") if p.strip())


_SMALL_TALK = {
    "chat_hello": _forms("hello, hi, hey, hello there, hi there, good morning, good afternoon, good evening, namaste, hello ishara, hi ishara, hey ishara, "
                         "नमस्ते, नमस्कार, हेलो, हैलो, हाय, सुप्रभात, नमस्ते इशारा, राम राम, "
                         "નમસ્તે, નમસ્કાર, હેલો, હાય, સુપ્રભાત, જય શ્રી કૃષ્ણ, કેમ છો, કેમ છે, kem cho, jai shree krishna, jay shree krishna"),
    "chat_fine": _forms("how are you, how are you doing, how do you do, what's up, whats up, आप कैसे हैं, तुम कैसे हो, कैसे हो, क्या हाल है, कैसी हो, आप कैसे हो, "
                        "તમે કેમ છો, શું ચાલે છે, કેવું ચાલે છે, મજામાં, kaise ho, kya haal hai, tame kem cho, su chale che, majama"),
    "chat_welcome": _forms("thank you, thanks, thank you so much, thanks a lot, thank you very much, many thanks, great thanks, well done, good job, very good, nice, awesome, "
                           "धन्यवाद, शुक्रिया, बहुत बढ़िया, शाबाश, बहुत अच्छे, थैंक यू, थैंक्स, આભાર, ખૂબ આભાર, ધન્યવાદ, શાબાશ, સરસ, ખૂબ સરસ, થેન્ક યુ, dhanyavad, shukriya, aabhar, saras"),
    "chat_who": _forms("who are you, what are you, what is your name, what's your name, whats your name, are you a robot, are you an ai, introduce yourself, tell me about yourself, "
                       "तुम कौन हो, आप कौन हैं, आप कौन हो, तुम्हारा नाम क्या है, आपका नाम क्या है, अपने बारे में बताओ, "
                       "તમે કોણ છો, તું કોણ છે, તમારું નામ શું છે, તારું નામ શું છે, તમારા વિશે કહો, tum kaun ho, tumhara naam kya hai, tame kon cho, tamaru naam shu che"),
    "chat_bye": _forms("bye, goodbye, good night, bye bye, see you, see you later, take care, अलविदा, शुभ रात्रि, गुड नाइट, फिर मिलेंगे, बाय, આવજો, શુભ રાત્રિ, ગુડ નાઇટ, બાય, ફરી મળીશું, aavjo, shubh ratri"),
}  # fmt: skip

_QUESTION_STARTS = {"who", "whose", "whom", "why", "define", "explain", "is", "are", "was", "were", "did", "does", "do", "can", "will"}
_QUESTION_WORDS = {"what", "when", "where", "which", "who", "why", "whose"} | {roman(w) for w in (
    "कौन", "किसने", "किसका", "किसकी", "किस", "कब", "क्यों", "कहाँ", "कहां", "कितना", "कितने", "कितनी", "कौनसा", "क्या",
    "કોણ", "કોણે", "કોનું", "ક્યારે", "કેમ", "શા", "ક્યાં", "કેટલા", "કેટલું", "કેટલી", "કયું", "કયો", "કઈ", "શું", "kaun", "kab", "kyon", "kyu", "kahan", "kitna", "kon", "kyare", "kya", "shu")}
_OPENINGS = ("how many", "how much", "how old", "how far", "how tall", "how long", "how big", "tell me about", "meaning of", "what is", "what are", "what was", "capital of", "full form of",
             "difference between", "history of", "names of", "list of", "formula of", "price of")
# About this computer or what is on it. The web would not know.
_ABOUT_HERE = {"this", "screen", "my", "here", "window", "it", "that", "इस", "यह", "ये", "यहाँ", "स्क्रीन", "मेरा", "मेरी", "मेरे", "આ", "અહીં", "સ્ક્રીન", "મારું", "મારી", "મારા", "તમે", "you", "your",
               "तुम", "आप", "tum", "aap", "tame", "file", "फाइल", "ફાઇલ", "folder", "फोल्डर", "ફોલ્ડર"}


def small_talk(text: str) -> str | None:
    """The key of a friendly answer, when the whole sentence is small talk."""
    words = " ".join(t.roman for t in tokenize(text)[1] if not t.is_break)
    return next((key for key, forms in _SMALL_TALK.items() if words in forms), None)


def is_question(text: str) -> bool:
    """True for "who wrote Ramayana", which a search on the web can answer."""
    tokens = [t for t in tokenize(text)[1] if not t.is_break]
    words = [t.text for t in tokens]
    if not 3 <= len(words) <= 20 or any(w in _ABOUT_HERE for w in words):
        return False
    plain = " ".join(words)
    return plain.startswith(_OPENINGS) or any(t.roman in _QUESTION_WORDS or t.text in _QUESTION_WORDS for t in tokens) or (
        words[0] in _QUESTION_STARTS and text.strip().endswith("?"))
