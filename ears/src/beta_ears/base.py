from collections.abc import AsyncIterator
from typing import Protocol

from beta_contracts import TranscriptSegment

SAMPLE_RATE = 16_000
BYTES_PER_SECOND = SAMPLE_RATE * 2


class Transcriber(Protocol):
    """Turns 16 kHz mono PCM16 into segments.

    A segment may be sent several times with the same `seq` while the speaker is still
    talking. The last one for a `seq` has `is_final=True`.
    """

    name: str

    def stream(self, audio: AsyncIterator[bytes]) -> AsyncIterator[TranscriptSegment]: ...
