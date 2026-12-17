"""Live transcription with Sarvam Saaras, in 22 Indian languages and English.

Speech is cut at pauses and each piece is sent once, so silence costs nothing. The language is
detected for every piece, which suits callers who switch between languages.
"""

import io
import logging
import wave
from collections.abc import AsyncIterator

import httpx
from beta_contracts import Lang, TranscriptSegment

from .base import SAMPLE_RATE
from .utterances import split_utterances

log = logging.getLogger(__name__)
URL = "https://api.sarvam.ai/speech-to-text"
MAX_FAILURES = 4


def to_wav(pcm: bytes) -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(SAMPLE_RATE)
        file.writeframes(pcm)
    return out.getvalue()


def to_lang(code: str | None) -> Lang | None:
    prefix = (code or "").split("-")[0].replace("od", "or")
    return Lang(prefix) if prefix in set(Lang) else None


class SarvamTranscriber:
    name = "sarvam-saaras"

    def __init__(self, key: str, http: httpx.AsyncClient | None = None) -> None:
        if not key:
            raise ValueError("EARS_ENGINE=sarvam needs SARVAM_API_KEY")
        self._headers = {"api-subscription-key": key}
        self._http = http or httpx.AsyncClient(timeout=15)

    async def stream(self, audio: AsyncIterator[bytes]) -> AsyncIterator[TranscriptSegment]:
        seq = failures = 0
        async for part in split_utterances(audio):
            try:
                reply = await self._http.post(
                    URL,
                    headers=self._headers,
                    files={"file": ("speech.wav", to_wav(part.pcm), "audio/wav")},
                    data={"model": "saaras:v4", "language_code": "unknown"},
                )
                reply.raise_for_status()
            except httpx.HTTPError as error:
                # One lost sentence is better than a guard that stops listening.
                failures += 1
                log.warning("a piece of speech was lost: %s", type(error).__name__)
                if failures >= MAX_FAILURES:
                    raise
                continue
            failures = 0
            body = reply.json()
            if text := (body.get("transcript") or "").strip():
                yield TranscriptSegment(
                    seq=seq,
                    text=text,
                    lang=to_lang(body.get("language_code")),
                    start_ms=part.start_ms,
                    end_ms=part.end_ms,
                )
                seq += 1
