"""Check the Gemini API key and models before building or running the app.

It makes three tiny test calls (answer, embedding, voice) and saves the voice test
to logs/setup_test.wav so you can listen to it.

Usage:  python scripts/check_setup.py
"""

from __future__ import annotations

import sys

from _common import ROOT

from app import config


def main() -> int:
    if not config.GEMINI_API_KEY:
        print("✗ GEMINI_API_KEY is missing. Copy .env.example to .env and paste your key.")
        print("  Get a free key at https://aistudio.google.com/apikey")
        return 1
    print("✓ API key found in .env")

    client = config.get_client()
    failed = False

    def check(label: str, fn) -> None:
        nonlocal failed
        try:
            detail = fn()
            print(f"✓ {label}: {detail}")
        except Exception as exc:  # show the real reason
            failed = True
            print(f"✗ {label}: {type(exc).__name__}: {exc}")

    def answer():
        from app.gemini_answer import answer_with_gemini

        text = answer_with_gemini(
            "In one short sentence, where was Swami Vivekananda born?", [], "Answer briefly."
        )
        return f"{config.ANSWER_MODEL} says: {text}"

    def double_check():
        from app.matcher import check_with_gemini

        entry = {"id": "birth_date", "question": "When was he born?", "answer": "On 12 January 1863."}
        chosen = check_with_gemini("What is his date of birth?", [entry], "Swami Vivekananda")
        return f"{config.CHECK_MODEL} picked {chosen['id'] if chosen else 'none'} (expected birth_date)"

    def embedding():
        from app.matcher import embed_texts

        vec = embed_texts(["When was Swami Vivekananda born?"])[0]
        return f"{config.EMBED_MODEL} returned a {len(vec)}-number vector"

    def voice():
        from app import tts
        from app.profiles import PROFILES

        profile = next(iter(PROFILES.values()))
        wav = tts.synthesize("Namaste! The voice is working.", profile)
        out = ROOT / "logs" / "setup_test.wav"
        out.parent.mkdir(exist_ok=True)
        out.write_bytes(wav)
        return f"{config.TTS_MODEL} / voice {profile.voice_name} → saved {out.relative_to(ROOT)}"

    check("Answer model", answer)
    check("Double-check model", double_check)
    check("Embedding model", embedding)
    check("Voice model", voice)

    if failed:
        print("\nSome checks failed. Models your key can use:")
        try:
            for m in client.models.list():
                name = m.name.removeprefix("models/")
                if any(k in name for k in ("flash", "tts", "embedding")):
                    print("   ", name)
        except Exception as exc:
            print(f"    (could not list models: {exc})")
        print("Voice (TTS) models are not shown in this list. In December 2026 they are")
        print("    gemini-3.8-flash-tts and gemini-3.8-flash-lite-tts (see ai.google.dev/gemini-api/docs/models).")
        print("Put the right names in .env (ANSWER_MODEL, CHECK_MODEL, EMBED_MODEL, TTS_MODEL) and run again.")
        return 1
    print("\nAll good! Next: python scripts/build_faq.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
