"""Live transcription with Amazon Transcribe, switching languages within one call."""

import asyncio
from collections.abc import AsyncIterator, Sequence

from amazon_transcribe.client import TranscribeStreamingClient
from beta_contracts import Lang, TranscriptSegment

from .base import BYTES_PER_SECOND, SAMPLE_RATE

CHUNK = BYTES_PER_SECOND // 10  # 100 ms, the size AWS recommends


def to_lang(code: str | None) -> Lang | None:
    prefix = (code or "").split("-")[0]
    return Lang(prefix) if prefix in set(Lang) else None


class SegmentNumbers:
    """Maps Transcribe result ids to our running sequence numbers."""

    def __init__(self) -> None:
        self._seen: dict[str, int] = {}

    def of(self, result_id: str) -> int:
        return self._seen.setdefault(result_id, len(self._seen))


def to_segment(result, numbers: SegmentNumbers) -> TranscriptSegment | None:
    text = result.alternatives[0].transcript.strip() if result.alternatives else ""
    if not text:
        return None
    return TranscriptSegment(
        seq=numbers.of(result.result_id),
        text=text,
        lang=to_lang(result.language_code),
        is_final=not result.is_partial,
        start_ms=int((result.start_time or 0) * 1000),
        end_ms=int((result.end_time or 0) * 1000),
    )


class AwsTranscriber:
    name = "amazon-transcribe"

    def __init__(
        self,
        region: str,
        languages: Sequence[Lang],
        client: TranscribeStreamingClient | None = None,
    ) -> None:
        self._client = client or TranscribeStreamingClient(region=region)
        self._languages = [f"{lang}-IN" for lang in languages]

    async def stream(self, audio: AsyncIterator[bytes]) -> AsyncIterator[TranscriptSegment]:
        session = await self._client.start_stream_transcription(
            language_code=None,
            identify_multiple_languages=True,
            language_options=self._languages,
            media_sample_rate_hz=SAMPLE_RATE,
            media_encoding="pcm",
            enable_partial_results_stabilization=True,
            partial_results_stability="high",
        )

        async def send() -> None:
            try:
                async for data in audio:
                    for at in range(0, len(data), CHUNK):
                        await session.input_stream.send_audio_event(
                            audio_chunk=data[at : at + CHUNK]
                        )
            finally:
                await session.input_stream.end_stream()

        numbers = SegmentNumbers()
        sender = asyncio.create_task(send())
        try:
            async for event in session.output_stream:
                for result in event.transcript.results if hasattr(event, "transcript") else []:
                    if segment := to_segment(result, numbers):
                        yield segment
            await sender
        finally:
            sender.cancel()
