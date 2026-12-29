"""Shared helpers for the scripts: project import path and polite retrying."""

from __future__ import annotations

import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class DailyLimitReached(Exception):
    """Today's quota is used up; retrying won't help until it resets."""


def status_of(exc: Exception) -> int | None:
    """HTTP status from either Gemini error style (`.code` or `.status_code`)."""
    for attr in ("code", "status_code"):
        value = getattr(exc, attr, None)
        if isinstance(value, int):
            return value
    return None


def with_retries(fn, what: str, attempts: int = 6):
    """Run fn(), waiting and retrying on rate limits (429) and temporary server errors."""
    for attempt in range(attempts):
        try:
            return fn()
        except Exception as exc:
            status = status_of(exc)
            text = str(exc)
            if status == 429 and re.search(r"per ?day|PerDay|daily", text, re.IGNORECASE):
                raise DailyLimitReached(text) from exc
            retryable = status == 429 or (status or 0) >= 500 or re.search("Connection|Timeout", type(exc).__name__)
            if not retryable or attempt == attempts - 1:
                raise
            hint = re.search(r"retry(?:Delay)?['\"]?\s*[:=]?\s*['\"]?(\d+(?:\.\d+)?)s", text)
            wait = float(hint.group(1)) + 1 if hint else min(60, 10 * 2**attempt)
            print(f"\n    {what}: busy or rate-limited ({status}); waiting {wait:.0f}s…", flush=True)
            time.sleep(wait)
