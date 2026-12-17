"""Reads uploaded recordings and paces stored audio like a live call."""

import asyncio
import time
from collections.abc import AsyncIterator

from .base import BYTES_PER_SECOND, SAMPLE_RATE

MAX_SECONDS = 180


class UnreadableMedia(ValueError):
    pass


async def decode_to_pcm(data: bytes) -> bytes:
    process = await asyncio.create_subprocess_exec(
        "ffmpeg", "-v", "error", "-i", "pipe:0", "-t", str(MAX_SECONDS),
        "-f", "s16le", "-ac", "1", "-ar", str(SAMPLE_RATE), "pipe:1",
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )  # fmt: skip
    pcm, _ = await process.communicate(data)
    if process.returncode or not pcm:
        raise UnreadableMedia("That file isn't a recording we can read.")
    return pcm


async def pace(pcm: bytes, speed: float = 1.0) -> AsyncIterator[bytes]:
    """Yield audio in 100 ms pieces. speed=0 sends everything at once."""
    step = BYTES_PER_SECOND // 10
    began = time.monotonic()
    for at in range(0, len(pcm), step):
        yield pcm[at : at + step]
        # Aim for the clock, not for a fixed nap, or small delays add up over a call.
        due = began + (at + step) / BYTES_PER_SECOND / speed if speed else 0
        await asyncio.sleep(max(0, due - time.monotonic()))
