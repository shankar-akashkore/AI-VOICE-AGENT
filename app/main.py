"""Web server for the voice agents.

/              home page with one card per person (data/profiles.json)
/<slug>        that person's page, for example /einstein (or /kuvempu?lang=en for another language)

Run:  uvicorn app.main:app --reload    then open http://localhost:8000
"""

from __future__ import annotations

import json
import logging
import random
import secrets
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import config, pages, tts
from .gemini_answer import answer_with_gemini, build_system_prompt
from .matcher import FaqMatcher, Match
from .profiles import PROFILES, SLOTS, Profile

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(name)s: %(message)s")
log = logging.getLogger("voice-agent")


@dataclass
class Agent:
    """One person, ready to answer."""

    profile: Profile
    matcher: FaqMatcher
    system_prompt: str


agents: dict[str, Agent] = {}  # slug -> agent, filled when the server starts
_log_lock = threading.Lock()
_pool = ThreadPoolExecutor(max_workers=8)  # runs Gemini calls side by side

# Answers waiting to be spoken: speech id -> (text, whose voice, time created). Each id works once,
# so the speak endpoint can't be used to voice arbitrary text.
_pending_speech: dict[str, tuple[str, Profile, float]] = {}
_speech_lock = threading.Lock()
SPEECH_ID_TTL = 300  # seconds


def new_speech_url(text: str, profile: Profile) -> str:
    now = time.time()
    speech_id = secrets.token_urlsafe(12)
    with _speech_lock:
        for key, (_, _, created) in list(_pending_speech.items()):
            if now - created > SPEECH_ID_TTL:
                del _pending_speech[key]
        _pending_speech[speech_id] = (text, profile, now)
    return f"/api/speak/{speech_id}"


def saved_audio_url(profile: Profile, item_id: str, text: str) -> str | None:
    """URL of the pre-recorded clip for this answer, if it exists and is up to date."""
    try:
        manifest = json.loads(profile.audio_manifest.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return None
    fp = tts.audio_fingerprint(text)
    if manifest.get(item_id) == fp and (profile.audio_dir / f"{item_id}.wav").exists():
        return f"/audio/{profile.slug}/{item_id}.wav?v={fp[:8]}"
    return None


def log_question(record: dict) -> None:
    record["time"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    config.LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with _log_lock, config.LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if not config.GEMINI_API_KEY:
        log.warning("GEMINI_API_KEY is not set: only exact matches will work. See README.")
    for slug, profile in PROFILES.items():
        matcher = FaqMatcher(profile)
        agents[slug] = Agent(profile, matcher, build_system_prompt(profile, matcher.entries))
        log.info("%s (%s): loaded %d saved questions", profile.name, slug, len(matcher.entries))
        if matcher.missing:
            log.warning(
                "%s: %d saved questions have no embeddings yet. Run: python scripts/build_faq.py %s",
                profile.name, len(matcher.missing), slug,
            )
    yield


app = FastAPI(title="Voice agents for students", lifespan=lifespan)


def get_agent(slug: str) -> Agent:
    if slug not in agents:
        raise HTTPException(status_code=404, detail="There is no voice agent with this name")
    return agents[slug]


class Turn(BaseModel):
    question: str = Field("", max_length=500)
    answer: str = Field("", max_length=1500)


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500)
    history: list[Turn] = Field(default_factory=list, max_length=10)


@app.get("/api/{slug}/info")
def info(slug: str):
    agent = get_agent(slug)
    profile = agent.profile
    pool = profile.try_asking or [
        e["question"] for e in agent.matcher.entries if e["id"] not in ("about_agent", "thanks")
    ]
    return {
        "person": profile.name,
        "intro_text": profile.intro_text,
        "intro_audio_url": saved_audio_url(profile, config.INTRO_ID, profile.intro_text),
        "suggestions": random.sample(pool, k=min(6, len(pool))),
        "ai_ready": bool(config.GEMINI_API_KEY),
        "face_style": profile.face(),
    }


@app.post("/api/{slug}/ask")
def ask(slug: str, req: AskRequest):
    agent = get_agent(slug)
    profile, matcher = agent.profile, agent.matcher
    question = req.question.strip()
    history = [t.model_dump() for t in req.history]

    # 1. Try the saved questions first.
    early_answer = None
    try:
        match = matcher.match(question, check=False)
        if match.how == "uncertain":
            # While a fast model double-checks the saved candidates, Gemini already
            # starts writing its own answer, in case none of them fits.
            early_answer = _pool.submit(answer_with_gemini, question, history, agent.system_prompt)
            match = matcher.resolve(question, match)
    except Exception:
        log.exception("Matching failed; asking Gemini instead")
        match = Match(None, 0.0, "none")

    if match.entry:
        entry = match.entry
        audio_url = saved_audio_url(profile, entry["id"], entry["answer"])
        result = {
            "source": "faq",
            "answer": entry["answer"],
            "audio_url": audio_url,
            # Not recorded yet (e.g. daily limit): stream the natural voice live instead.
            "speech_url": None if audio_url or not config.GEMINI_API_KEY else new_speech_url(entry["answer"], profile),
            "matched_question": entry["question"],
            "score": round(match.score, 3),
        }
    else:
        # 2. Not in the list: ask Gemini. The text is returned now; the voice is
        #    streamed from /api/speak so the student hears it as soon as possible.
        source = "gemini"
        if not config.GEMINI_API_KEY:
            source, answer = "error", profile.texts["reply_not_set_up"]
        else:
            try:
                if early_answer is not None:
                    answer = early_answer.result()
                else:
                    answer = answer_with_gemini(question, history, agent.system_prompt)
                answer = answer or profile.texts["reply_blocked"]
            except Exception:
                log.exception("Gemini answer failed")
                source, answer = "error", profile.texts["reply_failed"]
        result = {
            "source": source,
            "answer": answer,
            "audio_url": None,
            "speech_url": new_speech_url(answer, profile) if source == "gemini" else None,
            "matched_question": None,
            "score": round(match.score, 3),
        }

    log_question(
        {
            "agent": slug,
            "question": question,
            "source": result["source"],
            "match": match.how,
            "score": result["score"],
            "closest_saved": match.closest["question"] if match.closest else None,
        }
    )
    return result


@app.get("/api/speak/{speech_id}")
def speak(speech_id: str):
    """Stream the spoken answer as raw 16-bit PCM (24 kHz, mono, little-endian)."""
    with _speech_lock:
        item = _pending_speech.pop(speech_id, None)
    if item is None:
        raise HTTPException(status_code=404, detail="Unknown or already used speech id")
    text, profile, _ = item

    def chunks():
        try:
            yield from tts.stream_pcm(text, profile)
        except Exception:
            # The page notices the audio stopped early and uses the browser voice.
            log.exception("Gemini voice stream failed")

    return StreamingResponse(
        chunks(),
        media_type="application/octet-stream",
        headers={"X-Sample-Rate": str(tts.SAMPLE_RATE), "Cache-Control": "no-store"},
    )


# The page HTML is filled in on the server, so the right name shows from the start.
# ?face=photo or ?face=drawing gives a quick look at the other face.
@app.get("/", response_class=HTMLResponse)
def home_page(face: str | None = None):
    return HTMLResponse(pages.home(face), headers={"Cache-Control": "no-cache"})


def _agent_page(languages: dict[str, Profile]):
    def page(lang: str | None = None, face: str | None = None):
        return HTMLResponse(pages.agent(languages, lang, face), headers={"Cache-Control": "no-cache"})

    return page


# One address per person, for example /einstein
for _languages in filter(None, SLOTS):
    app.add_api_route(f"/{_languages['en'].page}", _agent_page(_languages), response_class=HTMLResponse)


class PageFiles(StaticFiles):
    """The CSS, JavaScript and pictures. Browsers must check for a newer version
    each time (a quick check), so changes show up without clearing the cache."""

    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-cache"
        return response


for _profile in PROFILES.values():
    _profile.audio_dir.mkdir(parents=True, exist_ok=True)
    app.mount(f"/audio/{_profile.slug}", StaticFiles(directory=_profile.audio_dir))
app.mount("/", PageFiles(directory=config.STATIC_DIR), name="static")
