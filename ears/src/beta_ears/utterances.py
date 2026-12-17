"""Cuts a live PCM stream into utterances at pauses. Used by the local engine only."""

import array
import math
from collections.abc import AsyncIterator
from dataclasses import dataclass

from .base import BYTES_PER_SECOND

FRAME_MS = 30
FRAME = BYTES_PER_SECOND * FRAME_MS // 1000


@dataclass(frozen=True)
class Utterance:
    pcm: bytes
    start_ms: int
    end_ms: int


def loudness(frame: bytes) -> float:
    samples = array.array("h", frame)
    return math.sqrt(sum(s * s for s in samples) / max(1, len(samples)))


async def split_utterances(
    audio: AsyncIterator[bytes],
    *,
    threshold: float = 350,
    pause_ms: int = 450,
    max_ms: int = 6000,
    min_speech_ms: int = 240,
) -> AsyncIterator[Utterance]:
    pending = b""
    held: list[bytes] = []
    clock = speech = quiet = start = 0

    def take() -> Utterance | None:
        nonlocal held, speech, quiet
        ready = Utterance(b"".join(held), start, clock) if speech >= min_speech_ms else None
        held, speech, quiet = [], 0, 0
        return ready

    async for data in audio:
        pending += data
        while len(pending) >= FRAME:
            frame, pending = pending[:FRAME], pending[FRAME:]
            loud = loudness(frame) >= threshold
            if not held and not loud:
                clock += FRAME_MS
                continue
            if not held:
                start = clock
            held.append(frame)
            clock += FRAME_MS
            speech += FRAME_MS if loud else 0
            quiet = 0 if loud else quiet + FRAME_MS
            if (quiet >= pause_ms or clock - start >= max_ms) and (done := take()):
                yield done
            elif quiet >= pause_ms:
                take()
    if held and (done := take()):
        yield done
