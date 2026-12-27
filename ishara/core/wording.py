"""Steps in a few words, before they have happened. Used in plans, routines and questions."""

from __future__ import annotations

from ..language import names
from ..language.replies import folder_name
from .actions import Action
from .private import HIDDEN, SECRET_BOX
from .shortcuts import canonical, shown

_LANGUAGES = ("en", "hi", "gu")

# What to call each step: English, Hindi, Gujarati. The blanks are its parameters.
_STEPS = {
    "open_app": ("Open {name}", "{name} खोलना", "{name} ખોલવું"),
    "open": ("Open {name}", "{name} खोलना", "{name} ખોલવું"),
    "open_folder": ("Open {name}", "{name} खोलना", "{name} ખોલવું"),
    "open_file": ("Open {name}", "{name} खोलना", "{name} ખોલવું"),
    "open_url": ("Open {url}", "{url} खोलना", "{url} ખોલવું"),
    "open_settings": ("Open {page} settings", "{page} सेटिंग खोलना", "{page} સેટિંગ ખોલવું"),
    "web_search": ("Search for “{query}”", "“{query}” खोजना", "“{query}” શોધવું"),
    "close_window": ("Close the window", "विंडो बंद करना", "વિન્ડો બંધ કરવી"),
    "close_named": ("Close {name}", "{name} बंद करना", "{name} બંધ કરવું"),
    "close_all": ("Close all windows", "सभी विंडो बंद करना", "બધી વિન્ડો બંધ કરવી"),
    "switch_to": ("Switch to {name}", "{name} पर जाना", "{name} પર જવું"),
    "show_desktop": ("Show the desktop", "डेस्कटॉप दिखाना", "ડેસ્કટોપ બતાવવું"),
    "next_window": ("Go to the other window", "दूसरी विंडो पर जाना", "બીજી વિન્ડો પર જવું"),
    "window_state": ("Arrange the window", "विंडो सेट करना", "વિન્ડો ગોઠવવી"),
    "click": ("Click {target}", "{target} पर क्लिक करना", "{target} પર ક્લિક કરવું"),
    "click_at": ("Click at {x}, {y}", "{x}, {y} पर क्लिक करना", "{x}, {y} પર ક્લિક કરવું"),
    "point_at": ("Show where {target} is", "{target} कहाँ है, यह दिखाना", "{target} ક્યાં છે તે બતાવવું"),
    "show_numbers": ("Show numbers", "नंबर दिखाना", "નંબર બતાવવા"),
    "hide_numbers": ("Hide the numbers", "नंबर हटाना", "નંબર હટાવવા"),
    "type_text": ("Type “{text}”", "“{text}” लिखना", "“{text}” લખવું"),
    "press_keys": ("Press {keys}", "{keys} दबाना", "{keys} દબાવવું"),
    "save_as": ("Save as {name}", "{name} नाम से सेव करना", "{name} નામથી સેવ કરવું"),
    "write_message": ("Write a message", "मैसेज लिखना", "મેસેજ લખવો"),
    "get_app": ("Look for {name} in the Store", "{name} को Store में खोजना", "{name}ને Storeમાં શોધવું"),
    "remind": ("Set a reminder", "याद दिलाना", "યાદ કરાવવું"),
    "cancel_reminders": ("Cancel the reminders", "रिमाइंडर रद्द करना", "રિમાઇન્ડર રદ કરવાં"),
    "open_newest": ("Open the newest file", "सबसे नई फाइल खोलना", "સૌથી નવી ફાઇલ ખોલવી"),
    "empty_bin": ("Empty the Recycle Bin", "रीसायकल बिन खाली करना", "રિસાયકલ બિન ખાલી કરવું"),
    "calculate": ("Work out a sum", "हिसाब करना", "હિસાબ કરવો"),
    "read_aloud": ("Read it aloud", "पढ़कर सुनाना", "વાંચીને સંભળાવવું"),
    "power_cancel": ("Cancel the shutdown", "शटडाउन रद्द करना", "શટડાઉન રદ કરવું"),
    "clear_text": ("Clear the text", "टेक्स्ट मिटाना", "લખાણ ભૂંસવું"),
    "scroll_up": ("Scroll up", "ऊपर स्क्रोल करना", "ઉપર સ્ક્રોલ કરવું"),
    "scroll_down": ("Scroll down", "नीचे स्क्रोल करना", "નીચે સ્ક્રોલ કરવું"),
    "scroll_left": ("Scroll left", "बाईं तरफ स्क्रोल करना", "ડાબી બાજુ સ્ક્રોલ કરવું"),
    "scroll_right": ("Scroll right", "दाईं तरफ स्क्रोल करना", "જમણી બાજુ સ્ક્રોલ કરવું"),
    "scroll_top": ("Scroll to the top", "सबसे ऊपर जाना", "સૌથી ઉપર જવું"),
    "scroll_bottom": ("Scroll to the bottom", "सबसे नीचे जाना", "સૌથી નીચે જવું"),
    "set_volume": ("Set volume to {level}%", "आवाज़ {level}% करना", "અવાજ {level}% કરવો"),
    "change_volume": ("Change the volume", "आवाज़ कम-ज़्यादा करना", "અવાજ વધારવો-ઘટાડવો"),
    "mute": ("Turn the sound off or on", "आवाज़ बंद या चालू करना", "અવાજ બંધ કે ચાલુ કરવો"),
    "set_brightness": ("Set brightness to {level}%", "ब्राइटनेस {level}% करना", "બ્રાઇટનેસ {level}% કરવી"),
    "change_brightness": ("Change the brightness", "ब्राइटनेस कम-ज़्यादा करना", "બ્રાઇટનેસ વધારવી-ઘટાડવી"),
    "media": ("Play or pause", "गाना चलाना या रोकना", "ગીત ચલાવવું કે રોકવું"),
    "dark_mode": ("Turn dark mode on or off", "डार्क मोड चालू या बंद करना", "ડાર્ક મોડ ચાલુ કે બંધ કરવો"),
    "screenshot": ("Take a screenshot", "स्क्रीनशॉट लेना", "સ્ક્રીનશોટ લેવો"),
    "power_lock": ("Lock the computer", "कंप्यूटर लॉक करना", "કમ્પ્યુટર લૉક કરવું"),
    "power_sleep": ("Put the computer to sleep", "कंप्यूटर को स्लीप में डालना", "કમ્પ્યુટરને સ્લીપમાં મૂકવું"),
    "power_restart": ("Restart the computer", "कंप्यूटर रीस्टार्ट करना", "કમ્પ્યુટર રીસ્ટાર્ટ કરવું"),
    "power_shutdown": ("Shut down the computer", "कंप्यूटर बंद करना", "કમ્પ્યુટર બંધ કરવું"),
    "power_signout": ("Sign out", "साइन आउट करना", "સાઇન આઉટ કરવું"),
    "create_folder": ("Make the folder {name}", "{name} फोल्डर बनाना", "{name} ફોલ્ડર બનાવવું"),
    "rename_file": ("Rename {name}", "{name} का नाम बदलना", "{name}નું નામ બદલવું"),
    "move_file": ("Move {name}", "{name} को दूसरे फोल्डर में डालना", "{name} ખસેડવું"),
    "delete_file": ("Delete {name}", "{name} डिलीट करना", "{name} ડિલીટ કરવું"),
    "say": ("Say it aloud", "बोलकर सुनाना", "બોલીને સંભળાવવું"),
    "tell": ("Answer a question", "सवाल का जवाब देना", "સવાલનો જવાબ આપવો"),
    "wait": ("Wait", "इंतज़ार करना", "રાહ જોવી"),
    "teach": ("Show how: {task}", "सिखाना: {task}", "શીખવવું: {task}"),
    "undo": ("Undo the last step", "पिछला स्टेप वापस करना", "છેલ્લું સ્ટેપ પાછું કરવું"),
    "repeat": ("Do it again", "फिर से करना", "ફરીથી કરવું"),
    "save_routine": ("Save the routine “{name}”", "“{name}” रूटीन सेव करना", "“{name}” રૂટિન સેવ કરવું"),
    "record_routine": ("Record a routine", "रूटीन रिकॉर्ड करना", "રૂટિન રેકોર્ડ કરવું"),
    "run_routine": ("Run “{name}”", "“{name}” चलाना", "“{name}” ચલાવવું"),
    "delete_routine": ("Delete the routine “{name}”", "“{name}” रूटीन हटाना", "“{name}” રૂટિન કાઢી નાખવું"),
    "show_panel": ("Open Ishara's window", "इशारा की विंडो खोलना", "ઇશારાની વિન્ડો ખોલવી"),
    "set_language": ("Change the language", "भाषा बदलना", "ભાષા બદલવી"),
    "dictation": ("Turn dictation on or off", "डिक्टेशन चालू या बंद करना", "ડિક્ટેશન ચાલુ કે બંધ કરવું"),
}


def _key(action: Action) -> str:
    """Some steps read differently depending on what they do."""
    if action.name == "scroll":
        return f"scroll_{action['direction']}"
    if action.name == "power":
        return f"power_{action['command']}"
    if action.name == "close_window" and (name := action.get("name")):
        return "close_all" if name == "all" else "close_named"
    return action.name


def describe(action: Action, language: str) -> str:
    details = {k: v for k, v in action.params.items() if v is not None}
    if "text" in details:
        details["text"] = HIDDEN if SECRET_BOX.search(str(details.get("target", ""))) else shorten(str(details["text"]), 40)
    if "keys" in details:
        details["keys"] = shown(canonical(str(details["keys"])) or str(details["keys"]))
    for key, written in (("page", names.written), ("url", names.written_address), ("name", names.written)):
        if key in details:
            is_folder = action.name == "open_folder" and key == "name"
            details[key] = folder_name(str(details[key]), language) if is_folder else written(str(details[key]))
    options = _STEPS.get(_key(action))
    try:
        return options[_LANGUAGES.index(language) if language in _LANGUAGES else 0].format(**details) if options else action.spec.help
    except KeyError:
        return action.spec.help


def shorten(text: str, longest: int = 60) -> str:
    text = " ".join(text.split())
    return text if len(text) <= longest else text[: longest - 1].rstrip() + "…"
