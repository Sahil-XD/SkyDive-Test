"""Finding files and folders by what people call them."""

from __future__ import annotations

import os
import re
import time
from collections import deque
from collections.abc import Iterable
from pathlib import Path

from ..desktop.base import Problem
from ..language.labels import translations
from ..language.text import name_similarity, normalize

_SKIP = {"node_modules", ".git", "__pycache__", ".venv", "venv", "appdata", "$recycle.bin", "system volume information"}
_LONGEST_SEARCH = 2.0  # seconds
_GOOD = 0.82

_FORBIDDEN = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}


def check_name(name: str) -> str:
    """Return a name Windows will accept, or explain that there is none."""
    clean = name.strip().rstrip(". ")
    if not clean or _FORBIDDEN.search(clean) or clean.split(".")[0].lower() in _RESERVED or len(clean) > 200:
        raise Problem("bad_name", name=name)
    return clean


def free_path(folder: Path, name: str) -> Path:
    """folder/name, or "name (2)" and so on when that is taken."""
    path, number = folder / name, 2
    while path.exists():
        path = folder / f"{Path(name).stem} ({number}){Path(name).suffix}"
        number += 1
    return path


def newest(folder: Path) -> Path | None:
    """The file that came last, leaving out downloads that are still under way."""
    found = [f for f in folder.iterdir() if f.is_file() and not f.name.startswith((".", "~$")) and f.name.lower() != "desktop.ini"
             and f.suffix.lower() not in (".crdownload", ".part", ".tmp", ".partial", ".download")] if folder.is_dir() else []
    return max(found, key=lambda f: max(f.stat().st_mtime, f.stat().st_ctime), default=None)


def marks(folder: Path | None, name: str) -> set[tuple[str, int, int]]:
    """The files of this name, with any ending, and when each was last written."""
    try:
        same = [f for f in folder.iterdir() if name.lower() in (f.name.lower(), f.stem.lower())] if folder else []
        return {(f.name, f.stat().st_mtime_ns, f.stat().st_size) for f in same}
    except OSError:
        return set()


def _score(entry: os.DirEntry[str], wanted: str, ending: str) -> float:
    stem, extension = os.path.splitext(entry.name)
    if ending:
        return name_similarity(entry.name, f"{wanted}{ending}") if extension.lower() == ending else 0.0
    score = max(name_similarity(stem, wanted), name_similarity(entry.name, wanted))
    have, want = normalize(stem.replace("_", " ").replace("-", " ")).split(), normalize(wanted).split()
    if want and all(word in have for word in want):
        score = max(score, 0.93 - 0.02 * min(8, len(have) - len(want)))
    return score


def search(places: Iterable[Path], wanted: str, folders: bool | None = None, depth: int = 3) -> list[Path]:
    """The best matches, best first. folders: True, False, or None for both.

    Looks at the top level of every place before going deeper, so that nearby
    files are found first and a huge disk cannot hold things up.
    """
    stem, ending = os.path.splitext(wanted.strip())
    if not re.fullmatch(r"\.[A-Za-z0-9]{1,5}", ending):
        stem, ending = wanted.strip(), ""
    end = time.monotonic() + _LONGEST_SEARCH
    waiting = deque((place, 0) for place in places)
    seen: set[str] = set()
    found: list[tuple[float, int, float, Path]] = []
    by_meaning: list[tuple[float, int, float, Path]] = []  # "तस्वीर" for picture.png, if nothing is called that itself
    meanings = translations(stem)[1:]
    while waiting and time.monotonic() < end:
        folder, level = waiting.popleft()
        if str(folder).lower() in seen:
            continue
        seen.add(str(folder).lower())
        try:
            entries = list(os.scandir(folder))
        except OSError:
            continue
        for entry in entries:
            try:
                is_folder = entry.is_dir(follow_symlinks=False)
                if entry.name.startswith((".", "~$")) or entry.name.lower() in _SKIP:
                    continue
                if is_folder and level < depth:
                    waiting.append((Path(entry.path), level + 1))
                if folders is not None and is_folder is not folders:
                    continue
                score, others = _score(entry, stem, ending), found
                if score < _GOOD and meanings:
                    score, others = max(_score(entry, meaning, ending) for meaning in meanings), by_meaning
                if score >= _GOOD:
                    others.append((score, -level, entry.stat().st_mtime, Path(entry.path)))
            except OSError:
                continue
    found = sorted(found or by_meaning, key=lambda item: item[:3], reverse=True)
    return [path for score, _, _, path in found if score >= found[0][0] - 0.04]


def pick(places: Iterable[Path], wanted: str, folders: bool | None = None) -> Path:
    """The one file someone means. Asks for the full name rather than guess."""
    matches = search(places, wanted, folders)
    if not matches:
        raise Problem("folder_not_found" if folders else "file_not_found", name=wanted)
    first = matches[0]
    exact = [p for p in matches if normalize(p.stem) == normalize(wanted) or normalize(p.name) == normalize(wanted)]
    same_place = [p for p in matches if p.parent == first.parent]
    if len(exact) == 1:
        return exact[0]
    if len(same_place) > 1:
        raise Problem("several_files", name=wanted, options=", ".join(p.name for p in same_place[:4]))
    return first
