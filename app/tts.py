"""Turn answer text into natural speech with Gemini text-to-speech.

Current Gemini TTS models (gemini-3.8-flash-tts, gemini-3.8-flash-lite-tts) are used
through the Interactions API on API version v1beta.
Every clip is peak-normalised so all answers play at the same, loud-but-clean level.
"""

from __future__ import annotations

import base64
import hashlib
import io
import wave

import numpy as np

from . import config
from .profiles import Profile

TARGET_PEAK = 0.89  # about -1 dBFS: as loud as possible without distortion
MAX_GAIN = 6.0  # never boost very quiet audio (or silence) more than this


SAMPLE_RATE = 24000  # Gemini TTS: 24 kHz, 16-bit, mono, little-endian


def _create(text: str, profile: Profile, mime_type: str, stream: bool):
    return config.get_client().interactions.create(
        model=config.TTS_MODEL,
        api_version="v1beta",
        input=[
            {
                "type": "text",
                "text": text,
                # How to say it (this instruction is not read aloud).
                "annotations": [{"type": "speech_metadata", "style": profile.speaking_style}],
            }
        ],
        response_format={"type": "audio", "mime_type": mime_type, "sample_rate": SAMPLE_RATE},
        generation_config={"speech_config": [{"voice": profile.voice_name}]},
        stream=stream,
    )


def stream_pcm(text: str, profile: Profile):
    """Yield raw PCM chunks as soon as Gemini produces them (first audio in ~3-4 s).

    Used for live answers, so the student hears the start of the answer while
    the rest is still being generated.
    """
    for event in _create(text, profile, "audio/l16", stream=True):
        delta = getattr(event, "delta", None)
        if delta is not None and getattr(delta, "type", None) == "audio" and delta.data:
            yield base64.b64decode(delta.data)


def _request_audio(text: str, profile: Profile) -> bytes:
    """Ask the TTS model to speak `text`; return the WAV file bytes it sends back."""
    interaction = _create(text, profile, "audio/wav", stream=False)
    audio = interaction.output_audio
    if audio is None or not audio.data:
        raise RuntimeError(f"TTS returned no audio (status: {interaction.status})")
    data = audio.data
    return base64.b64decode(data) if isinstance(data, str) else bytes(data)


def _read_pcm(audio: bytes) -> tuple[bytes, int]:
    """Return (16-bit mono PCM bytes, sample rate) from WAV bytes (or raw 24 kHz PCM)."""
    if audio[:4] != b"RIFF":
        return audio, 24000
    with wave.open(io.BytesIO(audio)) as w:
        pcm = w.readframes(w.getnframes())
        if w.getsampwidth() != 2:
            raise RuntimeError(f"Unexpected sample width {w.getsampwidth()}")
        if w.getnchannels() == 2:
            pcm = np.frombuffer(pcm, "<i2")[::2].tobytes()
        return pcm, w.getframerate()


def _normalise(pcm: bytes) -> bytes:
    samples = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768.0
    peak = float(np.max(np.abs(samples))) if samples.size else 0.0
    if peak > 0:
        samples *= min(TARGET_PEAK / peak, MAX_GAIN)
    return (np.clip(samples, -1.0, 1.0) * 32767).astype("<i2").tobytes()


def to_wav(pcm: bytes, rate: int) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
    return buf.getvalue()


def audio_fingerprint(text: str) -> str:
    """Changes whenever the answer text changes, so stale recordings are never played."""
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def synthesize(text: str, profile: Profile) -> bytes:
    """Return a loud, clean WAV file (bytes) speaking `text` in this person's voice.
    Raises on failure."""
    pcm, rate = _read_pcm(_request_audio(text, profile))
    return to_wav(_normalise(pcm), rate)
