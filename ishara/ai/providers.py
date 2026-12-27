"""The AI services that can be chosen in Settings."""

from __future__ import annotations

from dataclasses import dataclass, field

from .base import Provider


@dataclass(frozen=True)
class Choice:
    id: str
    label: str
    models: tuple[tuple[str, str], ...]  # (name, what it is good for), best default first
    key_page: str = ""  # where to get a key; empty when none is needed
    free: bool = False
    is_local: bool = False
    needs_address: bool = False
    notes: tuple[str, str, str] = field(default=("", "", ""))  # English, Hindi, Gujarati


CHOICES: dict[str, Choice] = {c.id: c for c in (
    Choice("gemini", "Google Gemini", (("gemini-3.5-flash-lite", "fast"), ("gemini-helium", "smarter, slower")),
           "https://aistudio.google.com/apikey", free=True, notes=(
        "Has a free plan. On it, people at Google may read what is sent, so avoid private screens. For ages 18 and over.",
        "मुफ़्त प्लान है। उसमें भेजी गई चीज़ें Google के लोग पढ़ सकते हैं, इसलिए निजी स्क्रीन न दिखाएं। 18 साल या उससे ऊपर के लिए।",
        "મફત પ્લાન છે. તેમાં તમે જે મોકલો તે Googleના લોકો વાંચી શકે છે, એટલે ખાનગી સ્ક્રીન ન બતાવો. 18 વર્ષ કે તેથી વધુ માટે.")),
    Choice("anthropic", "Claude", (("claude-opus-5-6", "most capable"), ("claude-sonnet-5-6", "faster, half the price"),
                                   ("claude-haiku-5-5", "fastest, cheapest")),
           "https://platform.claude.com/settings/keys", notes=(
        "Paid. Opus keeps requests for 30 days for safety checks.",
        "पैसे लगते हैं। Opus आपकी भेजी हुई बातें सुरक्षा जाँच के लिए 30 दिन तक रखता है।",
        "પૈસા લાગે છે. Opus તમે મોકલેલું બધું સુરક્ષા તપાસ માટે 30 દિવસ રાખે છે.")),
    Choice("openai", "OpenAI", (("gpt-6-luna", "fast, cheap"), ("gpt-6.1-terra", "smarter")),
           "https://platform.openai.com/api-keys", notes=(
        "Paid, after adding $5 of credit.", "पैसे लगते हैं, पहले $5 का क्रेडिट डालना होता है।", "પૈસા લાગે છે, પહેલાં $5ની ક્રેડિટ ઉમેરવી પડે છે.")),
    Choice("groq", "Groq", (("openai/gpt-oss-20b", "very fast, text only"), ("openai/gpt-oss-120b", "smarter, text only"),
                            ("qwen/qwen3.8-27b", "can see pictures")),
           "https://console.groq.com/keys", free=True, notes=(
        "Has a free plan with a small limit per minute. Best for short tasks.",
        "मुफ़्त प्लान है, पर हर मिनट की सीमा कम है। छोटे कामों के लिए अच्छा।",
        "મફત પ્લાન છે, પણ દર મિનિટની મર્યાદા ઓછી છે. નાના કામ માટે સારું.")),
    Choice("xai", "Grok (xAI)", (("grok-4.7", "most capable"), ("grok-4.3", "cheaper")),
           "https://console.x.ai", notes=(
        "Paid. Not the same as Groq. Nobody has tried it with Ishara yet.",
        "पैसे लगते हैं। यह Groq नहीं है। इशारा के साथ इसे अभी किसी ने आज़माया नहीं है।",
        "પૈસા લાગે છે. આ Groq નથી. ઇશારા સાથે આને હજી કોઈએ અજમાવ્યું નથી.")),
    Choice("openrouter", "OpenRouter", (("google/gemma-4-31b-it:free", "free, can see pictures"), ("openrouter/free", "picks a free model")),
           "https://openrouter.ai/keys", free=True, notes=(
        "Many models with one key, some of them free (50 requests a day).",
        "एक ही API key से कई मॉडल, कुछ मुफ़्त (दिन में 50 बार)।", "એક જ કીથી ઘણાં મોડેલ, કેટલાંક મફત (દિવસમાં 50 વાર).")),
    Choice("ollama", "Ollama", (("qwen3.5:4b", "3.3 GB, can see pictures"), ("lfm3:1.7b", "1.1 GB, for 8 GB computers"),
                                ("qwen3.5:9b", "6.6 GB, smarter")),
           "https://ollama.com/download", free=True, is_local=True, notes=(
        "Runs on this computer. Free and private, but slow without a graphics card.",
        "इसी कंप्यूटर पर चलता है। मुफ़्त और निजी, पर ग्राफ़िक्स कार्ड के बिना धीमा।",
        "આ જ કમ્પ્યુટર પર ચાલે છે. મફત અને ખાનગી, પણ ગ્રાફિક્સ કાર્ડ વિના ધીમું.")),
    Choice("custom", "Other", (("", "name of the model"),), needs_address=True, notes=(
        "Any server that speaks the OpenAI chat format, such as LM Studio.",
        "कोई भी सर्वर जो OpenAI चैट फ़ॉर्मेट समझता हो, जैसे LM Studio।", "OpenAI ચેટ ફોર્મેટ સમજતું કોઈપણ સર્વર, જેમ કે LM Studio.")),
)}


def make(choice: str, key: str, model: str = "", address: str = "") -> Provider:
    """Connect to a provider. The heavy libraries are only loaded for the one in use.

    address is for tests and for the choices that need one. The app never passes an
    address on to another service than the one it was entered for."""
    from .compatible import Compatible
    from .web import is_this_computer

    model = model or CHOICES[choice].models[0][0]
    if choice == "anthropic":
        from .claude import Claude

        return Claude(key, model, address or None)
    if choice == "openai":
        from .openai import OpenAI

        return OpenAI(key, model, address or "https://api.openai.com/v1")
    if choice == "xai":  # speaks the same format
        from .openai import OpenAI

        return OpenAI(key, model, address or "https://api.grok.com/v1", "Grok")
    if choice == "gemini":
        from .gemini import ADDRESS, Gemini

        return Gemini(key, model, address or ADDRESS)
    if choice == "ollama":
        from .ollama import Ollama

        return Ollama(model, address)
    if choice == "groq":
        # Thinking costs time and the small free allowance.
        extra = {"reasoning_effort": "none"} if "qwen" in model else {"reasoning_effort": "low", "include_reasoning": False}
        return Compatible("Groq", address or "https://api.groq.com/openai/v1", key, model, "qwen" in model, extra)
    if choice == "openrouter":
        return Compatible("OpenRouter", address or "https://openrouter.ai/api/v1", key, model)
    address = address or "http://localhost:1234/v1"
    return Compatible("AI", address, key, model, is_local=is_this_computer(address))
