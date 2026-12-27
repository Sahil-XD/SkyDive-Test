"""Everything Ishara says, in English, Hindi and Gujarati.

Hindi and Gujarati verbs show the speaker's gender. These lines are worded so
that Ishara never has one.
"""

from __future__ import annotations

from typing import Any

# key: (English, Hindi, Gujarati)
MESSAGES: dict[str, tuple[str, str, str]] = {
    # Apps and windows ------------------------------------------------------------------
    "opened": ("Opened {name}", "{name} खोल दिया", "{name} ખોલ્યું"),
    "opened_page_instead": ("{name} is not installed here, so its web page is open", "{name} यहाँ इंस्टॉल नहीं है, इसलिए उसका वेब पेज खोल दिया",
                            "{name} અહીં ઇન્સ્ટોલ નથી, એટલે તેનું વેબ પેજ ખોલ્યું"),
    "opening": ("Opening {name}", "{name} खुल रहा है", "{name} ખૂલી રહ્યું છે"),
    "already_open": ("{name} was already open", "{name} पहले से खुला था", "{name} પહેલેથી ખુલ્લું હતું"),
    "closed": ("Closed {name}", "{name} बंद कर दिया", "{name} બંધ કર્યું"),
    "closed_all": ("Closed {count} windows", "{count} विंडो बंद कर दीं", "{count} વિન્ડો બંધ કરી"),
    "closing_asks": ("{name} is asking something before it closes. Tell me which button to press",
                     "{name} बंद होने से पहले कुछ पूछ रहा है। बताइए कौन सा बटन दबाना है",
                     "{name} બંધ થતાં પહેલાં કંઈક પૂછે છે. કયું બટન દબાવવું તે કહો"),
    "switched": ("Switched to {name}", "{name} सामने है", "{name} સામે છે"),
    "minimized": ("Minimized {name}", "{name} छोटा कर दिया", "{name} નાનું કર્યું"),
    "maximized": ("Maximized {name}", "{name} बड़ा कर दिया", "{name} મોટું કર્યું"),
    "restored": ("Restored {name}", "{name} पहले जैसा कर दिया", "{name} પહેલાં જેવું કર્યું"),
    "snapped_left": ("Moved {name} to the left half", "{name} बाईं तरफ कर दिया", "{name} ડાબી બાજુ કર્યું"),
    "snapped_right": ("Moved {name} to the right half", "{name} दाईं तरफ कर दिया", "{name} જમણી બાજુ કર્યું"),
    "desktop_shown": ("Showing the desktop", "डेस्कटॉप सामने है", "ડેસ્કટોપ સામે છે"),
    "searching": ("Searching {site} for “{query}”", "{site} पर “{query}” खोज रहे हैं", "{site} પર “{query}” શોધું છું"),
    # Clicking and typing ------------------------------------------------------------------
    "clicked": ("Clicked {name}", "{name} पर क्लिक किया", "{name} પર ક્લિક કર્યું"),
    "double_clicked": ("Double-clicked {name}", "{name} पर डबल क्लिक किया", "{name} પર ડબલ ક્લિક કર્યું"),
    "right_clicked": ("Right-clicked {name}", "{name} पर राइट क्लिक किया", "{name} પર રાઇટ ક્લિક કર્યું"),
    "clicked_point": ("Clicked at that spot", "उस जगह क्लिक किया", "તે જગ્યાએ ક્લિક કર્યું"),
    "turned_on": ("Turned on {name}", "{name} चालू कर दिया", "{name} ચાલુ કર્યું"),
    "turned_off": ("Turned off {name}", "{name} बंद कर दिया", "{name} બંધ કર્યું"),
    "selected": ("Selected {name}", "{name} चुन लिया", "{name} પસંદ કર્યું"),
    "typed": ("Typed “{text}”", "“{text}” लिख दिया", "“{text}” લખ્યું"),
    "typed_into": ("Typed “{text}” in {name}", "{name} में “{text}” लिख दिया", "{name}માં “{text}” લખ્યું"),
    "cleared": ("Cleared the text", "सारा टेक्स्ट मिटा दिया", "બધું લખાણ ભૂંસી નાખ્યું"),
    "pressed": ("Pressed {keys}", "{keys} दबा दिया", "{keys} દબાવ્યું"),
    "scrolled_up": ("Scrolled up", "ऊपर किया", "ઉપર કર્યું"),
    "scrolled_down": ("Scrolled down", "नीचे किया", "નીચે કર્યું"),
    "scrolled_left": ("Scrolled left", "बाईं तरफ किया", "ડાબી બાજુ કર્યું"),
    "scrolled_right": ("Scrolled right", "दाईं तरफ किया", "જમણી બાજુ કર્યું"),
    "scrolled_top": ("At the top", "सबसे ऊपर", "સૌથી ઉપર"),
    "scrolled_bottom": ("At the bottom", "सबसे नीचे", "સૌથી નીચે"),
    "pointed": ("{name} is here", "{name} यहाँ है", "{name} અહીં છે"),
    "numbers_shown": ("Say a number to click it", "जिस पर क्लिक करना है उसका नंबर बोलिए", "જેના પર ક્લિક કરવું હોય તેનો નંબર બોલો"),
    "numbers_hidden": ("Numbers hidden", "नंबर हटा दिए", "નંબર હટાવ્યા"),
    # The computer ----------------------------------------------------------------------------
    "volume_set": ("Volume {level}%", "आवाज़ {level}%", "અવાજ {level}%"),
    "volume_up": ("Volume up", "आवाज़ बढ़ा दी", "અવાજ વધાર્યો"),
    "volume_down": ("Volume down", "आवाज़ कम कर दी", "અવાજ ઓછો કર્યો"),
    "muted": ("Sound off", "आवाज़ बंद कर दी", "અવાજ બંધ કર્યો"),
    "unmuted": ("Sound on", "आवाज़ चालू कर दी", "અવાજ ચાલુ કર્યો"),
    "brightness_set": ("Brightness {level}%", "ब्राइटनेस {level}%", "બ્રાઇટનેસ {level}%"),
    "media_play_pause": ("Play or pause", "चलाया या रोका", "ચલાવ્યું અથવા રોક્યું"),
    "media_next": ("Next track", "अगला गाना", "પછીનું ગીત"),
    "media_previous": ("Previous track", "पिछला गाना", "પાછલું ગીત"),
    "media_stop": ("Stopped playing", "गाना रोक दिया", "ગીત રોક્યું"),
    "settings_opened": ("Opened {page} settings", "{page} सेटिंग खोल दी", "{page} સેટિંગ ખોલ્યું"),
    "dark_on": ("Dark mode on", "डार्क मोड चालू कर दिया", "ડાર્ક મોડ ચાલુ કર્યો"),
    "dark_off": ("Dark mode off", "डार्क मोड बंद कर दिया", "ડાર્ક મોડ બંધ કર્યો"),
    "screenshot_saved": ("Saved a screenshot in Pictures as {name}", "स्क्रीनशॉट पिक्चर्स में {name} नाम से सेव हो गया",
                         "સ્ક્રીનશોટ પિક્ચર્સમાં {name} નામે સેવ થયો"),
    "power_lock": ("Locking", "लॉक कर रहे हैं", "લૉક કરું છું"),
    "power_sleep": ("Going to sleep", "स्लीप मोड में जा रहा है", "સ્લીપ મોડમાં જઈ રહ્યું છે"),
    "power_restart": ("Restarting in {seconds} seconds. Say undo to stop it",
                      "{seconds} सेकंड में रीस्टार्ट होगा। रोकने के लिए “वापस करो” बोलिए",
                      "{seconds} સેકન્ડમાં રીસ્ટાર્ટ થશે. રોકવા માટે “પાછું કરો” બોલો"),
    "power_shutdown": ("Shutting down in {seconds} seconds. Say undo to stop it",
                       "{seconds} सेकंड में बंद होगा। रोकने के लिए “वापस करो” बोलिए",
                       "{seconds} સેકન્ડમાં બંધ થશે. રોકવા માટે “પાછું કરો” બોલો"),
    "power_signout": ("Signing out", "साइन आउट कर रहे हैं", "સાઇન આઉટ કરું છું"),
    # Files ----------------------------------------------------------------------------------------
    "folder_created": ("Made the folder {name} in {where}", "{where} में {name} फोल्डर बना दिया", "{where}માં {name} ફોલ્ડર બનાવ્યું"),
    "renamed": ("Renamed {name} to {new_name}", "{name} का नाम {new_name} कर दिया", "{name}નું નામ {new_name} કર્યું"),
    "moved": ("Moved {name} to {where}", "{name} को {where} में डाल दिया", "{name} {where}માં મૂક્યું"),
    "deleted": ("Moved {name} to the Recycle Bin", "{name} रीसायकल बिन में डाल दिया", "{name} રિસાયકલ બિનમાં મૂક્યું"),
    # Answers ------------------------------------------------------------------------------------------
    "time": ("It is {time}", "अभी {time} बजे हैं", "અત્યારે {time} વાગ્યા છે"),
    "date": ("Today is {date}", "आज {date} है", "આજે {date} છે"),
    "battery": ("Battery {level}%", "बैटरी {level}% है", "બેટરી {level}% છે"),
    "battery_charging": ("Battery {level}%, charging", "बैटरी {level}% है और चार्ज हो रही है", "બેટરી {level}% છે અને ચાર્જ થઈ રહી છે"),
    "battery_none": ("This computer has no battery", "इस कंप्यूटर में बैटरी नहीं है", "આ કમ્પ્યુટરમાં બેટરી નથી"),
    "window": ("This is {name}", "यह {name} है", "આ {name} છે"),
    "window_none": ("No window is open", "कोई विंडो खुली नहीं है", "કોઈ વિન્ડો ખુલ્લી નથી"),
    "clipboard": ("You copied: {text}", "आपने यह कॉपी किया है: {text}", "તમે આ કોપી કર્યું છે: {text}"),
    "clipboard_empty": ("Nothing is copied", "कुछ कॉपी नहीं किया है", "કંઈ કોપી કર્યું નથી"),
    "screen": ("{name} is open. You can use {items}", "{name} खुला है। आप इनका इस्तेमाल कर सकते हैं: {items}",
               "{name} ખુલ્લું છે. તમે આ વાપરી શકો છો: {items}"),
    # Undo and routines ----------------------------------------------------------------------------------
    "sum": ("{sum} = {result}", "{sum} = {result}", "{sum} = {result}"),
    "storage": ("{free} GB of {total} GB are free", "{total} GB में से {free} GB जगह खाली है", "{total} GBમાંથી {free} GB જગ્યા ખાલી છે"),
    "reading": ("Reading: {text}", "पढ़कर सुनाया जा रहा है: {text}", "વાંચીને સંભળાવાય છે: {text}"),
    "nothing_to_read": ("I found no text to read here. Select some, and ask again", "यहाँ पढ़ने के लिए कुछ नहीं मिला। कुछ सिलेक्ट करके फिर बोलिए",
                        "અહીં વાંચવા માટે કંઈ મળ્યું નથી. કંઈક સિલેક્ટ કરીને ફરીથી કહો"),
    "message_ready": ("The message is ready in WhatsApp. Choose who gets it, then press Send", "मैसेज WhatsApp में तैयार है। किसे भेजना है वह चुनिए, फिर Send दबाइए",
                      "મેસેજ WhatsAppમાં તૈયાર છે. કોને મોકલવો છે તે પસંદ કરો, પછી Send દબાવો"),
    "message_ready_for": ("The message is ready in WhatsApp. Choose {name} there, then press Send", "मैसेज WhatsApp में तैयार है। वहाँ {name} चुनिए, फिर Send दबाइए",
                          "મેસેજ WhatsAppમાં તૈયાર છે. ત્યાં {name} પસંદ કરો, પછી Send દબાવો"),
    "ask_message": ("What should the message say?", "मैसेज में क्या लिखना है?", "મેસેજમાં શું લખવું છે?"),
    "store_searched": ("Here is “{name}” in the Microsoft Store. Check who made it before you install it", "Microsoft Store में “{name}” यह रहा। इंस्टॉल करने से पहले देखिए कि किसने बनाया है",
                       "Microsoft Storeમાં “{name}” આ રહ્યું. ઇન્સ્ટોલ કરતાં પહેલાં જુઓ કે કોણે બનાવ્યું છે"),
    "reminder_set": ("I will remind you {time}: {text}", "{time} याद दिलाया जाएगा: {text}", "{time} યાદ કરાવવામાં આવશે: {text}"),
    "timer_set": ("The alarm rings {time}", "{time} अलार्म बजेगा", "{time} એલાર્મ વાગશે"),
    "reminder_due": ("It is time: {text}", "समय हो गया: {text}", "સમય થઈ ગયો: {text}"),
    "timer_due": ("Time is up", "समय पूरा हुआ", "સમય પૂરો થયો"),
    "reminder_late": ("While Ishara was off, it was time for: {text}", "जब इशारा बंद था, तब इसका समय था: {text}", "જ્યારે ઇશારા બંધ હતું, ત્યારે આનો સમય હતો: {text}"),
    "reminders_list": ("Set: {items}", "ये लगे हैं: {items}", "આ મૂકેલાં છે: {items}"),
    "reminders_none": ("No timers or reminders are set", "कोई टाइमर या रिमाइंडर नहीं लगा है", "કોઈ ટાઇમર કે રિમાઇન્ડર મૂકેલું નથી"),
    "reminders_cancelled": ("Cancelled: {items}", "रद्द किया: {items}", "રદ કર્યું: {items}"),
    "bad_time": ("I did not understand the time. Say for example “in 10 minutes” or “at 6 pm”", "समय समझ नहीं आया। जैसे “10 मिनट बाद” या “शाम 6 बजे” बोलिए",
                 "સમય સમજાયો નહીં. જેમ કે “10 મિનિટ પછી” અથવા “સાંજે 6 વાગે” કહો"),
    "divide_by_zero": ("Nothing can be divided by zero", "शून्य से भाग नहीं दिया जा सकता", "શૂન્યથી ભાગાકાર થઈ શકતો નથી"),
    "saved_as": ("Saved as {name}", "{name} नाम से सेव कर दिया", "{name} નામથી સેવ કર્યું"),
    "save_asks": ("The Save window is asking something. Tell me which button to press", "सेव वाली विंडो कुछ पूछ रही है। बताइए कौन सा बटन दबाना है",
                  "સેવ કરવાની વિન્ડો કંઈક પૂછે છે. કયું બટન દબાવવું તે કહો"),
    "save_unsure": ("The Save window is closed, but it is not certain that “{name}” was saved. Please check", "सेव वाली विंडो बंद हो गई, पर “{name}” सेव हुआ या नहीं, यह पक्का नहीं है। एक बार देख लीजिए",
                    "સેવ કરવાની વિન્ડો બંધ થઈ ગઈ, પણ “{name}” સેવ થયું કે નહીં તે નક્કી નથી. એક વાર જોઈ લો"),
    "save_name_lost": ("The Save window did not take the name “{name}”. Type it there and press Save", "सेव वाली विंडो ने “{name}” नाम नहीं लिया। वहाँ नाम लिखकर सेव दबाइए",
                       "સેવ કરવાની વિન્ડોએ “{name}” નામ લીધું નહીં. ત્યાં નામ લખીને સેવ દબાવો"),
    "no_save_window": ("This program did not open a Save window", "इस प्रोग्राम ने सेव करने की विंडो नहीं खोली", "આ પ્રોગ્રામે સેવ કરવાની વિન્ડો ખોલી નહીં"),
    "bin_emptied": ("The Recycle Bin is empty now", "रीसायकल बिन अब खाली है", "રિસાયકલ બિન હવે ખાલી છે"),
    "bin_was_empty": ("The Recycle Bin was already empty", "रीसायकल बिन पहले से खाली था", "રિસાયકલ બિન પહેલેથી ખાલી હતું"),
    "power_shutdown_later": ("Shutting down {time}. Say “cancel the shutdown” to stop it", "{time} कंप्यूटर बंद होगा। रोकने के लिए “शटडाउन रद्द करो” बोलिए",
                             "{time} કમ્પ્યુટર બંધ થશે. રોકવા માટે “શટડાઉન રદ કરો” કહો"),
    "power_cancel": ("The computer stays on", "कंप्यूटर चालू रहेगा", "કમ્પ્યુટર ચાલુ રહેશે"),
    "nothing_to_cancel": ("No shutdown was planned", "कोई शटडाउन तय नहीं था", "કોઈ શટડાઉન નક્કી નહોતું"),
    "too_long": ("That is too long for one message", "यह एक मैसेज के लिए बहुत लंबा है", "આ એક મેસેજ માટે બહુ લાંબું છે"),
    "undone": ("Undone: {what}", "वापस कर दिया: {what}", "પાછું કર્યું: {what}"),
    "undone_many": ("Undid {count} steps", "{count} स्टेप वापस कर दिए", "{count} સ્ટેપ પાછાં કર્યાં"),
    "nothing_to_undo": ("There is nothing to undo", "वापस करने के लिए कुछ नहीं है", "પાછું કરવાનું કંઈ નથી"),
    "cannot_undo": ("This cannot be undone: {what}", "इसे वापस नहीं किया जा सकता: {what}", "આ પાછું થઈ શકે તેમ નથી: {what}"),
    "undo_changed": ("The text has changed since then, so I left it alone", "तब से टेक्स्ट बदल गया है, इसलिए उसे नहीं छेड़ा",
                     "ત્યાર પછી લખાણ બદલાઈ ગયું છે, એટલે તેને એમ જ રહેવા દીધું"),
    "nothing_to_repeat": ("There is nothing to repeat yet", "दोहराने के लिए अभी कुछ नहीं है", "ફરી કરવાનું હજી કંઈ નથી"),
    "routine_saved": ("Saved “{name}” with {count} steps. Say “run {name} routine” any time",
                      "“{name}” {count} स्टेप के साथ सेव हो गया। कभी भी “{name} रूटीन चलाओ” बोलिए",
                      "“{name}” {count} સ્ટેપ સાથે સેવ થયું. ગમે ત્યારે “{name} રૂટિન ચલાવો” બોલો"),
    "routine_nothing": ("There are no steps to save yet. Do something first", "सेव करने के लिए अभी कोई स्टेप नहीं है। पहले कुछ कीजिए",
                        "સેવ કરવા માટે હજી કોઈ સ્ટેપ નથી. પહેલાં કંઈક કરો"),
    "routine_running": ("Running “{name}”", "“{name}” चल रहा है", "“{name}” ચાલી રહ્યું છે"),
    "routine_done": ("Finished “{name}”", "“{name}” पूरा हुआ", "“{name}” પૂરું થયું"),
    "routine_deleted": ("Deleted the routine “{name}”", "“{name}” रूटीन हटा दिया", "“{name}” રૂટિન કાઢી નાખ્યું"),
    "routine_not_found": ("I don't have a routine called “{name}”", "“{name}” नाम का कोई रूटीन नहीं है", "“{name}” નામનું કોઈ રૂટિન નથી"),
    "recording_on": ("Recording. Everything you ask for now becomes part of the routine", "रिकॉर्डिंग चालू है। अब जो भी कहेंगे वह रूटीन में जुड़ेगा",
                     "રેકોર્ડિંગ ચાલુ છે. હવે જે કહેશો તે રૂટિનમાં ઉમેરાશે"),
    "recording_name": ("Recorded {count} steps. What should the routine be called?", "रिकॉर्डिंग हो गई: {count} स्टेप। रूटीन का नाम क्या रखें?",
                       "રેકોર્ડિંગ થઈ ગયું: {count} સ્ટેપ. રૂટિનનું નામ શું રાખવું?"),
    # Teaching ---------------------------------------------------------------------------------------------
    "teach_start": ("Let's do this together: {title}", "चलिए साथ में करते हैं: {title}", "ચાલો સાથે કરીએ: {title}"),
    "teach_done": ("Done! That is how to {title}", "हो गया! {title}: ऐसे करते हैं", "થઈ ગયું! {title}: આ રીતે થાય"),
    "teach_wrong": ("Not that one. Look for the ring of dots", "वह नहीं। बिंदुओं का घेरा देखिए", "એ નહીં. ટપકાંનું વર્તુળ જુઓ"),
    "teach_not_found": ("I can't see “{name}” yet. Open it, or say next", "“{name}” अभी दिख नहीं रहा। उसे खोलिए या “अगला” बोलिए",
                        "“{name}” હજી દેખાતું નથી. તેને ખોલો અથવા “આગળ” બોલો"),
    "teach_unknown": ("I don't have a lesson for that yet. Shall I look for a video about it?", "इसके लिए अभी कोई पाठ नहीं है। क्या इसका वीडियो खोजें?",
                      "આ માટે હજી કોઈ પાઠ નથી. શું તેનો વિડિયો શોધીએ?"),
    "teach_click": ("Click {name}", "{name} पर क्लिक कीजिए", "{name} પર ક્લિક કરો"),
    "teach_type": ("Type {text}", "{text} लिखिए", "{text} લખો"),
    # Conversation --------------------------------------------------------------------------------------------
    "stopped": ("Stopped", "रोक दिया", "રોક્યું"),
    "paused": ("Paused, because you moved the mouse", "आपने माउस हिलाया, इसलिए काम रुका हुआ है", "તમે માઉસ હલાવ્યું, એટલે કામ થોભાવ્યું છે"),
    "resumed": ("Carrying on", "आगे बढ़ रहे हैं", "કામ ફરી ચાલુ કર્યું"),
    "declined": ("OK, not done", "ठीक है, नहीं किया", "ઠીક છે, નથી કર્યું"),
    "no_answer": ("No answer, so it was not done", "जवाब नहीं मिला, इसलिए नहीं किया", "જવાબ ન મળ્યો, એટલે નથી કર્યું"),
    "language_set": ("I will answer in English", "अब जवाब हिंदी में मिलेंगे", "હવે જવાબ ગુજરાતીમાં મળશે"),
    "dictation_on": ("Dictation on. Say “stop dictation” to finish", "डिक्टेशन चालू है। बंद करने के लिए “डिक्टेशन बंद करो” बोलिए",
                     "ડિક્ટેશન ચાલુ છે. બંધ કરવા “ડિક્ટેશન બંધ કરો” બોલો"),
    "dictation_off": ("Dictation off", "डिक्टेशन बंद", "ડિક્ટેશન બંધ"),
    "said": ("{text}", "{text}", "{text}"),
    "page_shown": ("Here it is", "यह रहा", "આ રહ્યું"),
    "waited": ("Waited", "इंतज़ार किया", "રાહ જોઈ"),
    "not_understood": ("I didn't understand “{text}”. Say “help” to see what works", "“{text}” समझ नहीं आया। क्या-क्या बोल सकते हैं, यह देखने के लिए “मदद” बोलिए",
                       "“{text}” સમજાયું નહીં. શું શું બોલી શકાય તે જોવા “મદદ” બોલો"),
    "searched_instead": ("I can't answer that myself, so I looked it up on the web", "इसका जवाब मेरे पास नहीं है, इसलिए वेब पर खोजा है",
                         "આનો જવાબ મારી પાસે નથી, એટલે વેબ પર શોધ્યું છે"),
    "chat_hello": ("Hello. What should be done?", "नमस्ते। क्या करना है?", "નમસ્તે. શું કરવું છે?"),
    "chat_fine": ("All well, thank you. What should be done?", "सब ठीक है, धन्यवाद। क्या करना है?", "મજામાં, આભાર. શું કરવું છે?"),
    "chat_welcome": ("You are welcome", "आपका स्वागत है", "તમારું સ્વાગત છે"),
    "chat_who": ("I am Ishara, a program that operates this computer for you and can teach you to do it yourself. Say “help” to see what works",
                 "मेरा नाम इशारा है। इस कंप्यूटर के काम आपके कहने पर होते हैं, और उन्हें खुद करना भी सीखा जा सकता है। “मदद” बोलिए",
                 "મારું નામ ઇશારા છે. આ કમ્પ્યુટરનાં કામ તમારા કહેવાથી થાય છે, અને તે જાતે કરવાનું પણ શીખી શકાય છે. “મદદ” કહો"),
    "chat_bye": ("Goodbye", "फिर मिलेंगे", "આવજો"),
    "needs_ai": ("“{text}” needs an AI model. You can add one in Settings", "“{text}” के लिए AI मॉडल चाहिए। उसे सेटिंग में जोड़ सकते हैं",
                 "“{text}” માટે AI મોડેલ જોઈએ. તેને સેટિંગમાં ઉમેરી શકો છો"),
    "which_one": ("I found {count}. Which number?", "{count} मिले। कौन सा नंबर?", "{count} મળ્યાં. કયો નંબર?"),
    "did_you_mean": ("I couldn't find “{name}”. Did you mean {options}?", "“{name}” नहीं मिला। क्या आपका मतलब {options} था?",
                     "“{name}” મળ્યું નહીં. શું તમારો મતલબ {options} છે?"),
    # Asking first ----------------------------------------------------------------------------------------------
    "ask_send": ("Send this from {app}?", "{app} से यह भेजें?", "{app}માંથી આ મોકલીએ?"),
    "ask_delete": ("Delete {name}?", "{name} डिलीट करें?", "{name} ડિલીટ કરીએ?"),
    "ask_delete_forever": ("Delete this for good? It will not go to the Recycle Bin", "इसे हमेशा के लिए डिलीट करें? यह रीसायकल बिन में नहीं जाएगा",
                           "આને કાયમ માટે ડિલીટ કરીએ? તે રિસાયકલ બિનમાં નહીં જાય"),
    "ask_pay": ("“{name}” may spend money. Press it?", "“{name}” दबाने से पैसे खर्च हो सकते हैं। दबाएं?", "“{name}” દબાવવાથી પૈસા ખર્ચાઈ શકે છે. દબાવીએ?"),
    "ask_agree": ("“{name}” agrees to something or gives permission. Press it?", "“{name}” दबाने का मतलब है किसी बात के लिए हाँ कहना या अनुमति देना। दबाएं?",
                  "“{name}” દબાવવું એટલે કોઈ વાતની હા પાડવી કે મંજૂરી આપવી. દબાવીએ?"),
    "ask_lose_work": ("“{name}” may throw away work. Press it?", "“{name}” दबाने से आपका काम मिट सकता है। दबाएं?", "“{name}” દબાવવાથી તમારું કામ જતું રહી શકે છે. દબાવીએ?"),
    "ask_shutdown": ("Shut down the computer?", "कंप्यूटर बंद करें?", "કમ્પ્યુટર બંધ કરીએ?"),
    "ask_shutdown_later": ("Shut down the computer {time}?", "{time} कंप्यूटर बंद करें?", "{time} કમ્પ્યુટર બંધ કરીએ?"),
    "ask_empty_bin": ("Delete everything in the Recycle Bin for good?", "रीसायकल बिन में जो कुछ है उसे हमेशा के लिए डिलीट करें?", "રિસાયકલ બિનમાં જે કંઈ છે તે હંમેશ માટે ડિલીટ કરીએ?"),
    "ask_write_message": ("Put this message into WhatsApp? “{text}”", "यह मैसेज WhatsApp में डालें? “{text}”", "આ મેસેજ WhatsAppમાં મૂકીએ? “{text}”"),
    "ask_restart": ("Restart the computer?", "कंप्यूटर रीस्टार्ट करें?", "કમ્પ્યુટર રીસ્ટાર્ટ કરીએ?"),
    "ask_signout": ("Sign out? Open programs will close", "साइन आउट करें? खुले प्रोग्राम बंद हो जाएंगे", "સાઇન આઉટ કરીએ? ખુલ્લા પ્રોગ્રામ બંધ થઈ જશે"),
    "ask_close_all": ("Close all {count} windows?", "सभी {count} विंडो बंद करें?", "બધી {count} વિન્ડો બંધ કરીએ?"),
    "ask_command": ("Run this command? {text}", "यह कमांड चलाएं? {text}", "આ કમાન્ડ ચલાવીએ? {text}"),
    "ask_password": ("This is a password box. Type into it anyway?", "यह पासवर्ड का बॉक्स है। फिर भी लिखें?", "આ પાસવર્ડનું બોક્સ છે. છતાં લખીએ?"),
    "ask_address": ("The AI wants to open the website {host}. Allow it? Full address: {url}",
                    "AI {host} वेबसाइट खोलना चाहता है। अनुमति दें? पूरा पता: {url}",
                    "AI {host} વેબસાઇટ ખોલવા માગે છે. મંજૂરી આપીએ? આખું એડ્રેસ: {url}"),
    "ask_press_delete": ("“{name}” may delete something. Press it?", "“{name}” दबाने से कुछ डिलीट हो सकता है। दबाएं?",
                         "“{name}” દબાવવાથી કંઈક ડિલીટ થઈ શકે છે. દબાવીએ?"),
    "ask_press_power": ("“{name}” closes all programs. Press it?", "“{name}” दबाने से सारे प्रोग्राम बंद हो जाएंगे। दबाएं?",
                        "“{name}” દબાવવાથી બધા પ્રોગ્રામ બંધ થઈ જશે. દબાવીએ?"),
    "ask_unknown_button": ("This button has no name that I can read. Press it?", "इस बटन का कोई नाम नहीं मिला। दबाएं?",
                           "આ બટનનું કોઈ નામ મળ્યું નથી. દબાવીએ?"),
    "ask_unknown_spot": ("Nothing at this spot has a name. Click there anyway?", "इस जगह किसी चीज़ का नाम नहीं मिला। फिर भी क्लिक करें?",
                         "આ જગ્યાએ કોઈ વસ્તુનું નામ મળ્યું નથી. તો પણ ક્લિક કરીએ?"),
    "ask_dialog": ("The screen asks: “{text}” Press “{name}”?", "स्क्रीन पर पूछा गया है: “{text}” “{name}” दबाएं?",
                   "સ્ક્રીન પર પૂછ્યું છે: “{text}” “{name}” દબાવીએ?"),
    "ask_keys": ("The AI wants to press {keys}. Allow it?", "AI {keys} दबाना चाहता है। अनुमति दें?", "AI {keys} દબાવવા માગે છે. મંજૂરી આપીએ?"),
    "ask_write_page": ("The AI wants to write on the web page “{app}”: “{text}” Allow it there for this request?",
                       "AI वेब पेज “{app}” पर यह लिखना चाहता है: “{text}” इस काम के लिए अनुमति दें?",
                       "AI વેબ પેજ “{app}” પર આ લખવા માગે છે: “{text}” આ કામ માટે મંજૂરી આપીએ?"),
    "ask_submit": ("Enter may send this form on “{app}”. Press it?", "Enter दबाने से “{app}” पर यह फॉर्म भेजा जा सकता है। दबाएं?",
                   "Enter દબાવવાથી “{app}” પર આ ફોર્મ મોકલાઈ શકે છે. દબાવીએ?"),
    "ask_open_program": ("“{name}” is not an ordinary document. Opening it can start a program. Open it?",
                         "“{name}” कोई साधारण डॉक्यूमेंट नहीं है। इसे खोलने से प्रोग्राम चल सकता है। खोलें?",
                         "“{name}” સાદું ડોક્યુમેન્ટ નથી. તેને ખોલવાથી પ્રોગ્રામ ચાલી શકે છે. ખોલીએ?"),
    "ask_delete_folder": ("Delete the folder {name} with {count} things in it?", "{name} फोल्डर और उसमें रखी {count} चीज़ें डिलीट करें?",
                          "{name} ફોલ્ડર અને તેમાંની {count} વસ્તુઓ ડિલીટ કરીએ?"),
    "ask_delete_many": ("Press Delete {count} times?", "Delete {count} बार दबाएं?", "Delete {count} વાર દબાવીએ?"),
    "ask_delete_selected": ("Delete what is selected?", "जो सिलेक्ट किया हुआ है उसे डिलीट करें?", "જે સિલેક્ટ કર્યું છે તે ડિલીટ કરીએ?"),
    "ask_every_step": ("Next step: {what}. Go ahead?", "अगला स्टेप: {what}। करें?", "પછીનું સ્ટેપ: {what}. કરીએ?"),
    "ask_routine_delete": ("Delete the routine “{name}”?", "“{name}” रूटीन हटाएं?", "“{name}” રૂટિન કાઢી નાખીએ?"),
    "ask_share_screen": ("The AI asks to see a picture of your screen. Send it to {provider}?", "AI आपकी स्क्रीन की तस्वीर देखना चाहता है। {provider} को भेजें?",
                         "AI તમારી સ્ક્રીનનો ફોટો જોવા માગે છે. {provider}ને મોકલીએ?"),
    # Refusals -----------------------------------------------------------------------------------------------------
    "blocked_password": ("The AI may not type into password boxes. Please type it yourself", "AI को पासवर्ड लिखने की अनुमति नहीं है। कृपया खुद लिखिए",
                         "AIને પાસવર્ડ લખવાની મંજૂરી નથી. કૃપા કરીને જાતે લખો"),
    "blocked_command": ("That command could damage the computer, so it was not run", "इस कमांड से कंप्यूटर को नुकसान हो सकता है, इसलिए नहीं चलाया",
                        "આ કમાન્ડથી કમ્પ્યુટરને નુકસાન થઈ શકે છે, એટલે ચલાવ્યો નથી"),
    "blocked_security": ("The AI may not change security settings", "AI को सुरक्षा सेटिंग बदलने की अनुमति नहीं है", "AIને સુરક્ષા સેટિંગ બદલવાની મંજૂરી નથી"),
    "blocked_address": ("That is not a safe web address, so it was not opened", "यह वेब पता सुरक्षित नहीं है, इसलिए नहीं खोला",
                        "આ વેબ એડ્રેસ સુરક્ષિત નથી, એટલે ખોલ્યું નથી"),
    "blocked_address_bar": ("The AI may not type in the browser's address bar", "AI को ब्राउज़र के एड्रेस बार में लिखने की अनुमति नहीं है",
                            "AIને બ્રાઉઝરના એડ્રેસ બારમાં લખવાની મંજૂરી નથી"),
    "blocked_place": ("The AI may not do anything here, because commands can be run in this place",
                      "AI को यहाँ कुछ करने की अनुमति नहीं है, क्योंकि यहाँ कमांड चल सकते हैं",
                      "AIને અહીં કંઈ કરવાની મંજૂરી નથી, કારણ કે અહીં કમાન્ડ ચાલી શકે છે"),
    "blocked_keys": ("The AI may not press {keys}", "AI को {keys} दबाने की अनुमति नहीं है", "AIને {keys} દબાવવાની મંજૂરી નથી"),
    "blocked_program": ("The AI may not save or rename files as programs", "AI को प्रोग्राम वाली फाइल बनाने की अनुमति नहीं है",
                        "AIને પ્રોગ્રામ ફાઇલ બનાવવાની મંજૂરી નથી"),
    "changed_meanwhile": ("Something else came to the front while I was asking, so nothing was done. Please say it again",
                          "पूछते समय सामने कुछ और आ गया, इसलिए कुछ नहीं किया। फिर से बोलिए",
                          "પૂછતી વખતે સામે બીજું કંઈક આવી ગયું, એટલે કંઈ કર્યું નથી. ફરીથી કહો"),
    "say_yes_clearly": ("I am not sure I heard that right. Please say yes or no again, or press a button",
                        "ठीक से सुनाई नहीं दिया। फिर से हाँ या नहीं बोलिए, या बटन दबाइए",
                        "બરાબર સંભળાયું નહીં. ફરીથી હા કે ના કહો, અથવા બટન દબાવો"),
    "ai_asks": ("The AI asks: {text}", "AI पूछ रहा है: {text}", "AI પૂછે છે: {text}"),
    # Problems -------------------------------------------------------------------------------------------------------
    "app_not_found": ("I couldn't find an app called {name}", "{name} नाम का कोई ऐप नहीं मिला", "{name} નામની કોઈ એપ મળી નહીં"),
    "target_not_found": ("I couldn't find “{name}” on the screen", "स्क्रीन पर “{name}” नहीं मिला", "સ્ક્રીન પર “{name}” મળ્યું નહીં"),
    "number_not_found": ("There is no number {name} on the screen", "स्क्रीन पर नंबर {name} नहीं है", "સ્ક્રીન પર નંબર {name} નથી"),
    "window_not_found": ("{name} is not open", "{name} खुला नहीं है", "{name} ખુલ્લું નથી"),
    "no_window": ("No window is open", "कोई विंडो खुली नहीं है", "કોઈ વિન્ડો ખુલ્લી નથી"),
    "window_gone": ("{name} is no longer open", "{name} अब खुला नहीं है", "{name} હવે ખુલ્લું નથી"),
    "file_not_found": ("I couldn't find a file called {name}", "{name} नाम की फाइल नहीं मिली", "{name} નામની ફાઇલ મળી નહીં"),
    "folder_not_found": ("I couldn't find a folder called {name}", "{name} नाम का फोल्डर नहीं मिला", "{name} નામનું ફોલ્ડર મળ્યું નહીં"),
    "several_files": ("Several files match {name}: {options}. Please say the full name", "{name} नाम की कई फाइलें हैं: {options}। पूरा नाम बोलिए",
                      "{name} નામની ઘણી ફાઇલો છે: {options}. આખું નામ બોલો"),
    "already_exists": ("{name} already exists there", "{name} वहाँ पहले से है", "{name} ત્યાં પહેલેથી છે"),
    "bad_name": ("Windows does not allow the name {name}", "Windows में {name} नाम नहीं रखा जा सकता", "Windowsમાં {name} નામ રાખી શકાતું નથી"),
    "no_text_box": ("Click where you want to type first", "पहले वहाँ क्लिक कीजिए जहाँ लिखना है", "પહેલાં જ્યાં લખવું હોય ત્યાં ક્લિક કરો"),
    "no_speaker": ("No speaker or headphones found", "स्पीकर या हेडफोन नहीं मिला", "સ્પીકર કે હેડફોન મળ્યા નહીં"),
    "no_microphone": ("No microphone found. Connect one, or type instead", "माइक नहीं मिला। माइक लगाइए, या लिखकर बताइए",
                      "માઇક મળ્યું નહીં. માઇક લગાવો, અથવા લખીને કહો"),
    "microphone_silent": ("The microphone gives no sound. In Windows Settings, open Privacy, then Microphone, and allow desktop apps",
                          "माइक से कोई आवाज़ नहीं आ रही। Windows की सेटिंग में Privacy, फिर Microphone खोलिए और डेस्कटॉप ऐप्स को अनुमति दीजिए",
                          "માઇકમાંથી કોઈ અવાજ આવતો નથી. Windowsના સેટિંગમાં Privacy, પછી Microphone ખોલો અને ડેસ્કટોપ એપ્સને પરવાનગી આપો"),
    "hands_free_needs_speech": ("To listen for “computer”, download a language first, under Settings",
                                "“कंप्यूटर” सुनने के लिए पहले सेटिंग में कोई भाषा डाउनलोड कीजिए",
                                "“કમ્પ્યુટર” સાંભળવા માટે પહેલાં સેટિંગમાં કોઈ ભાષા ડાઉનલોડ કરો"),
    "no_brightness": ("This screen's brightness can't be changed from Windows", "इस स्क्रीन की ब्राइटनेस Windows से नहीं बदल सकती",
                      "આ સ્ક્રીનની બ્રાઇટનેસ Windowsથી બદલી શકાતી નથી"),
    "input_blocked": ("Windows blocked this. The program may be running as administrator", "Windows ने इसे रोक दिया। शायद वह प्रोग्राम एडमिनिस्ट्रेटर के रूप में चल रहा है",
                      "Windowsએ આ રોક્યું. કદાચ તે પ્રોગ્રામ એડમિનિસ્ટ્રેટર તરીકે ચાલે છે"),
    "cannot_open": ("{name} could not be opened", "{name} नहीं खुल पाया", "{name} ખૂલી શક્યું નહીં"),
    "cannot_activate": ("Windows would not bring {name} to the front. Click it once", "{name} सामने नहीं आ पाया। उस पर एक बार क्लिक कीजिए",
                        "{name} આગળ આવી શક્યું નહીં. તેના પર એક વાર ક્લિક કરો"),
    "cannot_delete": ("{name} could not be deleted. It may be open somewhere", "{name} डिलीट नहीं हो पाया। शायद वह कहीं खुला है", "{name} ડિલીટ થઈ શક્યું નહીં. કદાચ તે ક્યાંક ખુલ્લું છે"),
    "cannot_save": ("{name} could not be saved", "{name} सेव नहीं हो पाया", "{name} સેવ થઈ શક્યું નહીં"),
    "clipboard_busy": ("Another program is using the clipboard. Try again", "क्लिपबोर्ड कोई और प्रोग्राम इस्तेमाल कर रहा है। फिर कोशिश कीजिए",
                       "ક્લિપબોર્ડ બીજો પ્રોગ્રામ વાપરી રહ્યો છે. ફરી પ્રયત્ન કરો"),
    "unknown_key": ("There is no key called {name}", "कीबोर्ड पर {name} नाम का कोई बटन नहीं है", "{name} નામની કોઈ કી નથી"),
    "unknown_page": ("I don't know a settings page called {name}", "{name} नाम की सेटिंग नहीं मिली", "{name} નામનું સેટિંગ મળ્યું નહીં"),
    "text_lost": ("“{text}” did not arrive in this program. Click where it should go and try again", "“{text}” इस प्रोग्राम में नहीं पहुँचा। जहाँ लिखना है वहाँ क्लिक करके फिर कोशिश कीजिए",
                  "“{text}” આ પ્રોગ્રામમાં પહોંચ્યું નહીં. જ્યાં લખવું છે ત્યાં ક્લિક કરીને ફરી પ્રયત્ન કરો"),
    "not_a_box": ("{name} is not something to type in", "{name} में लिखा नहीं जा सकता", "{name}માં લખી શકાતું નથી"),
    "failed": ("That didn't work. The details are in the log", "यह नहीं हो पाया। जानकारी लॉग में है", "આ થઈ શક્યું નહીં. વિગતો લોગમાં છે"),
    # AI -------------------------------------------------------------------------------------------------------------------
    "ai_thinking": ("Thinking", "सोच रहे हैं", "વિચારું છું"),
    "ai_bad_key": ("{provider} did not accept the key. Check it in Settings", "{provider} पर यह API key नहीं चली। सेटिंग में जाँचिए", "{provider}એ કી સ્વીકારી નહીં. સેટિંગમાં તપાસો"),
    "ai_no_credit": ("The {provider} account has no credit left", "{provider} के खाते में क्रेडिट खत्म हो गया है", "{provider}ના ખાતામાં ક્રેડિટ પૂરી થઈ ગઈ છે"),
    "ai_busy": ("{provider} asks us to slow down. Try again in {seconds} seconds", "{provider} अभी व्यस्त है। {seconds} सेकंड बाद कोशिश कीजिए",
                "{provider} અત્યારે વ્યસ્ત છે. {seconds} સેકન્ડ પછી પ્રયત્ન કરો"),
    "ai_offline": ("Could not reach {provider}. Check the internet connection", "{provider} से संपर्क नहीं हो पाया। इंटरनेट जाँचिए", "{provider}નો સંપર્ક થઈ શક્યો નહીં. ઇન્ટરનેટ તપાસો"),
    "ai_not_private": ("The address of {provider} must begin with https://, or others on the network could read everything",
                       "{provider} का पता https:// से शुरू होना चाहिए, नहीं तो नेटवर्क पर दूसरे लोग सब कुछ पढ़ सकते हैं",
                       "{provider}નું એડ્રેસ https:// થી શરૂ થવું જોઈએ, નહીં તો નેટવર્ક પર બીજા લોકો બધું વાંચી શકે છે"),
    "ai_not_running": ("{provider} is not running on this computer", "इस कंप्यूटर पर {provider} चालू नहीं है", "આ કમ્પ્યુટર પર {provider} ચાલુ નથી"),
    "ai_slow": ("{provider} did not answer in time. Try again", "{provider} से समय पर जवाब नहीं आया। फिर कोशिश कीजिए", "{provider} તરફથી સમયસર જવાબ આવ્યો નહીં. ફરી પ્રયત્ન કરો"),
    "ai_slow_local": ("The model took too long. A smaller one, such as lfm3:1.7b, is faster", "मॉडल ने बहुत देर लगाई। छोटा मॉडल, जैसे lfm3:1.7b, तेज़ चलता है",
                      "મોડેલને બહુ વાર લાગી. નાનું મોડેલ, જેમ કે lfm3:1.7b, ઝડપી છે"),
    "ai_no_tools": ("The model {model} can only chat, not operate a computer. Choose another in Settings, such as qwen3.5:4b",
                    "{model} मॉडल सिर्फ़ बातचीत कर सकता है, कंप्यूटर नहीं चला सकता। सेटिंग में दूसरा चुनिए, जैसे qwen3.5:4b",
                    "{model} મોડેલ ફક્ત વાતચીત કરી શકે છે, કમ્પ્યુટર ચલાવી શકતું નથી. સેટિંગમાં બીજું પસંદ કરો, જેમ કે qwen3.5:4b"),
    "ai_no_model": ("{provider} does not have the model {model}. Choose another in Settings", "{provider} के पास {model} मॉडल नहीं है। सेटिंग में दूसरा चुनिए",
                    "{provider} પાસે {model} મોડેલ નથી. સેટિંગમાં બીજું પસંદ કરો"),
    "ai_refused": ("{provider} declined this request", "{provider} ने यह काम करने से मना कर दिया", "{provider}એ આ કામ કરવાની ના પાડી"),
    "ai_error": ("{provider} had a problem: {text}", "{provider} में समस्या आई: {text}", "{provider}માં સમસ્યા આવી: {text}"),
    "ai_too_long": ("This is taking too many steps, so I stopped", "इसमें बहुत ज़्यादा स्टेप लग रहे थे, इसलिए रोक दिया", "આમાં ઘણાં બધાં સ્ટેપ થઈ રહ્યાં હતાં, એટલે રોક્યું"),
}

LANGUAGES = ("en", "hi", "gu")

FOLDER_NAMES = {
    "desktop": ("Desktop", "डेस्कटॉप", "ડેસ્કટોપ"), "documents": ("Documents", "डॉक्यूमेंट्स", "ડોક્યુમેન્ટ્સ"),
    "downloads": ("Downloads", "डाउनलोड्स", "ડાઉનલોડ્સ"), "pictures": ("Pictures", "पिक्चर्स", "પિક્ચર્સ"),
    "music": ("Music", "म्यूज़िक", "મ્યુઝિક"), "videos": ("Videos", "वीडियो", "વિડિયો"),
}


def reply(key: str, language: str, **details: Any) -> str:
    """A message in the given language, with its blanks filled in."""
    options = MESSAGES.get(key) or MESSAGES["failed"]
    text = options[LANGUAGES.index(language) if language in LANGUAGES else 0]
    try:
        return text.format(**details)
    except (KeyError, IndexError):
        return text


def folder_name(name: str, language: str) -> str:
    names = FOLDER_NAMES.get(name)
    return names[LANGUAGES.index(language)] if names and language in LANGUAGES else name


_MONTHS = {
    "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
    "hi": ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"],
    "gu": ["જાન્યુઆરી", "ફેબ્રુઆરી", "માર્ચ", "એપ્રિલ", "મે", "જૂન", "જુલાઈ", "ઑગસ્ટ", "સપ્ટેમ્બર", "ઑક્ટોબર", "નવેમ્બર", "ડિસેમ્બર"],
}
_DAYS = {
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
    "hi": ["सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार"],
    "gu": ["સોમવાર", "મંગળવાર", "બુધવાર", "ગુરુવાર", "શુક્રવાર", "શનિવાર", "રવિવાર"],
}


def say_date(moment: Any, language: str) -> str:
    language = language if language in LANGUAGES else "en"
    day, month = _DAYS[language][moment.weekday()], _MONTHS[language][moment.month - 1]
    return f"{day}, {moment.day} {month} {moment.year}"


def say_time(moment: Any, language: str) -> str:
    hour = moment.hour % 12 or 12
    if language == "en":
        return f"{hour}:{moment.minute:02d} {'AM' if moment.hour < 12 else 'PM'}"
    return f"{hour}:{moment.minute:02d}"


_PARTS_OF_DAY = {  # until which hour, and what it is called
    "hi": ((4, "रात"), (12, "सुबह"), (16, "दोपहर"), (20, "शाम"), (24, "रात")),
    "gu": ((4, "રાત્રે"), (12, "સવારે"), (16, "બપોરે"), (20, "સાંજે"), (24, "રાત્રે")),
}


def say_when(moment: Any, now: Any, language: str) -> str:
    """ "at 5:30 PM", "tomorrow at 7:00 AM", "कल सुबह 7:00 बजे"."""
    days = (moment.date() - now.date()).days
    if language == "en":
        day = "" if days == 0 else "tomorrow " if days == 1 else f"on {moment.day} {_MONTHS['en'][moment.month - 1]} "
        return f"{day}at {say_time(moment, 'en')}"
    language = language if language in LANGUAGES else "hi"
    part = next(name for until, name in _PARTS_OF_DAY[language] if moment.hour < until)
    day = "" if days == 0 else {"hi": "कल ", "gu": "કાલે "}[language] if days == 1 else f"{moment.day} {_MONTHS[language][moment.month - 1]} "
    return f"{day}{part} {say_time(moment, language)} {'बजे' if language == 'hi' else 'વાગે'}"
