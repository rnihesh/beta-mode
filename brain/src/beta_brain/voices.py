"""Recorded voices for fixed lines. brain/scripts/make_voices.py creates them once.

Beta Mode only ever says lines written in advance, so natural speech costs nothing at run time
and starts without delay. When a recording is missing, the browser's own voice is used.
"""

import hashlib
from pathlib import Path

from beta_contracts import Lang

FOLDER = Path(__file__).parent / "data" / "voices"


def voice_file(text: str, lang: Lang) -> Path:
    return FOLDER / f"{lang}-{hashlib.sha256(text.encode()).hexdigest()[:16]}.mp3"


def voice_url(text: str, lang: Lang) -> str:
    path = voice_file(text, lang)
    return f"/api/voices/{path.name}" if path.exists() else ""
