"""Downloading the speech recognition for each language, once."""

from __future__ import annotations

import hashlib
import os
import shutil
import urllib.request
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from ..core.settings import data_folder


@dataclass(frozen=True)
class Model:
    name: str
    megabytes: int
    md5: str  # as published beside the download

    @property
    def address(self) -> str:
        return f"https://alphacephei.com/vosk/models/{self.name}.zip"


# Small models by Alpha Cephei, under the Apache 2.0 licence.
MODELS = {
    "en": Model("vosk-model-small-en-in-0.4", 36, "62fd085f33c8c5fc01a235030e2a1fe3"),
    "hi": Model("vosk-model-small-hi-0.22", 42, "80f1265262c9a8a515f2707498e1b485"),
    "gu": Model("vosk-model-small-gu-0.42", 103, "4595a6f0cc0c88fee6eec7d80496fc10"),
}


def models_folder() -> Path:
    """The recogniser cannot open a path with Hindi or Gujarati letters in it, which
    a user name may well have. ProgramData is the same plain path for everyone."""
    folder = data_folder() / "models"
    if not str(folder).isascii() and (shared := os.environ.get("PROGRAMDATA")):
        folder = Path(shared) / "Ishara" / "models"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def path_of(language: str) -> Path:
    return models_folder() / MODELS[language].name


def is_ready(language: str) -> bool:
    return (path_of(language) / "am").is_dir()


def ready() -> set[str]:
    return {language for language in MODELS if is_ready(language)}


def download(language: str, progress: Callable[[float], None] = lambda _: None, stopped: Callable[[], bool] = lambda: False) -> None:
    """Fetch and unpack one model. Nothing half-finished is left behind."""
    model = MODELS[language]
    folder = models_folder()
    archive, unpacked = folder / f"{model.name}.part", folder / f"{model.name}.new"
    try:
        request = urllib.request.Request(model.address, headers={"User-Agent": "Ishara"})
        digest, done = hashlib.md5(usedforsecurity=False), 0
        with urllib.request.urlopen(request, timeout=30) as source, archive.open("wb") as target:
            total = int(source.headers.get("Content-Length") or model.megabytes * 1_048_576)
            while chunk := source.read(262_144):
                if stopped():
                    raise InterruptedError
                target.write(chunk)
                digest.update(chunk)
                done += len(chunk)
                progress(min(0.95, done / total * 0.95))
        if done < total or digest.hexdigest() != model.md5:
            raise OSError("the download is incomplete")
        shutil.rmtree(unpacked, ignore_errors=True)
        with zipfile.ZipFile(archive) as bundle:
            for item in bundle.infolist():
                # Never write outside the folder, whatever the archive says.
                if not (unpacked / item.filename).resolve().is_relative_to(unpacked.resolve()):
                    raise OSError("the archive is not safe to unpack")
            bundle.extractall(unpacked)
        final = path_of(language)
        shutil.rmtree(final, ignore_errors=True)
        inside = unpacked / model.name
        (inside if inside.is_dir() else unpacked).rename(final)
        progress(1.0)
    finally:
        archive.unlink(missing_ok=True)
        shutil.rmtree(unpacked, ignore_errors=True)
