"""Prepare the saved answers of each voice agent:
  1. embeddings, so student questions can be matched by meaning
  2. a recorded Gemini voice clip for every answer (plus the greeting)

Run it again whenever you edit a faq.json file or add a person. Finished items are skipped, so it is
safe to stop it and run it again (for example after hitting the daily voice limit).

Usage:
    python scripts/build_faq.py                          # everyone: embeddings + voice clips
    python scripts/build_faq.py einstein                 # only one person
    python scripts/build_faq.py --skip-audio             # embeddings only (fast)
    python scripts/build_faq.py einstein --force-audio   # re-record every clip (e.g. new voice)
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

from _common import DailyLimitReached, with_retries

from app import config, tts
from app.matcher import clean_question, embed_texts
from app.profiles import PROFILES, Profile


CLIPS_AT_ONCE = 4  # voice clips recorded side by side; lower it if Gemini often says "rate-limited"


def build_embeddings(profile: Profile, entries: list[dict]) -> None:
    existing: dict[tuple[str, str], list[float]] = {}
    if profile.embeddings_file.exists():
        data = json.loads(profile.embeddings_file.read_text(encoding="utf-8"))
        if data.get("model") == config.EMBED_MODEL and data.get("dim") == config.EMBED_DIM:
            existing = {(i["id"], i["text"]): i["vector"] for i in data["items"]}

    wanted: list[tuple[str, str]] = []
    for e in entries:
        for text in [e["question"], *e.get("variants", [])]:
            key = (e["id"], clean_question(text, profile))
            if key not in wanted:
                wanted.append(key)

    todo = [k for k in wanted if k not in existing]
    print(f"Embeddings: {len(wanted) - len(todo)} ready, {len(todo)} to make")
    if todo:
        vectors = with_retries(lambda: embed_texts([t for _, t in todo]), "embeddings")
        for key, vec in zip(todo, vectors):
            existing[key] = [round(float(x), 6) for x in vec]

    out = {
        "model": config.EMBED_MODEL,
        "dim": config.EMBED_DIM,
        "items": [{"id": i, "text": t, "vector": existing[(i, t)]} for i, t in wanted],
    }
    profile.embeddings_file.write_text(json.dumps(out), encoding="utf-8")
    print(f"  saved {profile.embeddings_file.relative_to(config.ROOT)}")


def build_audio(profile: Profile, entries: list[dict], force: bool) -> bool:
    profile.audio_dir.mkdir(parents=True, exist_ok=True)
    try:
        manifest = json.loads(profile.audio_manifest.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        manifest = {}

    items = [(config.INTRO_ID, profile.intro_text)] + [(e["id"], e["answer"]) for e in entries]
    todo = [
        (i, text)
        for i, text in items
        if force
        or manifest.get(i) != tts.audio_fingerprint(text)
        or not (profile.audio_dir / f"{i}.wav").exists()
    ]
    print(f"Voice clips: {len(items) - len(todo)} ready, {len(todo)} to record "
          f"(voice {profile.voice_name}, model {config.TTS_MODEL})")

    def record(item_id: str, text: str) -> bytes:
        return with_retries(lambda: tts.synthesize(text, profile), item_id)

    limit_reached = ""
    saved = 0
    with ThreadPoolExecutor(max_workers=CLIPS_AT_ONCE) as pool:
        jobs = {pool.submit(record, i, text): (i, text) for i, text in todo}
        try:
            for job in as_completed(jobs):
                if job.cancelled():
                    continue
                item_id, text = jobs[job]
                try:
                    wav = job.result()
                except DailyLimitReached as exc:
                    limit_reached = str(exc)
                    for other in jobs:
                        other.cancel()  # clips already being recorded still finish
                    continue
                # Only this thread writes files, so the manifest can't get mixed up.
                (profile.audio_dir / f"{item_id}.wav").write_bytes(wav)
                manifest[item_id] = tts.audio_fingerprint(text)
                profile.audio_manifest.write_text(json.dumps(manifest, indent=1), encoding="utf-8")
                saved += 1
                print(f"  [{saved}/{len(todo)}] {item_id} done ({(len(wav) - 44) / 48000:.1f}s)", flush=True)
        except BaseException:
            pool.shutdown(wait=False, cancel_futures=True)
            raise

    if limit_reached:
        wait = re.search(r"retry in ([\dhms.]+)", limit_reached)
        when = f"in about {wait.group(1)}" if wait else "tomorrow"
        print(f"\nToday's Gemini voice limit is used up. {len(todo) - saved} clip(s) still to record.")
        print(f"Run this script again {when}: it continues where it stopped.")
        print("Until then, the browser's built-in voice reads those answers.")
        return False
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("people", nargs="*", metavar="person",
                        help=f"who to prepare (default: everyone). Choices: {', '.join(PROFILES)}")
    parser.add_argument("--skip-audio", action="store_true", help="only build embeddings")
    parser.add_argument("--force-audio", action="store_true", help="re-record every clip")
    args = parser.parse_args()
    unknown = [p for p in args.people if p not in PROFILES]
    if unknown:
        parser.error(f"unknown person: {', '.join(unknown)} (choose from {', '.join(PROFILES)})")

    if not config.GEMINI_API_KEY:
        print("GEMINI_API_KEY is missing. Copy .env.example to .env and paste your key.")
        return 1

    for slug in args.people or PROFILES:
        profile = PROFILES[slug]
        entries = profile.load_faq()
        print(f"\n=== {profile.name}: {len(entries)} saved questions ===")
        build_embeddings(profile, entries)
        if not args.skip_audio and not build_audio(profile, entries, args.force_audio):
            return 0
    print("\nAll done. Restart the server if it is running, so it loads the new embeddings.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
