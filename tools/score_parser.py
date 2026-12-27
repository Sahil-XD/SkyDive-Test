"""Mark the command parser on phrases written by someone who had not seen its rules.

    python tools/score_parser.py            totals for both halves
    python tools/score_parser.py --mistakes show what went wrong in the practice half

The phrases are divided into a practice half, which may be studied to improve the
rules, and an exam half, of which only the score is ever printed. Tuning the
rules on the phrases they are judged by would make the score meaningless.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ishara.language import names
from ishara.language.parser import parse
from ishara.language.text import name_similarity, normalize

DATA = Path(__file__).resolve().parent.parent / "tests/data"
FILES = ("blind_phrases.jsonl", "blind_phrases_2.jsonl")  # written in two rounds, by the same kind of author
OPENING = {"open", "open_app", "open_url", "open_folder", "open_file", "switch_to"}
LANGUAGE = {"en": "en", "hi": "hi", "hinglish": "hi", "gu": "gu", "gujlish": "gu"}


# The author's notes on debatable phrases were read before the rules were improved,
# so these can no longer count as unseen.
DISCUSSED = {14, 16, 60, 66, 109, 113, 117, 118, 119, 129, 136, 141, 158, 186, 208, 245, 250, 263, 266, 268, 283, 308, 354,
             393, 396, 403, 408}


def is_exam(row: dict) -> bool:
    if row["id"] in DISCUSSED:
        return False
    return hashlib.sha256(f"ishara-{row['id']}".encode()).digest()[0] % 2 == 0


def all_rows() -> list[dict]:
    return [json.loads(line) for file in FILES for line in (DATA / file).read_text(encoding="utf-8").splitlines()]


def alike(a: str, b: str) -> bool:
    a, b = normalize(str(a)), normalize(str(b))
    return a == b or name_similarity(a, b) >= 0.8 or (bool(a and b) and (f" {a} " in f" {b} " or f" {b} " in f" {a} "))


def site_name(value: str) -> str:
    for name, (address, _) in names.SITES.items():
        if address == value:
            return name
    return re.sub(r"^https?://(www\.)?", "", value).split("/")[0].rsplit(".", 1)[0]


def plain_keys(value: str) -> str:
    return re.sub(r"\+(plus|\+)$", "+=", value.lower().replace(" ", "").replace("esc", "escape").replace("escapeape", "escape"))


def same_step(got: dict, want: dict) -> bool:
    name, wanted = got["action"], want["action"]
    have, need = got["params"], want.get("params", {})
    if name in OPENING and wanted in OPENING:
        mine = have.get("name") or site_name(have.get("url", ""))
        theirs = need.get("name") or site_name(need.get("url", ""))
        return alike(names.find_app(mine) or mine, names.find_app(theirs) or theirs) or alike(mine, theirs)
    if name != wanted:
        return False
    if name == "teach":
        return True
    for key, value in need.items():
        if key in ("where", "browser", "amount") or (key == "site" and value == "google"):
            continue
        mine = have.get(key)
        if key == "by":
            if mine is None or (mine > 0) != (value > 0):
                return False
        elif key == "keys":
            if plain_keys(str(mine)) != plain_keys(str(value)):
                return False
        elif isinstance(value, (int, float, bool)):
            if key == "count" and mine in (None, 1) and value == 1:
                continue
            if mine != value:
                return False
        elif mine is None or not alike(names.find_app(str(mine)) or mine, names.find_app(str(value)) or value):
            return False
    return True


# Learned after the phrases were written. Their authors could only answer "leave that to
# the AI" for such requests, so they can no longer be marked, neither as right nor as wrong.
LEARNED_LATER = {"write_message", "remind", "cancel_reminders", "calculate", "get_app", "save_as", "open_newest", "empty_bin", "read_aloud"}


def is_out_of_date(row: dict) -> bool:
    parsed = parse(row["text"], LANGUAGE[row["lang"]])
    return not row["expect"] and parsed.understood and any(a.name in LEARNED_LATER for a in parsed.actions)


def is_right(row: dict) -> bool:
    parsed = parse(row["text"], LANGUAGE[row["lang"]])
    if not row["expect"]:
        return not parsed.understood
    # For a site Ishara does not know, showing search results is right: guessing
    # an address could lead to a fake bank. The author called this a fair answer.
    if [a["action"] for a in row["expect"]] == ["open_url"] and names.find_site(row["expect"][0]["params"]["url"]) is None:
        if [a.name for a in parsed.actions] == ["web_search"]:
            return True
    got = [a.to_dict() for a in parsed.actions]
    return parsed.understood and any(
        len(got) == len(answer) and all(same_step(g, w) for g, w in zip(got, answer, strict=True))
        for answer in [row["expect"], *row.get("also", [])])


def main() -> None:
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("--mistakes", action="store_true")
    chosen = options.parse_args()
    rows = all_rows()
    for title, half in (("practice", [r for r in rows if not is_exam(r)]), ("exam", [r for r in rows if is_exam(r)])):
        total, right, wrong = Counter(), Counter(), 0
        left_out = [row for row in half if is_out_of_date(row)]
        for row in [row for row in half if row not in left_out]:
            group = row["lang"] if row["expect"] else "left to AI"
            total[group] += 1
            if is_right(row):
                right[group] += 1
                continue
            wrong += parse(row["text"], LANGUAGE[row["lang"]]).understood  # it would do something else than was wanted
            if chosen.mistakes and title == "practice":
                parsed = parse(row["text"], LANGUAGE[row["lang"]])
                want = " + ".join(f"{a['action']}{a.get('params', {})}" for a in row["expect"]) or "leave to AI"
                print(f"{row['id']:>3} {row['text']}\n      want {want}\n      got  {[str(a) for a in parsed.actions]} {parsed.rest!r}")
        everything = f"{sum(right.values())}/{sum(total.values())} = {100 * sum(right.values()) / sum(total.values()):.0f}%"
        print(f"{title:9} {everything:15}", "  ".join(f"{g} {right[g]}/{total[g]}" for g in sorted(total)))
        print(f"          of the others, {wrong} would have done something else, and {sum(total.values()) - sum(right.values()) - wrong} were not understood"
              + (f". {len(left_out)} left out: learned since" if left_out else ""))


if __name__ == "__main__":
    main()
