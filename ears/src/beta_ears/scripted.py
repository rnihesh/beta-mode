"""Replays the written lines of a sample call. No speech recognition takes place."""

import asyncio
from collections.abc import AsyncIterator

from beta_contracts import TranscriptSegment

from .samples import Sample


class ScriptedTranscriber:
    name = "scripted"

    def __init__(self, sample: Sample, speed: float = 1.0) -> None:
        self._sample = sample
        self._speed = speed

    async def stream(self, audio: AsyncIterator[bytes]) -> AsyncIterator[TranscriptSegment]:
        clock = 0
        for seq, line in enumerate(self._sample.lines):
            await asyncio.sleep((line.end_ms - clock) / 1000 / self._speed)
            clock = line.end_ms
            yield TranscriptSegment(
                seq=seq, text=line.text, lang=line.lang, start_ms=line.start_ms, end_ms=line.end_ms
            )
