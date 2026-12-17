"""One live call: audio in over a socket, transcript, warnings and alerts out."""

import asyncio
import logging
import re
from collections.abc import AsyncIterator, Awaitable, Callable

from beta_brain import CallAssessor, CueReader, Judge, warning_for
from beta_contracts import (
    AlertEvent,
    CallRecord,
    CueKind,
    EndedEvent,
    Family,
    Parent,
    ReadyEvent,
    RiskLevel,
    ScamKind,
    TranscriptEvent,
    TranscriptSegment,
    Verdict,
    VerdictEvent,
    WarningEvent,
    now,
)
from beta_ears import Sample, Transcriber, pace

from .alerts import Alerts, reached
from .families import Families

log = logging.getLogger(__name__)

Send = Callable[[object], Awaitable[None]]
WARNING_GAP = 15.0  # seconds between spoken warnings, so the parent isn't talked over
MAX_WARNINGS = 3


def hide_codes(
    transcript: list[TranscriptSegment], verdict: Verdict | None
) -> list[TranscriptSegment]:
    """Once a caller has asked for an OTP, digits said after it may be the OTP. Don't keep them."""
    asked = [
        f.segment_seq
        for f in (verdict.flags if verdict else [])
        if f.cue is CueKind.CREDENTIALS and f.segment_seq is not None
    ]
    if not asked:
        return transcript
    return [
        s.model_copy(update={"text": re.sub(r"\d", "•", s.text)}) if s.seq > min(asked) else s
        for s in transcript
    ]


class AudioQueue:
    """Audio from the browser. Drops the oldest sound if transcription falls behind."""

    def __init__(self, limit: int = 300) -> None:
        self._queue: asyncio.Queue[bytes | None] = asyncio.Queue(limit)

    def push(self, data: bytes) -> None:
        self._put(data)

    def close(self) -> None:
        self._put(None)

    def _put(self, item: bytes | None) -> None:
        if self._queue.full():
            self._queue.get_nowait()
        self._queue.put_nowait(item)

    async def __aiter__(self) -> AsyncIterator[bytes]:
        while (data := await self._queue.get()) is not None:
            yield data


class LiveCall:
    def __init__(
        self,
        *,
        family: Family,
        parent: Parent,
        transcriber: Transcriber,
        judge: Judge | None,
        families: Families,
        alerts: Alerts,
        send: Send,
        reader: CueReader | None = None,
        sample: Sample | None = None,
    ) -> None:
        self._family, self._parent = family, parent
        self._transcriber = transcriber
        self._families, self._alerts = families, alerts
        self._send = send
        self._sample = sample
        self._assessor = CallAssessor(judge, reader)
        self._warned: dict[ScamKind, float] = {}
        self._alert: asyncio.Task | None = None
        self._thinking: asyncio.Task | None = None
        self._reading: set[asyncio.Task] = set()
        self.audio = AudioQueue()
        self.record = CallRecord(parent_id=parent.id, sample=sample is not None)

    async def run(self) -> None:
        await self._send(ReadyEvent(call_id=self.record.id, engine=self._transcriber.name))
        source = pace(self._sample.pcm()) if self._sample else aiter(self.audio)
        try:
            async for segment in self._transcriber.stream(source):
                verdict = self._assessor.hear(segment)
                await self._send(TranscriptEvent(segment=segment))
                await self._react(verdict)
                if segment.is_final:
                    self._read(segment)
                self._think_if_needed()
            await asyncio.gather(*self._reading, return_exceptions=True)
            self._think_if_needed()
            while self._thinking:  # let the agent finish reading the last lines
                await asyncio.gather(self._thinking, return_exceptions=True)
                self._think_if_needed()
        finally:
            await self._close()

    def _read(self, segment: TranscriptSegment) -> None:
        async def read() -> None:
            verdict = await self._assessor.read(segment)
            known = self._assessor.line(segment.seq)
            if known.speaker:
                await self._send(TranscriptEvent(segment=known))
            if verdict:
                await self._react(verdict)

        task = asyncio.create_task(read())
        self._reading.add(task)
        task.add_done_callback(self._reading.discard)

    def _think_if_needed(self) -> None:
        if self._thinking and not self._thinking.done():
            return
        self._thinking = None
        if not self._assessor.wants_agent():
            return

        async def think() -> None:
            if verdict := await self._assessor.think():
                await self._react(verdict)

        self._thinking = asyncio.create_task(think())

    async def _react(self, verdict: Verdict) -> None:
        if verdict != self.record.verdict:
            self.record.verdict = verdict
            await self._send(VerdictEvent(verdict=verdict))
        if verdict.level is not RiskLevel.DANGER:
            return
        if self._alert is None:
            self._alert = asyncio.create_task(self._tell_child(verdict))
        kind = verdict.kind or ScamKind.OTHER
        clock = asyncio.get_running_loop().time()
        last = max(self._warned.values(), default=-WARNING_GAP)
        if kind in self._warned or len(self._warned) >= MAX_WARNINGS or clock - last < WARNING_GAP:
            return
        self._warned[kind] = clock
        self.record.warned = True
        await self._send(
            WarningEvent(warning=warning_for(kind, self._parent.lang), verdict=verdict)
        )

    async def _tell_child(self, verdict: Verdict) -> None:
        self._save()
        alert = await self._alerts.raise_alert(
            self._family, self._parent, verdict, "call", self.record.id
        )
        await self._send(
            AlertEvent(
                alert_id=alert.id,
                guardian_name=self._family.guardian.name,
                delivered=reached(alert),
            )
        )

    def _save(self) -> None:
        self.record.transcript = hide_codes(self._assessor.transcript, self.record.verdict)
        self._families.record(self._family.id, self.record)

    async def _close(self) -> None:
        for task in (*self._reading, *filter(None, [self._thinking])):
            task.cancel()
        if self._alert:
            await asyncio.gather(self._alert, return_exceptions=True)
        self.record.ended_at = now()
        if self._assessor.transcript:
            self._save()
        await self._send(EndedEvent(call_id=self.record.id))
