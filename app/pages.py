"""Fill in the page templates (templates/home.html and templates/agent.html)."""

from __future__ import annotations

import json
import re
from html import escape

from . import config
from .profiles import SLOTS, Profile


def _render(template: str, **values: str) -> str:
    """Replace each {{name}} in the template. Values must already be safe HTML."""
    html = (config.TEMPLATES_DIR / template).read_text(encoding="utf-8")
    return re.sub(r"\{\{(\w+)\}\}", lambda m: values[m[1]], html)


def _card(number: int, languages: dict[str, Profile] | None, face: str | None) -> str:
    """One place on the wall: a portrait, or an empty frame if nobody is chosen yet."""
    label = f"Voice agent {number:02d}"
    if languages is None:
        return f"""
      <li class="place">
        <div class="person is-empty">
          <span class="frame"></span>
          <span class="plate">
            <span class="person-label">{label}</span>
            <span class="person-name">Not decided yet</span>
          </span>
        </div>
      </li>"""
    profile = languages["en"]  # the home page is in English
    shown = profile.face(face)
    link = f"/{profile.page}" + (f"?face={shown}" if face in profile.faces else "")
    # The matching view-transition-name on the person's own page makes the portrait
    # travel from here to there when it is clicked (see "Moving between pages" in style.css).
    return f"""
      <li class="place">
        <a class="person" href="{link}">
          <span class="frame" style="view-transition-name: face-{profile.page}"><img class="picture is-{shown}" src="{escape(profile.faces[shown])}" alt=""></span>
          <span class="plate">
            <span class="person-label">{label}</span>
            <span class="person-name">{escape(profile.name)}</span>
            <span class="person-role">{escape(profile.role)}</span>
          </span>
        </a>
      </li>"""


def home(face: str | None = None) -> str:
    cards = "".join(_card(n, languages, face) for n, languages in enumerate(SLOTS, 1))
    return _render("home.html", cards=cards)


def agent(languages: dict[str, Profile], lang: str | None = None, face: str | None = None) -> str:
    """A person's page, in the wanted language or else the person's first one."""
    profile = languages.get(lang) or next(iter(languages.values()))
    shown = profile.face(face)
    words = {
        f"t_{key}": escape(text.format(name=profile.name))
        for key, text in profile.texts.items()
        if isinstance(text, str)
    }
    # One link for each other language this person speaks, written in that language.
    switch = "".join(
        f'<a href="/{p.page}?lang={p.language}" lang="{p.language}">{escape(p.texts["switch_to_this"])}</a>'
        for p in languages.values()
        if p is not profile
    )
    live = {**profile.texts["live"], "speech": profile.texts["speech"]}
    return _render(
        "agent.html",
        **words,
        live=json.dumps(live, ensure_ascii=False).replace("<", "\\u003c"),  # safe inside <script>
        switch=switch,
        lang=profile.language,
        page=profile.page,
        slug=profile.slug,
        name=escape(profile.name),
        years=escape(profile.years),
        role=escape(profile.role),
        tagline=escape(profile.tagline),
        face=shown,
        picture=escape(profile.faces[shown]),
        faces=" ".join(profile.faces),
        drawing=escape(profile.faces.get("drawing", "")),
    )
