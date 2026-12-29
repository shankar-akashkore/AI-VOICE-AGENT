"""Settings shared by all the voice agents, read from the .env file in the project folder."""

import os
import threading
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

# --- Gemini ------------------------------------------------------------------
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
ANSWER_MODEL = os.getenv("ANSWER_MODEL", "gemini-3.8-flash").strip()
CHECK_MODEL = os.getenv("CHECK_MODEL", "gemini-3.5-flash-lite").strip()
EMBED_MODEL = os.getenv("EMBED_MODEL", "gemini-embedding-001").strip()
TTS_MODEL = os.getenv("TTS_MODEL", "gemini-3.8-flash-tts").strip()
VOICE_NAME = os.getenv("VOICE_NAME", "Charon").strip()  # for profiles without their own voice
REQUEST_TIMEOUT_MS = 60_000  # give up on a Gemini call that is silent for this long
EMBED_DIM = 768  # smaller vectors, same matching quality for short questions

# --- The face on screen -------------------------------------------------------
# For people who have both faces (Swami Vivekananda):
# "photo"   = his real 1893 photograph, made to talk (the main version)
# "drawing" = the first, illustrated version (kept as a backup)
# People who have only a drawing always show the drawing.
FACE_STYLE = os.getenv("FACE_STYLE", "photo").strip().lower()
if FACE_STYLE not in ("photo", "drawing"):
    FACE_STYLE = "photo"

# --- Matching ----------------------------------------------------------------
# Similarity (0..1) between the student's question and the closest saved question.
ACCEPT_THRESHOLD = float(os.getenv("ACCEPT_THRESHOLD", "0.94"))  # at or above: use saved answer
CHECK_THRESHOLD = float(os.getenv("CHECK_THRESHOLD", "0.78"))  # below: ask Gemini; between: double-check
FALLBACK_THRESHOLD = 0.89  # used only if the double-check call itself fails

# --- Files -------------------------------------------------------------------
DATA_DIR = ROOT / "data"
PROFILES_FILE = DATA_DIR / "profiles.json"  # who the voice agents are (see profiles.py)
STATIC_DIR = ROOT / "static"
TEMPLATES_DIR = ROOT / "templates"
LOG_FILE = ROOT / "logs" / "questions.jsonl"

INTRO_ID = "intro"  # file name of the recorded greeting


_client = None
_client_lock = threading.Lock()


def get_client():
    """Return one shared Gemini client (or raise a clear error if the key is missing).

    The lock matters: if two questions arrive together, both must get the same client.
    """
    global _client
    if not GEMINI_API_KEY:
        raise RuntimeError(
            "GEMINI_API_KEY is missing. Copy .env.example to .env and paste your key."
        )
    with _client_lock:
        if _client is None:
            from google import genai
            from google.genai import types

            # Fail quickly instead of waiting. Without this, when the daily voice limit
            # is reached the library silently sleeps until the limit resets (hours), and
            # the page would never switch to the browser's backup voice.
            options = types.HttpOptions(
                timeout=REQUEST_TIMEOUT_MS, retry_options=types.HttpRetryOptions(attempts=1)
            )
            _client = genai.Client(api_key=GEMINI_API_KEY, http_options=options)
        return _client
