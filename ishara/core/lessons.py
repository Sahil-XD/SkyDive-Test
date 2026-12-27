"""Lessons that work without AI, for things people often ask how to do.

A lesson is a list of steps. Each says what to do in three languages and, where
there is something to click, what that control is called in Windows 11. A name
starting with # is the program's own fixed id, which is the same in every
display language.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..language import names
from ..language.parser import parse
from ..language.text import roman, tokenize
from .actions import Action

Text = tuple[str, str, str]  # English, Hindi, Gujarati


@dataclass(frozen=True)
class Step:
    text: Text
    find: tuple[str, ...] = ()  # what to point at
    area: str = "window"  # window, taskbar or desktop
    keys: str = ""  # a shortcut to press
    prepare: Action | None = None  # done by Ishara first, to get to the right place
    # Only point it out. The person decides when to press it.
    just_show: bool = False
    # Leave this step out when the next one's control can already be seen.
    if_needed: bool = False


@dataclass(frozen=True)
class Lesson:
    title: Text
    # Every group must be present in the request. Words are compared by sound and
    # by how they begin, so "bana" also covers banao, banate and banana.
    about: tuple[str, ...]
    steps: tuple[Step, ...]


_NAME_AND_ENTER = Step(("Type a name and press Enter", "नाम लिखिए और Enter दबाइए", "નામ લખો અને Enter દબાવો"))
_CLICK_FILE = Step(("Click the file once, so that it is highlighted", "फाइल पर एक बार क्लिक कीजिए, ताकि वह सिलेक्ट हो जाए",
                    "ફાઇલ પર એક વાર ક્લિક કરો, જેથી તે સિલેક્ટ થાય"))
_START = Step(("Click the Start button", "स्टार्ट बटन पर क्लिक कीजिए", "સ્ટાર્ટ બટન પર ક્લિક કરો"), ("#StartButton", "Start"), "taskbar")


def _settings(page: str) -> Action:
    return Action("open_settings", {"page": page})


LESSONS: list[Lesson] = [
    Lesson(("take a screenshot", "स्क्रीनशॉट लेना", "સ્ક્રીનશોટ લેવો"),
           ("screenshot snip स्क्रीनशॉट સ્ક્રીનશોટ",), (
        Step(("Press the Windows key, Shift and S together", "Windows बटन, Shift और S एक साथ दबाइए", "Windows કી, Shift અને S એકસાથે દબાવો"),
             keys="win+shift+s"),
        Step(("Drag across the part you want. The picture is saved in Pictures, in the Screenshots folder",
              "जो हिस्सा चाहिए उस पर माउस खींचिए। तस्वीर Pictures के Screenshots फोल्डर में सेव होती है",
              "જે ભાગ જોઈએ તેના પર માઉસ ખેંચો. સ્ક્રીનશોટ Picturesના Screenshots ફોલ્ડરમાં સેવ થાય છે")),
    )),
    Lesson(("change the wallpaper", "वॉलपेपर बदलना", "વોલપેપર બદલવું"),
           ("wallpaper background वॉलपेपर बैकग्राउंड વોલપેપર બેકગ્રાઉન્ડ",), (
        Step(("Click here and choose Picture", "यहाँ क्लिक करके Picture चुनिए", "અહીં ક્લિક કરીને Picture પસંદ કરો"), ("Personalize your background",),
             prepare=_settings("wallpaper"), just_show=True, if_needed=True),
        Step(("Click Browse photos", "Browse photos पर क्लिक कीजिए", "Browse photos પર ક્લિક કરો"), ("Browse photos", "Browse")),
        Step(("Click the picture you like, then click Choose picture", "जो तस्वीर पसंद हो उस पर क्लिक कीजिए, फिर Choose picture पर",
              "ગમતા ફોટા પર ક્લિક કરો, પછી Choose picture પર"), ("Choose picture",), just_show=True),
    )),
    Lesson(("make a folder", "फोल्डर बनाना", "ફોલ્ડર બનાવવું"),
           ("folder फोल्डर ફોલ્ડર", "create make new bana banav naya navu"), (
        Step(("Click New", "New पर क्लिक कीजिए", "New પર ક્લિક કરો"), ("New", "New item"),
             prepare=Action("open_folder", {"name": "documents"})),
        Step(("Click Folder", "Folder पर क्लिक कीजिए", "Folder પર ક્લિક કરો"), ("Folder",)),
        _NAME_AND_ENTER,
    )),
    Lesson(("rename a file", "फाइल का नाम बदलना", "ફાઇલનું નામ બદલવું"),
           ("rename naam nam name नाम નામ", "file folder फाइल फोल्डर ફાઇલ ફોલ્ડર photo change badal"), (
        _CLICK_FILE,
        Step(("Press F2", "F2 दबाइए", "F2 દબાવો"), keys="f2"),
        _NAME_AND_ENTER,
    )),
    Lesson(("delete a file and get it back", "फाइल डिलीट करना और वापस लाना", "ફાઇલ ડિલીટ કરવી અને પાછી લાવવી"),
           ("delete restore recover recycle डिलीट ડિલીટ hata mita kadh wapas pachi", "file folder photo फाइल ફાઇલ फोल्डर ફોલ્ડર bin"), (
        Step(("Click the file once, then press the Delete key", "फाइल पर एक बार क्लिक कीजिए, फिर Delete दबाइए",
              "ફાઇલ પર એક વાર ક્લિક કરો, પછી Delete દબાવો")),
        Step(("To get it back, double-click the Recycle Bin on the desktop", "वापस लाने के लिए डेस्कटॉप के Recycle Bin पर डबल क्लिक कीजिए",
              "પાછી લાવવા ડેસ્કટોપના Recycle Bin પર ડબલ ક્લિક કરો"), ("Recycle Bin",), "desktop", prepare=Action("show_desktop")),
        Step(("Right-click the file and choose Restore", "फाइल पर राइट क्लिक करके Restore चुनिए", "ફાઇલ પર રાઇટ ક્લિક કરીને Restore પસંદ કરો")),
    )),
    Lesson(("copy and paste", "कॉपी और पेस्ट करना", "કોપી અને પેસ્ટ કરવું"),
           ("copy paste कॉपी पेस्ट કોપી પેસ્ટ nakal",), (
        Step(("Drag across the text to select it", "जो टेक्स्ट चाहिए उस पर माउस खींचकर उसे चुनिए", "જે લખાણ જોઈએ તેના પર માઉસ ખેંચીને પસંદ કરો")),
        Step(("Press Ctrl and C to copy", "कॉपी करने के लिए Ctrl और C दबाइए", "કોપી કરવા Ctrl અને C દબાવો"), keys="ctrl+c"),
        Step(("Click where you want to put it", "जहाँ रखना है वहाँ क्लिक कीजिए", "જ્યાં મૂકવું હોય ત્યાં ક્લિક કરો")),
        Step(("Press Ctrl and V to paste", "पेस्ट करने के लिए Ctrl और V दबाइए", "પેસ્ટ કરવા Ctrl અને V દબાવો"), keys="ctrl+v"),
    )),
    Lesson(("connect to Wi-Fi", "वाई-फाई से जुड़ना", "વાઇ-ફાઇ સાથે જોડાવું"),
           ("wifi wi-fi internet वाईफाई वाई-फाई इंटरनेट વાઇફાઇ વાઈફાઈ ઇન્ટરનેટ net",), (
        Step(("Click Show available networks", "Show available networks पर क्लिक कीजिए", "Show available networks પર ક્લિક કરો"),
             ("Show available networks",), prepare=_settings("wifi")),
        Step(("Click your network's name, then Connect", "अपने नेटवर्क के नाम पर क्लिक कीजिए, फिर Connect पर",
              "તમારા નેટવર્કના નામ પર ક્લિક કરો, પછી Connect પર"), ("Connect",), just_show=True),
        Step(("Type the Wi-Fi password and click Next", "वाई-फाई का पासवर्ड लिखिए और Next पर क्लिक कीजिए",
              "વાઇ-ફાઇનો પાસવર્ડ લખો અને Next પર ક્લિક કરો")),
    )),
    Lesson(("connect a Bluetooth device", "ब्लूटूथ डिवाइस जोड़ना", "બ્લૂટૂથ ડિવાઇસ જોડવું"),
           ("bluetooth earphone headphone earbuds ब्लूटूथ બ્લૂટૂથ हेडफोन હેડફોન",), (
        Step(("Click Add device", "Add device पर क्लिक कीजिए", "Add device પર ક્લિક કરો"), ("Add device", "Add Bluetooth or other device"),
             prepare=_settings("bluetooth")),
        Step(("Click Bluetooth", "Bluetooth पर क्लिक कीजिए", "Bluetooth પર ક્લિક કરો"), ("Bluetooth",)),
        Step(("Turn on your device, wait for its name to appear, and click it", "अपना डिवाइस चालू कीजिए, उसका नाम आने पर उस पर क्लिक कीजिए",
              "તમારું ડિવાઇસ ચાલુ કરો, તેનું નામ દેખાય એટલે તેના પર ક્લિક કરો")),
    )),
    Lesson(("make text bigger", "अक्षर बड़े करना", "અક્ષર મોટા કરવા"),
           ("text font letters akshar अक्षर અક્ષર फोंट ફોન્ટ टेक्स्ट ટેક્સ્ટ", "big size large increase bada bade mota badha vadhar"), (
        Step(("Drag this slider to the right until the sample is easy to read", "इस स्लाइडर को दाईं तरफ तब तक खींचिए, जब तक नमूना आसानी से पढ़ने लायक न हो जाए",
              "નમૂનો સહેલાઈથી વંચાય ત્યાં સુધી આ સ્લાઇડરને જમણી બાજુ ખેંચો"), ("Text size",), prepare=_settings("text size"), just_show=True),
        Step(("Click Apply", "Apply पर क्लिक कीजिए", "Apply પર ક્લિક કરો"), ("Apply",)),
    )),
    Lesson(("type in Gujarati or Hindi", "हिंदी या गुजराती में लिखना", "ગુજરાતી કે હિન્દીમાં લખવું"),
           ("gujarati hindi ગુજરાતી हिंदी હિન્દી गुजराती", "type typing keyboard likh lakh write टाइप ટાઇપ कीबोर्ड કીબોર્ડ"), (
        Step(("Click Add a language", "Add a language पर क्लिक कीजिए", "Add a language પર ક્લિક કરો"), ("Add a language",),
             prepare=_settings("language")),
        Step(("Type Gujarati or Hindi in the search box, choose it, then click Next and Install",
              "सर्च बॉक्स में Hindi या Gujarati लिखिए, उसे चुनिए, फिर Next और Install पर क्लिक कीजिए",
              "સર્ચ બોક્સમાં Gujarati કે Hindi લખો, તેને પસંદ કરો, પછી Next અને Install પર ક્લિક કરો")),
        Step(("From now on, press the Windows key and Space to change keyboards", "अब से कीबोर्ड बदलने के लिए Windows बटन और Space दबाइए",
              "હવેથી કીબોર્ડ બદલવા Windows કી અને Space દબાવો"), keys="win+space"),
    )),
    Lesson(("uninstall an app", "ऐप हटाना", "એપ કાઢી નાખવી"),
           ("uninstall remove अनइंस्टॉल અનઇન્સ્ટોલ hata kadh nikal delete", "app software program game ऐप એપ सॉफ्टवेयर સોફ્ટવેર"), (
        Step(("Type the app's name here", "यहाँ ऐप का नाम लिखिए", "અહીં એપનું નામ લખો"), ("Search apps", "Search"), prepare=_settings("apps")),
        Step(("Click the three dots beside the app, then Uninstall", "ऐप के पास तीन बिंदुओं पर क्लिक कीजिए, फिर Uninstall पर",
              "એપની બાજુનાં ત્રણ ટપકાં પર ક્લિક કરો, પછી Uninstall પર")),
    )),
    Lesson(("print", "प्रिंट करना", "પ્રિન્ટ કરવું"), ("print printout प्रिंट પ્રિન્ટ chap",), (
        Step(("Press Ctrl and P", "Ctrl और P दबाइए", "Ctrl અને P દબાવો"), keys="ctrl+p"),
        Step(("Check that the right printer is chosen, then click Print", "देख लीजिए कि सही प्रिंटर चुना हुआ है, फिर Print पर क्लिक कीजिए",
              "જોઈ લો કે સાચું પ્રિન્ટર પસંદ કરેલું છે, પછી Print પર ક્લિક કરો"), ("Print",), just_show=True),
    )),
    Lesson(("save a file", "फाइल सेव करना", "ફાઇલ સેવ કરવી"),
           ("save सेव સેવ sahej sachav", "file document work फाइल ફાઇલ डॉक्यूमेंट ડોક્યુમેન્ટ kaam"), (
        Step(("Press Ctrl and S", "Ctrl और S दबाइए", "Ctrl અને S દબાવો"), keys="ctrl+s"),
        Step(("If it asks, choose a folder, type a name and click Save", "अगर पूछे तो फोल्डर चुनिए, नाम लिखिए और Save पर क्लिक कीजिए",
              "જો પૂછે તો ફોલ્ડર પસંદ કરો, નામ લખો અને Save પર ક્લિક કરો")),
    )),
    Lesson(("shut down properly", "कंप्यूटर सही तरीके से बंद करना", "કમ્પ્યુટર સરખી રીતે બંધ કરવું"),
           ("shutdown shut turn band bandh बंद બંધ off", "computer pc laptop कंप्यूटर કમ્પ્યુટર down properly लैपटॉप લેપટોપ"), (
        _START,
        Step(("Click Power", "Power पर क्लिक कीजिए", "Power પર ક્લિક કરો"), ("Power",)),
        Step(("This is the one. Click Shut down when you are ready", "यही है। जब बंद करना हो तब Shut down पर क्लिक कीजिए",
              "આ જ છે. બંધ કરવું હોય ત્યારે Shut down પર ક્લિક કરો"), ("Shut down",), just_show=True),
    )),
    Lesson(("close a program that is stuck", "अटके हुए प्रोग्राम को बंद करना", "અટકી ગયેલો પ્રોગ્રામ બંધ કરવો"),
           ("stuck frozen hang hung hanging responding atak hen हैंग હેંગ अटक અટક",), (
        Step(("Press Ctrl, Shift and Esc together", "Ctrl, Shift और Esc एक साथ दबाइए", "Ctrl, Shift અને Esc એકસાથે દબાવો"), keys="ctrl+shift+escape"),
        Step(("Click the program that is stuck", "जो प्रोग्राम अटका है उस पर क्लिक कीजिए", "જે પ્રોગ્રામ અટક્યો છે તેના પર ક્લિક કરો")),
        Step(("Click End task. Work that was not saved is lost", "End task पर क्लिक कीजिए। जो काम सेव नहीं था वह चला जाएगा",
              "End task પર ક્લિક કરો. જે કામ સેવ નહોતું તે જતું રહેશે"), ("End task",), just_show=True),
    )),
    Lesson(("see two windows side by side", "दो विंडो साथ-साथ देखना", "બે વિન્ડો બાજુબાજુમાં જોવી"),
           ("split side half do two be saath दो બે एक साथ", "window windows screen विंडो વિન્ડો स्क्रीन સ્ક્રીન side"), (
        Step(("Press the Windows key and the left arrow", "Windows बटन और बायाँ तीर दबाइए", "Windows કી અને ડાબું તીર દબાવો"), keys="win+left"),
        Step(("Click the window you want on the other half", "दूसरे हिस्से में जो विंडो चाहिए उस पर क्लिक कीजिए", "બીજા ભાગમાં જે વિન્ડો જોઈએ તેના પર ક્લિક કરો")),
    )),
    Lesson(("show the screen on a projector or TV", "प्रोजेक्टर या टीवी पर दिखाना", "પ્રોજેક્ટર કે ટીવી પર બતાવવું"),
           ("projector tv monitor hdmi प्रोजेक्टर પ્રોજેક્ટર टीवी ટીવી",), (
        Step(("Plug in the cable, then press the Windows key and P", "केबल लगाइए, फिर Windows बटन और P दबाइए", "કેબલ લગાવો, પછી Windows કી અને P દબાવો"),
             keys="win+p"),
        Step(("Choose Duplicate to show the same picture on both", "दोनों पर एक ही चीज़ दिखाने के लिए Duplicate चुनिए", "બંને પર એકસરખું બતાવવા Duplicate પસંદ કરો")),
    )),
    Lesson(("send an email with Gmail", "जीमेल से ईमेल भेजना", "જીમેલથી ઈમેલ મોકલવો"),
           ("email mail gmail ईमेल मेल जीमेल ઈમેલ ઇમેઇલ મેલ જીમેલ", "send write compose bhej mokal likh lakh"), (
        Step(("Click Compose", "Compose पर क्लिक कीजिए", "Compose પર ક્લિક કરો"), ("Compose",),
             prepare=Action("open_url", {"url": "https://mail.google.com"})),
        Step(("Type the person's email address here", "जिसे भेजना है उसका ईमेल पता यहाँ लिखिए", "જેને મોકલવો હોય તેનું ઈમેલ એડ્રેસ અહીં લખો"),
             ("To recipients", "To"), just_show=True),
        Step(("Type what it is about here, then write your message below", "ईमेल किस बारे में है वह यहाँ लिखिए, फिर नीचे अपना मैसेज", "ઈમેલ શેના વિશે છે તે અહીં લખો, પછી નીચે તમારો મેસેજ"),
             ("Subject",), just_show=True),
        Step(("Click Send when it is ready", "तैयार होने पर Send पर क्लिक कीजिए", "તૈયાર થાય એટલે Send પર ક્લિક કરો"), ("Send",), just_show=True),
    )),
    Lesson(("update Windows", "Windows अपडेट करना", "Windows અપડેટ કરવું"), ("update अपडेट અપડેટ",), (
        Step(("Click Check for updates", "Check for updates पर क्लिक कीजिए", "Check for updates પર ક્લિક કરો"), ("Check for updates",),
             prepare=_settings("update")),
        Step(("Wait for it to finish. It may ask to restart", "पूरा होने तक रुकिए। यह रीस्टार्ट करने को कह सकता है", "પૂરું થાય ત્યાં સુધી રાહ જુઓ. તે રીસ્ટાર્ટ કરવાનું કહી શકે છે")),
    )),
    Lesson(("free up disk space", "डिस्क में जगह बनाना", "ડિસ્કમાં જગ્યા કરવી"),
           ("space storage jagah जगह જગ્યા jagya स्टोरेज સ્ટોરેજ full",), (
        Step(("Click Temporary files", "Temporary files पर क्लिक कीजिए", "Temporary files પર ક્લિક કરો"), ("Temporary files",),
             prepare=_settings("storage")),
        Step(("Tick what you do not need, then click Remove files", "जो नहीं चाहिए उस पर निशान लगाइए, फिर Remove files पर क्लिक कीजिए",
              "જે ન જોઈએ તેના પર ટિક કરો, પછી Remove files પર ક્લિક કરો"), ("Remove files",), just_show=True),
    )),
    Lesson(("type by speaking", "बोलकर लिखना", "બોલીને લખવું"), ("voice speak speaking dictate bolkar bolke bolin बोलकर બોલીને वॉइस વૉઇસ",), (
        Step(("Click where you want to write", "जहाँ लिखना है वहाँ क्लिक कीजिए", "જ્યાં લખવું હોય ત્યાં ક્લિક કરો")),
        Step(("Press the Windows key and H, then speak", "Windows बटन और H दबाइए, फिर बोलिए", "Windows કી અને H દબાવો, પછી બોલો"), keys="win+h"),
    )),
    Lesson(("change the volume", "आवाज़ कम-ज़्यादा करना", "અવાજ વધારવો-ઘટાડવો"),
           ("volume sound awaaz आवाज અવાજ वॉल्यूम વોલ્યુમ avaj",), (
        Step(("Click the speaker near the clock", "घड़ी के पास वाले स्पीकर पर क्लिक कीजिए", "ઘડિયાળ પાસેના સ્પીકર પર ક્લિક કરો"), ("Volume",), "taskbar"),
        Step(("Drag the sound slider", "आवाज़ वाला स्लाइडर खींचिए", "અવાજનું સ્લાઇડર ખેંચો"), ("Sound output", "Volume", "Sound"), just_show=True),
    )),
    Lesson(("change the brightness", "ब्राइटनेस बदलना", "બ્રાઇટનેસ બદલવી"),
           ("brightness roshni ब्राइटनेस રોશની બ્રાઇટનેસ रोशनी prakash",), (
        Step(("Drag the brightness slider", "ब्राइटनेस वाला स्लाइडर खींचिए", "બ્રાઇટનેસનું સ્લાઇડર ખેંચો"), ("Brightness", "Change the brightness of the display"),
             prepare=_settings("display"), just_show=True),
    )),
    Lesson(("set an alarm", "अलार्म लगाना", "એલાર્મ મૂકવું"), ("alarm अलार्म એલાર્મ",), (
        Step(("Click Alarm", "Alarm पर क्लिक कीजिए", "Alarm પર ક્લિક કરો"), ("Alarm",), prepare=Action("open_app", {"name": "clock"})),
        Step(("Click the plus sign", "प्लस के निशान पर क्लिक कीजिए", "પ્લસના નિશાન પર ક્લિક કરો"), ("Add an alarm",)),
        Step(("Choose the time and click Save", "समय चुनिए और Save पर क्लिक कीजिए", "સમય પસંદ કરો અને Save પર ક્લિક કરો"), ("Save",), just_show=True),
    )),
    Lesson(("find a file", "फाइल ढूंढना", "ફાઇલ શોધવી"),
           ("find search dhund khoj shodh ढूंढ खोज શોધ", "file document photo फाइल ફાઇલ डॉक्यूमेंट ડોક્યુમેન્ટ"), (
        _START,
        Step(("Type part of the file's name. Matching files appear above", "फाइल के नाम का कुछ हिस्सा लिखिए। मिलती-जुलती फाइलें ऊपर दिखेंगी",
              "ફાઇલના નામનો થોડો ભાગ લખો. મળતી આવતી ફાઇલો ઉપર દેખાશે")),
    )),
]


def find_lesson(task: str) -> Lesson | None:
    """The lesson that fits a request best, or None."""
    words = [t.roman for t in tokenize(task)[1] if not t.is_break]
    best: tuple[int, Lesson] | None = None
    for lesson in LESSONS:
        found = 0
        for group in lesson.about:
            stems = [roman(stem) for stem in group.split()]
            if not any(_begins(word, stem) for word in words for stem in stems):
                break
            found += 1
        else:
            if best is None or found > best[0]:
                best = found, lesson
    return best[1] if best else _lesson_for_command(task)


def _begins(word: str, stem: str) -> bool:
    return word == stem or (len(stem) >= 3 and word.startswith(stem))


def _lesson_for_command(task: str) -> Lesson | None:
    """Work out the steps for something Ishara could do itself."""
    parsed = parse(task)
    if not parsed.understood:
        parsed = parse("open " + task)
        if not parsed.understood or parsed.actions[0].name == "open":
            return None
    action = parsed.actions[0]
    if action.name == "open_app":
        name = names.written(action["name"])
        return Lesson((f"open {name}", f"{name} खोलना", f"{name} ખોલવું"), (), (
            _START,
            Step((f"Type {name}", f"{name} लिखिए", f"{name} લખો")),
            Step((f"Click {name}", f"{name} पर क्लिक कीजिए", f"{name} પર ક્લિક કરો"), (name,)),
        ))
    if action.name == "press_keys":
        shown = " + ".join(k.capitalize() if len(k) > 1 else k.upper() for k in action["keys"].split("+"))
        return Lesson((task, task, task), (), (
            Step((f"Press {shown}", f"{shown} दबाइए", f"{shown} દબાવો"), keys=action["keys"]),))
    if action.name == "open_settings" and action["page"] in names.SETTINGS:
        page = names.written(action["page"])
        return Lesson((f"open {page} settings", f"{page} सेटिंग खोलना", f"{page} સેટિંગ ખોલવું"), (), (
            Step(("Press the Windows key and I to open Settings", "सेटिंग खोलने के लिए Windows बटन और I दबाइए", "સેટિંગ ખોલવા Windows કી અને I દબાવો"),
                 keys="win+i"),
            Step((f"Type {page} here and choose it from the list", f"यहाँ {page} लिखिए और लिस्ट में से चुनिए", f"અહીં {page} લખો અને યાદીમાંથી પસંદ કરો"),
                 ("Find a setting", "#SearchTextBox"), just_show=True),
        ))
    return None
