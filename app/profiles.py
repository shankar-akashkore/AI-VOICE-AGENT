"""The voice agents shown on the home page, read from data/profiles.json.

Each entry in that file is one card, in order. `null` means "not decided yet":
an empty picture frame that can't be opened.

A person can speak more than one language (Kuvempu: Kannada and English). The entry itself is
English. "languages" holds only the details that differ in the other language, and
"first_language" says which one the page opens in. Each language has its own folder,
for example data/kuvempu/ (English) and data/kuvempu-kn/ (Kannada).

Everything that belongs to one person lives in data/<slug>/:
    faq.json              saved questions and answers
    faq_embeddings.json   matching data        (made by scripts/build_faq.py)
    audio/                recorded voice clips (made by scripts/build_faq.py)
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from . import config
from .texts import TEXTS


@dataclass(frozen=True)
class Profile:
    slug: str  # the folder name, e.g. "einstein" (or "kuvempu-kn" for another language)
    name: str  # shown on screen, and used in the saved questions
    years: str
    role: str
    tagline: str
    faces: dict[str, str]  # "photo" and/or "drawing" -> picture file in static/
    voice: str | None  # Gemini voice; None means VOICE_NAME from .env
    speaking_style: str  # how the voice should sound
    intro_text: str  # greeting spoken after pressing Start
    names_heard: list[list[str]]  # [pattern, replacement]: other ways students say the name
    prompt: dict  # details for the Gemini instructions (see gemini_answer.py)
    # Questions suggested on the page, asked to "you". Each should match a saved question exactly.
    try_asking: list[str] = field(default_factory=list)
    language: str = "en"  # a language from texts.py
    page: str = ""  # the address of this person's page, the same in every language

    @property
    def texts(self) -> dict:
        """The words on the page and the server's own replies, in this language."""
        return TEXTS[self.language]

    @property
    def voice_name(self) -> str:
        return self.voice or config.VOICE_NAME

    @property
    def folder(self) -> Path:
        return config.DATA_DIR / self.slug

    @property
    def faq_file(self) -> Path:
        return self.folder / "faq.json"

    @property
    def embeddings_file(self) -> Path:
        return self.folder / "faq_embeddings.json"

    @property
    def audio_dir(self) -> Path:
        return self.folder / "audio"

    @property
    def audio_manifest(self) -> Path:
        return self.audio_dir / "manifest.json"

    def load_faq(self) -> list[dict]:
        return json.loads(self.faq_file.read_text(encoding="utf-8"))

    def face(self, wanted: str | None = None) -> str:
        """The face to show: the wanted one, else FACE_STYLE, else whatever this person has."""
        for name in (wanted, config.FACE_STYLE):
            if name in self.faces:
                return name
        return next(iter(self.faces))


def _in_each_language(entry: dict) -> dict[str, Profile]:
    """One person from the file -> {language: profile}, the page's first language first."""
    entry = dict(entry)
    others = entry.pop("languages", {})
    first = entry.pop("first_language", "en")
    page = entry["slug"]
    people = {"en": Profile(**entry, page=page)}
    for code, details in others.items():
        if code not in TEXTS:
            raise ValueError(f"{page}: there are no words for language {code!r} in app/texts.py")
        prompt = {**entry["prompt"], **details.get("prompt", {})}
        people[code] = Profile(
            **{**entry, **details, "prompt": prompt, "slug": f"{page}-{code}", "language": code}, page=page
        )
    if first not in people:
        raise ValueError(f"{page}: first_language {first!r} is not one of {', '.join(people)}")
    return {first: people[first], **people}


def load_slots() -> list[dict[str, Profile] | None]:
    """All cards for the home page, in order. None = not decided yet."""
    slots = json.loads(config.PROFILES_FILE.read_text(encoding="utf-8"))
    profiles = [_in_each_language(s) if s else None for s in slots]
    slugs = [p.slug for languages in profiles if languages for p in languages.values()]
    if len(set(slugs)) != len(slugs):
        raise ValueError("Two profiles in data/profiles.json have the same slug")
    for slug in slugs:
        if not re.fullmatch(r"[a-z0-9-]+", slug):
            raise ValueError(f"Slug {slug!r} may only use small letters, digits and hyphens")
    return profiles


SLOTS = load_slots()
# Every person in every language, by folder name
PROFILES: dict[str, Profile] = {p.slug: p for languages in SLOTS if languages for p in languages.values()}
