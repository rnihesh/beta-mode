"""Listen to every recorded line with Sarvam Saaras and flag any that don't match the text.

uv run --env-file .env python brain/scripts/check_voices.py      # all, about Rs 8
    uv run --env-file .env python brain/scripts/check_voices.py en te
"""

import asyncio
import os
import re
import sys
from difflib import SequenceMatcher

import httpx
from beta_brain.text import fold
from beta_brain.voices import voice_file
from make_voices import cast

URL = "https://api.sarvam.ai/speech-to-text"
GOOD = 0.8


def letters(text: str) -> str:
    return re.sub(r"[\W_]+", "", fold(text))


async def main(only: set[str]) -> int:
    headers = {"api-subscription-key": os.environ["SARVAM_API_KEY"]}
    gate, poor = asyncio.Semaphore(3), 0
    async with httpx.AsyncClient(headers=headers, timeout=60) as web:

        async def check(text: str, lang: str) -> tuple[float, str, str, str]:
            sound = voice_file(text, lang).read_bytes()
            async with gate:
                for _ in range(6):
                    reply = await web.post(
                        URL,
                        files={"file": ("line.mp3", sound, "audio/mpeg")},
                        data={
                            "model": "saaras:v4",
                            "language_code": "od-IN" if lang == "or" else f"{lang}-IN",
                        },
                    )
                    if reply.status_code != 429:
                        break
                    await asyncio.sleep(20)
            reply.raise_for_status()
            heard = reply.json()["transcript"]
            match = SequenceMatcher(None, letters(text), letters(heard), autojunk=False).ratio()
            return match, lang, text, heard

        results = await asyncio.gather(
            *(check(t, lang) for t, lang in cast() if lang in only or not only)
        )
    for match, lang, text, heard in sorted(results):
        if match < GOOD:
            poor += 1
            print(f"{match:.2f} {lang}\n   want  {text}\n   heard {heard}")
    average = sum(r[0] for r in results) / len(results)
    print(f"{len(results)} lines, average match {average:.2f}, {poor} below {GOOD}")
    return 1 if poor else 0


sys.exit(asyncio.run(main(set(sys.argv[1:]))))
