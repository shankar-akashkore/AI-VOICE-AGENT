"""Find the saved question that means the same thing as the student's question.

Each saved question (and its alternative wordings) is turned into a vector of numbers
by a Gemini embedding model. Questions with similar meaning get similar vectors, so
"When was he born?" lands close to "What is the date of birth of Swami Vivekananda?".
We compare vectors with cosine similarity: 1.0 means identical meaning.

Because every question is about the same person, even unrelated questions score
fairly high. So in the uncertain middle range, a fast Gemini model double-checks
which saved answer (if any) really answers the question.
"""

from __future__ import annotations

import json
import logging
import re
import unicodedata
from dataclasses import dataclass

import numpy as np

from . import config
from .profiles import Profile

log = logging.getLogger(__name__)

# Short forms students often use, expanded before matching. Other ways of saying a
# person's name ("Swamiji", "Kalam sir") are in data/profiles.json, under names_heard.
_REPLACEMENTS = {
    r"\bdob\b": "date of birth",
    r"\bb'?day\b": "birthday",
}


# Students talk to the character directly ("Where were you born?"), but the saved
# questions are written about him ("Where was Swami Vivekananda born?"). So "you"
# questions are rewritten that way before matching. The order matters.
_POLITE_START = re.compile(
    r"^(?:please\s+)?(?:can|could|will|would)\s+you\s+(?:please\s+)?(tell|explain|describe|share)\b",
    re.IGNORECASE,
)
_YOU_TO_HIM = [
    (r"\b(?:were|are) you\b", "was {name}"),
    (r"\b(?:do|did) you\b", "did {name}"),
    (r"\b(?:have|had) you\b", "had {name}"),
    (r"\byou (?:were|are)\b", "{name} was"),
    (r"\byou(?:'ve| have| had)\b", "{name} had"),
    (r"\byourself\b", "himself"),
    (r"\byours?\b", "his"),
    (r"(?<!thank )\byou\b", "{name}"),
]


def clean_question(text: str, profile: Profile, pronouns: bool = True) -> str:
    """Tidy a question for matching: expand short forms and, unless pronouns=False,
    turn questions asked to "you" into questions about him.

    Only English is rewritten that way: in Kannada the verb endings change too, so the saved
    Kannada questions are simply written in both forms.
    """
    text = " ".join(unicodedata.normalize("NFC", text).split())
    for pattern, repl in [*_REPLACEMENTS.items(), *profile.names_heard]:
        text = re.sub(pattern, repl, text, flags=re.IGNORECASE)
    if pronouns and profile.language == "en":
        text = _POLITE_START.sub(r"\1", text)
        for pattern, repl in _YOU_TO_HIM:
            text = re.sub(pattern, repl.format(name=profile.name), text, flags=re.IGNORECASE)
    return text


def _exact_key(text: str) -> str:
    """Lowercase letters/digits only (English or Kannada), for a free exact-match check."""
    text = re.sub("[\u200b-\u200d]", "", text.lower())  # invisible joiners some Kannada keyboards add
    return re.sub(r"[^a-z0-9\u0c80-\u0cff]+", " ", text).strip()


def embed_texts(texts: list[str]) -> np.ndarray:
    """Embed many texts (100 per API call) and return unit-length vectors."""
    from google.genai import types

    client = config.get_client()
    vectors: list[list[float]] = []
    for start in range(0, len(texts), 100):
        result = client.models.embed_content(
            model=config.EMBED_MODEL,
            contents=texts[start : start + 100],
            config=types.EmbedContentConfig(
                task_type="SEMANTIC_SIMILARITY",
                output_dimensionality=config.EMBED_DIM,
            ),
        )
        vectors.extend(e.values for e in result.embeddings)
    arr = np.asarray(vectors, dtype=np.float32)
    norms = np.linalg.norm(arr, axis=1, keepdims=True)
    return arr / np.where(norms == 0, 1, norms)


@dataclass
class Match:
    entry: dict | None  # the saved FAQ entry to use, or None (ask Gemini)
    score: float  # 0..1 similarity of the closest saved question
    how: str  # "exact", "confident", "checked", "none", or "uncertain" (check still to do)
    closest: dict | None = None  # closest saved entry by embedding (for logs)
    candidates: list[dict] | None = None  # top saved entries, for the double-check


CHECK_PROMPT = """A school student is talking to an AI recreation of {person} and asked:
"{question}"
The student may speak to him directly, so "you" and "your" mean {person}
("Where were you born?" means "Where was {person} born?").

Here are saved questions with their answers (written in his own voice):
{options}

Does one of these saved answers directly answer the exact thing the student asked?
An answer that only mentions the same people, places or topic is NOT enough: it must
contain the specific information the student wants.
Reply with only the id in square brackets, for example [birth_date].
If none of them directly answers it, reply [none]."""


def check_with_gemini(question: str, candidates: list[dict], person: str) -> dict | None:
    """Ask a fast model which candidate (if any) really answers the question."""
    from google.genai import errors, types

    from .gemini_answer import _thinking_config

    options = "\n".join(
        f"[{e['id']}] Q: {e['question']}\n    A: {e['answer']}" for e in candidates
    )
    prompt = CHECK_PROMPT.format(person=person, question=question, options=options)
    client = config.get_client()

    def call(thinking):
        return client.models.generate_content(
            model=config.CHECK_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0, max_output_tokens=256, thinking_config=thinking
            ),
        )

    thinking = _thinking_config(config.CHECK_MODEL)
    try:
        response = call(thinking)
    except errors.ClientError as exc:
        if thinking is None or exc.code != 400:
            raise
        response = call(None)

    found = re.search(r"\[([a-z0-9_]+)\]", (response.text or "").lower())
    chosen = found.group(1) if found else "none"
    return next((e for e in candidates if e["id"] == chosen), None)


class FaqMatcher:
    """Finds saved answers for one person."""

    def __init__(self, profile: Profile) -> None:
        self.profile = profile
        self.entries: list[dict] = profile.load_faq()
        self.by_id = {e["id"]: e for e in self.entries}

        # Free exact-match lookup (works even before embeddings are built). The
        # wording as typed is checked first, so "Who are you?" finds the greeting
        # rather than "Who was Swami Vivekananda?".
        self.exact_as_asked: dict[str, str] = {}
        self.exact: dict[str, str] = {}
        for e in self.entries:
            for text in [e["question"], *e.get("variants", [])]:
                self.exact_as_asked.setdefault(_exact_key(clean_question(text, profile, False)), e["id"])
                self.exact.setdefault(_exact_key(clean_question(text, profile)), e["id"])

        # Vectors made by scripts/build_faq.py
        self.ids: list[str] = []
        self.texts: list[str] = []
        self.matrix: np.ndarray | None = None
        self.missing: list[str] = []
        self._load_embeddings()

    def _load_embeddings(self) -> None:
        if not self.profile.embeddings_file.exists():
            self.missing = [e["id"] for e in self.entries]
            return
        data = json.loads(self.profile.embeddings_file.read_text(encoding="utf-8"))
        if data.get("model") != config.EMBED_MODEL or data.get("dim") != config.EMBED_DIM:
            # Vectors from a different model can't be compared with new ones.
            self.missing = [e["id"] for e in self.entries]
            return
        rows = [item for item in data["items"] if item["id"] in self.by_id]
        if rows:
            self.ids = [r["id"] for r in rows]
            self.texts = [r["text"] for r in rows]
            self.matrix = np.asarray([r["vector"] for r in rows], dtype=np.float32)
        have = set(self.ids)
        self.missing = [e["id"] for e in self.entries if e["id"] not in have]

    @property
    def ready(self) -> bool:
        return self.matrix is not None

    def top_candidates(self, qvec: np.ndarray, k: int = 3) -> list[tuple[dict, float]]:
        """The k closest saved entries (one score per entry: its best wording)."""
        scores = self.matrix @ qvec
        best: dict[str, float] = {}
        for i in np.argsort(-scores):
            entry_id = self.ids[i]
            if entry_id not in best:
                best[entry_id] = float(scores[i])
                if len(best) == k:
                    break
        return [(self.by_id[i], s) for i, s in best.items()]

    def match(self, question: str, qvec: np.ndarray | None = None, check: bool = True) -> Match:
        """Decide which saved answer to use, if any.

        score >= ACCEPT_THRESHOLD           -> use the closest saved answer
        CHECK_THRESHOLD <= score < ACCEPT   -> a fast model checks the top 3 candidates
        score < CHECK_THRESHOLD             -> not saved: ask Gemini

        With check=False, the middle case returns how="uncertain" and the caller runs
        resolve() itself (the server does this while Gemini starts writing an answer).
        """
        q = clean_question(question, self.profile)

        exact_id = self.exact_as_asked.get(
            _exact_key(clean_question(question, self.profile, False))
        ) or self.exact.get(_exact_key(q))
        if exact_id:
            entry = self.by_id[exact_id]
            return Match(entry, 1.0, "exact", entry)

        if not self.ready or not config.GEMINI_API_KEY:
            return Match(None, 0.0, "none")

        if qvec is None:
            qvec = embed_texts([q])[0]
        candidates = self.top_candidates(qvec)
        closest, score = candidates[0]

        if score >= config.ACCEPT_THRESHOLD:
            return Match(closest, score, "confident", closest)
        if score < config.CHECK_THRESHOLD:
            return Match(None, score, "none", closest)

        uncertain = Match(None, score, "uncertain", closest, [e for e, _ in candidates])
        return self.resolve(question, uncertain) if check else uncertain

    def resolve(self, question: str, match: Match) -> Match:
        """Run the double-check for an "uncertain" match."""
        try:
            chosen = check_with_gemini(question, match.candidates or [], self.profile.name)
        except Exception:
            log.exception("Answer check failed; using the score alone")
            chosen = match.closest if match.score >= config.FALLBACK_THRESHOLD else None
        return Match(chosen, match.score, "checked" if chosen else "none", match.closest)
