"""What buttons are called in Hindi and Gujarati, for screens that are in English.

Most programs in India run with English menus, so "सेव दबाओ" has to find the
button marked "Save". Words that are simply English said aloud (सेव, કોપી) are
already matched by sound. This list adds real translations.
"""

from __future__ import annotations

from .numbers import parse_number
from .text import normalize, roman, script_of, tokenize

_LABELS = """
save: save | सेव, सहेजें, सहेजो, सुरक्षित करें | સેવ, સાચવો | sahejo, sachvo
save as: save as | सेव एज़, इस रूप में सहेजें | સેવ એઝ
don't save: don't save, dont save, do not save | सेव मत करो, मत सहेजो, सेव नहीं | સેવ ન કરો, સાચવશો નહીં | save mat karo, save na karo
cancel: cancel | कैंसिल, रद्द करें, रद्द करो, रद्द | કેન્સલ, રદ કરો, રદ | radd, rad
ok: ok, okay | ओके, ठीक है, ठीक | ઓકે, ઠીક છે, બરાબર | theek hai, thik hai, barabar
yes: yes | हां, हाँ | હા | haan, ha
no: no | नहीं, ना | ના, નહીં | nahi, na
open: open | ओपन, खोलें, खोलो | ઓપન, ખોલો | kholo
close: close | क्लोज, बंद करें, बंद करो, बंद | ક્લોઝ, બંધ કરો, બંધ | band karo, band
new: new | न्यू, नया, नई | ન્યૂ, નવું, નવી, નવો | naya, navu
send: send | सेंड, भेजें, भेजो, भेज दो | સેન્ડ, મોકલો, મોકલી દો | bhejo, moklo
search: search, find | सर्च, खोजें, खोजो, ढूंढो | સર્ચ, શોધો, શોધ | khojo, dhundo, shodho
delete: delete, remove | डिलीट, हटाएं, हटाओ, मिटाओ | ડિલીટ, કાઢી નાખો, ભૂંસી નાખો | hatao, mitao, kadhi nakho
edit: edit | एडिट, बदलें, संपादित करें, बदलो | એડિટ, બદલો, ફેરફાર | badlo
copy: copy | कॉपी, नकल | કોપી, નકલ | nakal
paste: paste | पेस्ट, चिपकाएं, चिपकाओ | પેસ્ટ, ચોંટાડો | chipkao, chontado
cut: cut | कट, काटें, काटो | કટ, કાપો | kaato, kapo
undo: undo | अनडू, वापस | અનડૂ, પાછું | wapas, pachu
print: print | प्रिंट, छापें, छापो | પ્રિન્ટ, છાપો | chhapo
next: next | नेक्स्ट, अगला, आगे | નેક્સ્ટ, આગળ, આગલું | agla, aage, aagal
back: back, previous | बैक, पीछे, वापस, पिछला | બેક, પાછળ, પાછા, પાછલું | peeche, wapas, pachal, pacha
home: home | होम, मुख्य | હોમ, મુખ્ય
file: file | फाइल, फ़ाइल | ફાઇલ, ફાઈલ
view: view | व्यू, देखें | વ્યૂ, જુઓ | dekho, juo
insert: insert | इन्सर्ट, डालें | ઇન્સર્ટ, ઉમેરો | umero
format: format | फॉर्मेट | ફોર્મેટ
help: help | हेल्प, मदद, सहायता | હેલ્પ, મદદ | madad
settings: settings, options, preferences | सेटिंग्स, सेटिंग | સેટિંગ્સ, સેટિંગ
login: log in, login, sign in | लॉगिन, लॉग इन, साइन इन, प्रवेश | લોગિન, લોગ ઇન, સાઇન ઇન, પ્રવેશ
logout: log out, logout, sign out | लॉगआउट, साइन आउट | લોગઆઉટ, સાઇન આઉટ
sign up: sign up, register, create account | साइन अप, रजिस्टर, खाता बनाएं | સાઇન અપ, રજિસ્ટર, ખાતું બનાવો
submit: submit | सबमिट, जमा करें, जमा करो | સબમિટ, જમા કરો | jama karo
apply: apply | अप्लाई, लागू करें | અપ્લાય, લાગુ કરો
download: download | डाउनलोड | ડાઉનલોડ
upload: upload | अपलोड | અપલોડ
attach: attach, attach files, attachment | अटैच, जोड़ें, फाइल जोड़ो | અટેચ, જોડો, ફાઇલ જોડો | file jodo
share: share | शेयर, साझा करें, बांटो | શેર, વહેંચો
play: play | प्ले, चलाएं, चलाओ, बजाओ | પ્લે, ચલાવો, વગાડો | chalao, bajao, vagado
pause: pause | पॉज, रोकें, रोको | પોઝ, રોકો | roko
like: like | लाइक, पसंद | લાઇક, પસંદ
subscribe: subscribe | सब्सक्राइब, सदस्यता लें | સબસ્ક્રાઇબ
reply: reply | रिप्लाई, जवाब दें, जवाब दो, उत्तर | રિપ્લાય, જવાબ આપો, જવાબ | jawab do, javab aapo
forward: forward | फॉरवर्ड, आगे भेजें | ફોરવર્ડ, આગળ મોકલો
compose: compose, new mail, new message | कंपोज, नया मेल, नया ईमेल, लिखें | કમ્પોઝ, નવો મેલ, નવો ઈમેલ
inbox: inbox | इनबॉक्स | ઇનબોક્સ
add: add | ऐड, जोड़ें, जोड़ो | એડ, ઉમેરો, જોડો | jodo, umero
select all: select all | सब चुनें, सब चुनो | બધું પસંદ કરો
browse: browse | ब्राउज़, चुनें | બ્રાઉઝ, પસંદ કરો
continue: continue | कंटिन्यू, जारी रखें, आगे बढ़ें | કન્ટિન્યૂ, ચાલુ રાખો, આગળ વધો | jaari rakho, aage badho
accept: accept, i agree, agree, allow | एक्सेप्ट, स्वीकार करें, मंजूर, सहमत, अनुमति दें | એક્સેપ્ટ, સ્વીકારો, મંજૂર, સહમત, પરવાનગી આપો
install: install | इंस्टॉल | ઇન્સ્ટોલ
update: update | अपडेट | અપડેટ
buy: buy, buy now | खरीदें, खरीदो | ખરીદો | kharido
add to cart: add to cart, add to bag | कार्ट में डालें, कार्ट में डालो | કાર્ટમાં ઉમેરો, કાર્ટમાં નાખો
pay: pay, pay now | पे, भुगतान करें, पैसे दो | પે, ચૂકવો, પૈસા આપો | bhugtan
name: name | नाम | નામ | naam, nam
photo: photo, photos, picture, image | फोटो, फ़ोटो, तस्वीर, चित्र | ફોટો, ફોટા, તસવીર, ચિત્ર | tasveer, tasvir
password: password | पासवर्ड | પાસવર્ડ
email: email, e-mail, mail | ईमेल, मेल | ઈમેલ, ઇમેઇલ, મેલ
message: message | मैसेज, संदेश | મેસેજ, સંદેશ | sandesh
minimize: minimize | मिनिमाइज, छोटा करो | મિનિમાઇઝ, નાનું કરો
maximize: maximize | मैक्सिमाइज, बड़ा करो | મેક્સિમાઇઝ, મોટું કરો
plus: plus, add | प्लस, जोड़, जोड़ो, धन | પ્લસ, સરવાળો, વત્તા | jod, vatta
minus: minus, subtract | माइनस, घटा, घटाओ | માઇનસ, બાદબાકી, ઓછા | ghata, ochha
multiply by: multiply by, multiply, times, into | गुणा, गुना, इंटू | ગુણાકાર, ગુણ્યા, ઇન્ટુ | guna, gunya
divide by: divide by, divide, divided by, by | भाग, भागा | ભાગાકાર, ભાગ્યા, ભાગ | bhaag, bhagya
equals: equals, equal, equal to, is equal to | बराबर, इक्वल | બરાબર, ઇક્વલ | barabar
clear: clear, clear all | क्लियर, साफ करो, मिटाओ | ક્લિયર, સાફ કરો | saaf
start: start, start menu, start button, windows button | स्टार्ट, शुरू | સ્ટાર્ટ, શરૂ
"""

_DIGITS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]

_BY_SPELLING: dict[str, list[str]] = {}
_BY_SOUND: dict[str, list[str]] = {}
for _line in _LABELS.strip().splitlines():
    _, _, _said = _line.partition(":")
    _groups = _said.split("|")
    _english = [e.strip() for e in _groups[0].split(",")]
    for _spelling in _english:
        _BY_SPELLING.setdefault(normalize(_spelling), []).extend(_english)
    for _group in _groups[1:]:
        for _spelling in _group.split(","):
            _key = " ".join(roman(w) for w in normalize(_spelling).split())
            _BY_SOUND.setdefault(_key, []).extend(_english)


def translations(phrase: str) -> list[str]:
    """The phrase itself, then English labels that mean the same."""
    plain = normalize(phrase)
    found = [plain]
    found += _BY_SPELLING.get(plain, [])
    found += _BY_SOUND.get(" ".join(roman(w) for w in plain.split()), [])
    number = parse_number(tokenize(plain)[1], script_of(plain))
    if number is not None and number >= 0:
        found.append(str(number))
        if number < 10:
            found.append(_DIGITS[number])  # Calculator names its keys "Five", not "5"
    return list(dict.fromkeys(found))
