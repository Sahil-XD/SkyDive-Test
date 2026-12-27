"""Write down what people are likely to say, one list per language, for the speech recogniser.

    python tools/build_speech_phrases.py FOLDER_WITH_THE_THREE_VOSK_MODELS [en] [hi] [gu]

The phrases come from three places: the examples in the rules and in the practice
phrases, the patterns of the rules themselves, and both of these again with other
names filled in. Only words that the speech model knows are used, in its own
spelling, and only phrases that the command parser understands.
"""

from __future__ import annotations

import json
import random
import re
import struct
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ishara.core.lessons import LESSONS
from ishara.language import grammar, labels, names, numbers, quick
from ishara.language.parser import parse
from ishara.language.patterns import Maybe, Pattern, Slot, Words
from ishara.language.text import normalize, script_of
from ishara.voice.models import MODELS
from ishara.voice.phrases import RESPELLED
from tools.score_parser import all_rows, is_exam

LANGUAGES = ("en", "hi", "gu")
PER_RULE, PER_TEMPLATE = 26, 10

# Things to fill in where a rule accepts any words. The free recogniser supplies the
# real ones, but common ones are worth expecting.
QUERIES = {
    "en": "cricket score, weather, today's weather, news, latest news, train ticket, exam result, old songs, new songs, hindi songs, "
          "gujarati songs, recipe, math formula, python tutorial, laptop price, mobile phone, movie, funny video, map of india, "
          "biology notes, prime minister of india, how to make tea, bus time, gold price, live match",
    "hi": "मौसम, आज का मौसम, क्रिकेट स्कोर, समाचार, ताजा खबर, ट्रेन टिकट, परीक्षा का रिजल्ट, पुराने गाने, नए गाने, हिंदी गाने, "
          "गुजराती गाने, खाना बनाने की रेसिपी, गणित के सवाल, लैपटॉप की कीमत, मोबाइल, फिल्म, कॉमेडी वीडियो, भारत का नक्शा, "
          "सोने का भाव, चाय बनाने का तरीका, लाइव मैच, अरिजीत सिंह के गाने",
    "gu": "હવામાન, આજનું હવામાન, ક્રિકેટ સ્કોર, સમાચાર, તાજા સમાચાર, ટ્રેન ટિકિટ, પરીક્ષાનું પરિણામ, જૂના ગીતો, નવા ગીતો, હિન્દી ગીતો, "
          "ગુજરાતી ગીતો, ગરબા, રસોઈની રેસીપી, ગણિતના દાખલા, લેપટોપની કિંમત, મોબાઇલ, ફિલ્મ, કોમેડી વીડિયો, ભારતનો નકશો, "
          "સોનાનો ભાવ, ચા બનાવવાની રીત, લાઇવ મેચ, ભજન",
}
WRITING = {
    "en": "hello, hello world, good morning, thank you, i will be late, happy birthday, how are you, my name is, see you tomorrow, "
          "please call me, i am coming, meeting at five, dear sir, good night",
    "hi": "नमस्ते, नमस्ते दुनिया, हैलो, धन्यवाद, मैं देर से आऊंगा, जन्मदिन मुबारक हो, आप कैसे हैं, मेरा नाम है, कल मिलते हैं, "
          "मुझे फोन करना, मैं आ रहा हूं, सुप्रभात, शुभ रात्रि, क्या हाल है",
    "gu": "નમસ્તે, નમસ્કાર, હેલો, આભાર, હું મોડો આવીશ, જન્મદિવસની શુભેચ્છા, કેમ છો, મારું નામ છે, કાલે મળીએ, મને ફોન કરજો, "
          "હું આવું છું, સુપ્રભાત, શુભ રાત્રિ, શું ચાલે છે",
}
THINGS = {
    "en": "resume, project, college, notes, report, photos, assignment, homework, test, data, bill, invoice, school, work, final report",
    "hi": "रिज्यूम, प्रोजेक्ट, कॉलेज, नोट्स, रिपोर्ट, फोटो, असाइनमेंट, होमवर्क, टेस्ट, डाटा, बिल, स्कूल, काम, पढ़ाई",
    "gu": "રિઝ્યુમ, પ્રોજેક્ટ, કૉલેજ, નોટ્સ, રિપોર્ટ, ફોટા, અસાઇનમેન્ટ, હોમવર્ક, ટેસ્ટ, ડેટા, બિલ, સ્કૂલ, કામ, અભ્યાસ",
}
ROUTINES = {"en": "morning, study, work, college, evening, project, music", "hi": "सुबह, पढ़ाई, काम, कॉलेज, शाम, प्रोजेक्ट",
            "gu": "સવાર, અભ્યાસ, કામ, કૉલેજ, સાંજ, પ્રોજેક્ટ"}
PEOPLE = {"en": "mummy, papa, mom, dad, my brother, my sister, my friend, rahul, priya, amit", "hi": "मम्मी, पापा, भाई, दीदी, दोस्त, राहुल, प्रिया, अमित, सर",
          "gu": "મમ્મી, પપ્પા, ભાઈ, બહેન, મિત્ર, રાહુલ, પ્રિયા, અમિત, સર"}
MESSAGES = {"en": "hello, good morning, i will be late, i have reached, happy birthday, call me, where are you, thank you, i am coming",
            "hi": "नमस्ते, मैं देर से आऊंगा, मैं पहुंच गया, जन्मदिन मुबारक, मुझे फोन करो, मैं आ रहा हूं, आप कहां हो, धन्यवाद",
            "gu": "કેમ છો, હું મોડો આવીશ, હું પહોંચી ગયો, મને ફોન કરો, હું આવું છું, તમે ક્યાં છો, આભાર"}
REMINDERS = {"en": "call mummy, drink water, submit the assignment, take medicine, study, pay the fees, go to class, charge the phone",
             "hi": "दवाई लेना, पानी पीना, मम्मी को फोन करना, पढ़ाई करना, फीस भरना, क्लास जाना, काम करना",
             "gu": "દવા લેવાનું, પાણી પીવાનું, મમ્મીને ફોન કરવાનું, ભણવાનું, ફી ભરવાનું, ક્લાસમાં જવાનું, કામ કરવાનું"}
# {} is a number. The first list is for durations, the second for times of day, the third for sums.
AMOUNTS = {"en": ("{} minutes, {} minutes, {} seconds, {} hours, one hour, one minute, half an hour, an hour", "{} a m, {} p m, {} o'clock, {} in the morning, {} in the evening",
                  "{} times {}, {} plus {}, {} minus {}, {} divided by {}, {} percent of {}, {} into {}"),
           "hi": ("{} मिनट, {} मिनट, {} सेकंड, {} घंटे, एक घंटे, एक मिनट, आधे घंटे, डेढ़ घंटे", "सुबह {} बजे, शाम {} बजे, रात {} बजे, {} बजे, कल सुबह {} बजे",
                  "{} गुणा {}, {} प्लस {}, {} माइनस {}, {} भाग {}, {} जोड़ {}, {} का {} प्रतिशत, {} का {} परसेंट"),
           "gu": ("{} મિનિટ, {} મિનિટ, {} સેકન્ડ, {} કલાક, એક કલાક, એક મિનિટ, અડધા કલાક, દોઢ કલાક", "સવારે {} વાગે, સાંજે {} વાગે, રાત્રે {} વાગે, {} વાગે, કાલે સવારે {} વાગે",
                  "{} ગુણ્યા {}, {} વત્તા {}, {} ઓછા {}, {} ભાગ્યા {}, {} પ્લસ {}, {} ના {} ટકા")}
MENUS = {"en": "file, edit, view, insert, format, tools, help, start", "hi": "फाइल, एडिट, व्यू, इन्सर्ट, फॉर्मेट, हेल्प, स्टार्ट",
         "gu": "ફાઇલ, એડિટ, વ્યૂ, ઇન્સર્ટ, ફોર્મેટ, હેલ્પ, સ્ટાર્ટ"}
CONTROLS = {"en": "first, second, third, link, button, video, photo, picture, result, tab, option, search box, name box",
            "hi": "लिंक, बटन, वीडियो, फोटो, रिजल्ट, टैब, ऑप्शन, सर्च बॉक्स", "gu": "લિંક, બટન, વિડિયો, ફોટો, રિઝલ્ટ, ટેબ, ઓપ્શન, સર્ચ બોક્સ"}
WAKE = {"en": ["computer"], "hi": ["कंप्यूटर", "कम्प्यूटर", "इशारा"], "gu": ["કમ્પ્યુટર", "કોમ્પ્યુટર", "ઇશારા"]}


def split(text: str) -> list[str]:
    return [part.strip() for part in text.split(",") if part.strip()]


def vocabulary(model: Path) -> list[str]:
    """The words a model knows, from the table inside its Gr.fst (OpenFst's file format)."""
    with next(model.rglob("Gr.fst")).open("rb") as file:
        def number(kind: str, size: int) -> int:
            return struct.unpack("<" + kind, file.read(size))[0]

        def text() -> str:
            return file.read(number("i", 4)).decode("utf-8", "replace")

        assert number("i", 4) == 2125659606, "not an FST file"
        text(), text(), number("i", 4)
        flags = number("i", 4)
        file.read(32)
        words: list[str] = []
        for bit in (1, 2):
            if flags & bit:
                assert number("i", 4) == 2125658996
                text(), number("q", 8)
                words = []
                for _ in range(number("q", 8)):
                    words.append(text())
                    number("q", 8)
        return words


class Speller:
    """Writes a phrase with the words that one speech model knows."""

    def __init__(self, language: str, words: list[str]) -> None:
        self.language, self.words = language, set(words)
        self.by_sound: dict[str, str] = {}
        if language != "en":
            for word in words:
                # Of several spellings with the same sound, the plainest is the usual one.
                key = numbers._strict(word)
                if key not in self.by_sound or self._plainness(word) < self._plainness(self.by_sound[key]):
                    self.by_sound[key] = word
        self.missing: Counter[str] = Counter()

    def spell(self, phrase: str) -> str | None:
        phrase = normalize(phrase).replace("%", " percent" if self.language == "en" else "")
        if self.language == "en":
            for written, heard in RESPELLED.items():
                phrase = re.sub(rf"\b{re.escape(written)}\b", heard, phrase)
        done = []
        for word in re.split(r"[\s\-_/+&]+", phrase):
            if not word:
                continue
            if word.isdigit():
                word = number_word(int(word), self.language) or ""
            for part in word.split():
                known = self._known(part)
                if known is None:
                    self.missing[part] += 1
                    return None
                done.append(known)
        return " ".join(done) or None

    def _known(self, word: str) -> str | None:
        if script_of(word) == self.language and word in self.words:
            return word
        if self.language == "en":
            return None
        if script_of(word) in ("en", self.language):  # a verb form made by rule, or another spelling
            return self.by_sound.get(numbers._strict(word))
        return None

    @staticmethod
    def _plainness(word: str) -> tuple[int, int, str]:
        # बड़ा, not बडा: inside a word these two letters nearly always carry a dot.
        undotted = len(re.findall(r"(?<=.)[\u0921\u0922](?!\u093c|\u094d)", word))
        return undotted, len(word), word


def number_word(value: int, language: str) -> str | None:
    if language == "en":
        tens = {v: k for k, v in reversed(numbers._TENS.items())}
        if value < 20:
            return numbers._ONES[value]
        if value == 100:
            return "hundred"
        return tens[value // 10 * 10] + (f" {numbers._ONES[value % 10]}" if value % 10 else "") if value < 100 else None
    table = numbers._HINDI if language == "hi" else numbers._GUJARATI
    return table[value].split("|")[0] if value < len(table) else None


class Builder:
    def __init__(self, language: str, words: list[str]) -> None:
        self.language, self.speller, self.random = language, Speller(language, words), random.Random(7)
        self.phrases: Counter[str] = Counter()
        self.usual = Counter[str]()  # how often practice phrases use each word
        self._options: dict[int, list[str]] = {}
        self.silent: list[str] = []  # rules that nobody can say in this language
        spelled = lambda groups: list(dict.fromkeys(filter(None, (self.speller.spell(a) for g in groups for a in g if script_of(a) == language))))  # noqa: E731
        self.apps = spelled((k, *v) for k, v in names.APPS.items())
        self.sites = spelled((k, *v[1]) for k, v in names.SITES.items())
        self.folders = spelled((k, *v) for k, v in names.FOLDERS.items())
        self.pages = spelled((k, *v[1]) for k, v in names.SETTINGS.items())
        self.keys = spelled((k, *v) for k, v in names._KEY_NAMES.items())
        self.search_sites = spelled(names.SITES[s][1] for s in ("google", "youtube", "wikipedia", "google maps", "amazon", "flipkart", "github"))
        self.labels = spelled(v for v in self._label_lists())
        self.things, self.routines, self.menus, self.controls, self.queries, self.writing = (
            spelled([split(t[language])]) for t in (THINGS, ROUTINES, MENUS, CONTROLS, QUERIES, WRITING))
        self.people, self.messages, self.reminders = (spelled([split(t[language])]) for t in (PEOPLE, MESSAGES, REMINDERS))
        index = LANGUAGES.index(language)
        self.tasks = spelled([[lesson.title[index] for lesson in LESSONS]])
        self.numbers = {n: w for n in range(101) if (w := self.speller.spell(number_word(n, language) or ""))}
        self.languages = spelled([{"en": ["english", "hindi"], "hi": ["हिंदी", "अंग्रेजी", "गुजराती", "इंग्लिश"], "gu": ["ગુજરાતી", "હિન્દી", "અંગ્રેજી", "ઇંગ્લિશ"]}[language]])

    def _label_lists(self) -> list[list[str]]:
        rows = []
        for line in labels._LABELS.strip().splitlines():
            columns = line.split(":", 1)[1].split("|")
            rows.append(split(columns[LANGUAGES.index(self.language)]))
        return rows

    # From real phrases -----------------------------------------------------------------------

    def add_real(self, corpus: list[str]) -> None:
        for phrase in corpus:
            if script_of(phrase) != self.language:
                continue
            self.usual.update(normalize(phrase).split())
            if spelled := self.speller.spell(phrase):
                self.phrases[spelled] += 3
                if len(spelled.split()) <= 7:
                    self._with_other_names(spelled)

    def _with_other_names(self, phrase: str) -> None:
        for pool in (self.apps, self.sites, self.folders, self.pages, self.labels):
            found = max((n for n in pool if f" {n} " in f" {phrase} "), key=len, default=None)
            if found:
                for other in self.random.sample(pool, min(PER_TEMPLATE, len(pool))):
                    self.phrases[f" {phrase} ".replace(f" {found} ", f" {other} ", 1).strip()] += 1
                return
        words = phrase.split()
        by_word = {w: n for n, w in self.numbers.items() if n != 1}  # "one" is also just a word
        for i, word in enumerate(words):
            if word in by_word:
                for n in self.random.sample(sorted(self.numbers), PER_TEMPLATE):
                    self.phrases[" ".join([*words[:i], self.numbers[n], *words[i + 1:]])] += 1
                return

    # From the rules -----------------------------------------------------------------------------

    def add_rules(self) -> None:
        for rule in grammar.RULES:
            made: set[str] = set()
            each = max(4, round(PER_RULE / len(rule.patterns) ** 0.5))
            natural = [p for p in rule.patterns if self._is_natural(p)] or rule.patterns
            for pattern in natural:
                tried: set[str] = set()
                good = 0
                for _ in range(each * 3):
                    parts = self._say(pattern.items, rule.name)
                    if parts is None or good >= each:
                        break
                    phrase = " ".join(parts)
                    if phrase in tried:
                        continue
                    tried.add(phrase)
                    parsed = parse(phrase, self.language)
                    if parsed.understood and [c.rule.name for c in parsed.clauses] == [rule.name]:
                        made.add(phrase)
                        good += 1
            self.phrases.update(made)
            if not made and not any(script_of(e) == self.language for e in rule.examples):
                self.silent.append(rule.name)

    def _is_natural(self, pattern: Pattern) -> bool:
        """The verb comes first in English and last in Hindi and Gujarati."""
        needed = [i for i in pattern.items if not (isinstance(i, Maybe) and i.optional)]
        if len(needed) < 2 or not any(isinstance(i, Slot) for i in needed):
            return True
        late, early = isinstance(needed[0], Slot), isinstance(needed[-1], Slot)
        return not late if self.language == "en" else not early

    def _say(self, items: tuple, rule: str) -> list[str] | None:
        said: list[str] = []
        for item in items:
            if isinstance(item, Maybe):
                if item.optional and self.random.random() < 0.6:
                    continue
                part = self._say(self.random.choice(item.options), rule)
            elif isinstance(item, Words):
                options = self._spoken(item)
                part = [self.random.choices(options, [1 / (i + 1) for i in range(len(options))])[0]] if options else None
            else:
                pool = self._fill(item, rule)
                part = [self.random.choice(pool)] if pool else None
            if part is None:
                return None
            said += part
        return said

    def _spoken(self, group: Words) -> list[str]:
        """The ways to say a word group in this language, the usual ones first."""
        if id(group) not in self._options:
            found: dict[str, int] = {}
            for i, phrase in enumerate(group.spoken):
                if self.language == "en":
                    if i >= group.english_count:
                        break
                elif i < group.english_count or self.language not in getattr(phrase, "languages", {script_of(phrase)}):
                    continue
                if (spelled := self.speller.spell(phrase)) and spelled not in found:
                    found[spelled] = -min(self.usual[w] for w in spelled.split())
            self._options[id(group)] = sorted(found, key=lambda p: found[p])[:14]
        return self._options[id(group)]

    def _amounts(self, kind: str) -> list[str]:
        """A few durations, times or sums, with other numbers each time."""
        which = ("duration", "clock", "sum").index(kind)
        usual = [(2, 3, 5, 10, 15, 20, 25, 30, 40, 45, 50), tuple(range(1, 13)), tuple(range(2, 101))][which]
        made = []
        for frame in split(AMOUNTS[self.language][which]):
            for _ in range(3):
                filled = re.sub(r"\{\}", lambda _: number_word(self.random.choice(usual), self.language) or "", frame)
                if spelled := self.speller.spell(filled):
                    made.append(spelled)
        return made

    def _fill(self, slot: Slot, rule: str) -> list[str]:
        if slot.kind in ("duration", "clock", "sum"):
            return self._amounts(slot.kind)
        if slot.kind in ("who", "one"):
            return self.people if slot.kind == "who" else [p for p in self.people if " " not in p]
        if slot.kind == "tongue":
            return self.languages
        if slot.kind == "text" and rule.startswith(("write_message", "translate")):
            return self.messages
        if slot.kind == "text" and rule.startswith("remind"):
            return self.reminders
        if rule == "get_app":
            return self.apps
        if slot.kind == "number":
            wanted = range(1, 60) if "number" in rule else range(1, 11) if rule in ("undo_several", "wait", "save_last_steps", "press_keys_times") else range(0, 101, 5)
            return [self.numbers[n] for n in wanted if n in self.numbers]
        pools = {"site": self.search_sites, "page": self.pages, "folder": self.folders, "keys": self.keys, "known": self.apps + self.sites,
                 "language": self.languages, "ordinal": self._ordinals(), "field": self.controls[-2:]}
        if slot.kind in pools:
            return pools[slot.kind]
        if slot.kind in ("text", "howverb"):
            return self.tasks if rule == "teach" else self.writing if rule.startswith("type") else self.queries
        if "routine" in rule or rule == "save_last_steps":
            return self.routines
        if rule in ("open_something", "open_in_new_tab"):
            return self.apps + self.sites + self.folders
        if rule in ("close_named", "switch_window", "minimize_named", "maximize_named", "snap_left", "snap_right"):
            return self.apps
        if rule == "open_website":
            return self.sites
        if rule == "open_menu":
            return self.menus
        if "click" in rule or rule in ("where_is", "type_into"):
            return self.labels + self.controls
        return self.things

    def _ordinals(self) -> list[str]:
        plain = {"en": "first, second, third, fourth, fifth, last", "hi": "पहला, पहली, पहले, दूसरा, दूसरी, दूसरे, तीसरा, तीसरी, चौथा, चौथी, आखिरी",
                 "gu": "પહેલું, પહેલી, પહેલો, બીજું, બીજી, બીજો, ત્રીજું, ત્રીજી, ચોથું, ચોથી, છેલ્લું, છેલ્લી"}
        return [w for w in split(plain[self.language]) if self.speller.spell(w)]

    # Everything else ---------------------------------------------------------------------------------

    def add_short_answers(self) -> None:
        for forms in quick.SPOKEN.values():
            for phrase in split(forms):
                if script_of(phrase) == self.language and (spelled := self.speller.spell(phrase)):
                    self.phrases[spelled] += 4
        for word in WAKE[self.language]:
            if spelled := self.speller.spell(word):
                self.phrases[spelled] += 6
                for phrase in self.random.sample(sorted(self.phrases), 25):
                    self.phrases[f"{spelled} {phrase}"] += 1
        for number in self.numbers.values():
            self.phrases[number] += 1

    def add_pairs(self) -> None:
        """Two commands in one breath."""
        joins = {"en": ["and", "then", "and then"], "hi": ["और", "फिर", "और फिर"], "gu": ["અને", "પછી", "અને પછી"]}[self.language]
        singles = [p for p in self.phrases if len(p.split()) <= 5]
        for _ in range(260):
            first, second = self.random.sample(singles, 2)
            self.phrases[f"{first} {self.random.choice(joins)} {second}"] += 1

    def lines(self) -> list[str]:
        """Repeated lines are deliberate: they tell the recogniser what is common."""
        return [phrase for phrase, count in sorted(self.phrases.items()) for _ in range(min(3, count))]


def corpus() -> list[str]:
    found = [example for rule in grammar.RULES for example in rule.examples]
    practice = (ROOT / "tests/data/practice_phrases.jsonl").read_text(encoding="utf-8").splitlines()
    return found + [row["text"] for row in all_rows() if not is_exam(row)] + [json.loads(line)["text"] for line in practice]


def main() -> None:
    folder, target = Path(sys.argv[1]), ROOT / "ishara/voice/phrases"
    target.mkdir(exist_ok=True)
    phrases = corpus()
    for language in sys.argv[2:] or LANGUAGES:
        model = next(p for p in folder.rglob(MODELS[language].name) if (p / "am").is_dir())
        builder = Builder(language, vocabulary(model))
        builder.add_real(phrases)
        builder.add_rules()
        builder.add_pairs()
        builder.add_short_answers()
        lines = builder.lines()
        (target / f"{language}.txt").write_text("# Made by tools/build_speech_phrases.py\n" + "\n".join(lines) + "\n", encoding="utf-8")
        print(language, len(set(lines)), "phrases,", len({w for p in lines for w in p.split()}), "words; not in the model:",
              ", ".join(w for w, _ in builder.speller.missing.most_common(40)))
        print("   nothing to say for:", ", ".join(builder.silent) or "none")


if __name__ == "__main__":
    main()
