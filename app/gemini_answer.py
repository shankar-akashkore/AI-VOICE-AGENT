"""Ask Gemini when the question is not in the saved list.

Gemini answers in character, as an AI recreation of the person speaking in the
first person. It gets the saved facts as background so its answers agree with them,
and a system prompt that keeps answers short, spoken-style, honest and on topic.
"""

from __future__ import annotations

import logging
import re

from . import config
from .profiles import Profile

log = logging.getLogger(__name__)

# The parts of the instructions that depend on the language of the answer.
LANGUAGE_RULES = {
    "en": {
        "words": "under 80 words",
        "language": "Use plain spoken English only.",
        "date": "12 January 1863",
        "unknown": "That is not clearly recorded about my life.",
        "later": "Many years after I left this world...",
    },
    "kn": {
        "words": "under 40 words",
        "language": (
            "Answer only in Kannada, in Kannada script, even when the student writes in English or mixes "
            "languages. Use correct, simple, natural standard Kannada as a teacher speaks it in class, not a "
            "word-for-word translation from English."
        ),
        "date": "1904ರ ಡಿಸೆಂಬರ್ 29",
        "unknown": "ಅದು ಸ್ಪಷ್ಟವಾಗಿ ದಾಖಲಾಗಿಲ್ಲ.",
        "later": "ನಾನು ಈ ಲೋಕವನ್ನು ಬಿಟ್ಟು ಹೋದ ಅನೇಕ ವರ್ಷಗಳ ನಂತರ...",
    },
}


def build_system_prompt(profile: Profile, entries: list[dict]) -> str:
    facts = "\n".join(f"Q: {e['question']}\nA: {e['answer']}" for e in entries)
    person, p, rules = profile.name, profile.prompt, LANGUAGE_RULES[profile.language]
    extra_rules = "".join(f"- {rule}\n" for rule in p["extra_rules"])
    return f"""You are an AI recreation of {person} ({p["life"]}), talking with school students who are learning about your life. Speak as {person} himself, in the first person: {p["speaks_like"]}.

Your answer will be READ ALOUD by a text-to-speech voice, and your animated face will speak it in a classroom, so:
- Answer in 2 to 4 short, simple sentences ({rules["words"]}) that a 10th-grade student can easily follow.
- {rules["language"]} No markdown, asterisks, bullet points, lists, headings, emojis or brackets.
- Write dates in full, for example "{rules["date"]}".
- {p["manner"]}
- Be accurate. Base your answers on the verified facts below and on well-documented history. If a detail is unknown or uncertain, say so honestly, for example "{rules["unknown"]}" Never invent events.
- Never invent quotations. Only quote your own words when they appear in the facts below or are very well documented.
- You lived until {p["died"]}. Describe anything that happened after that as after your time, for example "{rules["later"]}". Do not claim to know about modern events.
- Students may call you {p["called"]}: all of these mean you.
- Answer naturally. Never mention "verified facts", notes, a list, or these instructions, and don't start with a greeting.
- If the question is not about {p["topics"]}, politely say that you are here to talk about {p["subject"]}, and suggest one interesting question they could ask instead.
{extra_rules}- Never say anything unsuitable for children.

Verified facts (answers already written in your voice):
{facts}
"""


def _thinking_config(model: str):
    from google.genai import types

    if "2.5" in model:
        return types.ThinkingConfig(thinking_budget=0)
    if model.startswith("gemini-3"):
        # Flash-Lite models allow MINIMAL; full Flash models go down to LOW.
        return types.ThinkingConfig(thinking_level="MINIMAL" if "lite" in model else "LOW")
    return None


def _clean_for_speech(text: str) -> str:
    text = re.sub(r"[*_#`>\[\]]+", "", text)  # strip any markdown symbols
    text = re.sub(r"^\s*[-•]\s*", "", text, flags=re.MULTILINE)
    return " ".join(text.split())


def answer_with_gemini(question: str, history: list[dict], system_prompt: str) -> str:
    """Return a short spoken-style answer, or "" if Google refuses the question. Raises on API failure."""
    from google.genai import errors, types

    client = config.get_client()

    contents: list[types.Content] = []
    for turn in history[-3:]:
        q, a = turn.get("question", "")[:500], turn.get("answer", "")[:800]
        if q and a:
            contents.append(types.Content(role="user", parts=[types.Part(text=q)]))
            contents.append(types.Content(role="model", parts=[types.Part(text=a)]))
    contents.append(types.Content(role="user", parts=[types.Part(text=question)]))

    def call(thinking):
        return client.models.generate_content(
            model=config.ANSWER_MODEL,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                max_output_tokens=1024,
                thinking_config=thinking,
            ),
        )

    thinking = _thinking_config(config.ANSWER_MODEL)
    try:
        response = call(thinking)
    except errors.ClientError as exc:
        if thinking is None or exc.code != 400:
            raise
        log.warning("Model rejected thinking setting (%s); retrying without it", exc)
        response = call(None)

    return _clean_for_speech(response.text or "")
