"""Combines the fast patterns with the slower agent into one verdict."""

import asyncio
import logging
import time

from beta_contracts import RedFlag, TranscriptSegment, Verdict

from .advisories import advisory_for
from .agent import Judge, Judgement
from .cues import find_cues, find_cues_in_call, score, score_message
from .kinds import DANGER_AT, kind_for, level_for
from .system_one import CueReader, Reading
from .wording import knows_script, wording_flag

log = logging.getLogger(__name__)

AGENT_TIMEOUT = 12.0
AGENT_EVERY = 3  # final segments between agent reads when nothing suspicious was heard


def _verdict(risk: int, flags: list[RedFlag], **rest) -> Verdict:
    kind = rest.pop("kind", None) or kind_for(flags)
    level = level_for(risk)
    return Verdict(
        risk=risk,
        level=level,
        kind=kind if level != "safe" else None,
        flags=flags,
        advisory=advisory_for(kind) if level != "safe" else None,
        **rest,
    )


def _merge(first: list[RedFlag], second: list[RedFlag]) -> list[RedFlag]:
    """One flag per cue. The first list wins, and within a list the earliest flag."""
    merged: dict = {}
    for flag in [*first, *second]:
        merged.setdefault(flag.cue, flag)
    return list(merged.values())


async def _ask(judge: Judge, text: str, *, is_call: bool) -> Judgement | None:
    try:
        async with asyncio.timeout(AGENT_TIMEOUT if is_call else AGENT_TIMEOUT * 2):
            return await judge.judge(text, is_call=is_call)
    except Exception as error:
        log.warning("agent failed, staying with rules: %s", type(error).__name__)
        return None


async def _read(reader: CueReader, line: str, earlier: str, seq: int | None) -> Reading:
    try:
        return await reader.read(line, earlier, seq)
    except Exception as error:
        log.warning("cue reader failed, staying with rules: %s", type(error).__name__)
        return Reading()


async def check_message(
    text: str, judge: Judge | None = None, reader: CueReader | None = None
) -> Verdict:
    """One message, no rush. Danger if the agent or the offline models are sure: they miss
    different scams. Below that, the agent has the better judgement."""
    began = time.perf_counter()
    flags = find_cues(text)
    if wording := wording_flag(text):
        flags.append(wording)
    # On Hindi and English messages the wording model alone does better. It never saw the rest.
    if reader and judge is None and not knows_script(text):
        flags = _merge(flags, (await _read(reader, text, "", None)).flags)
    answer = await _ask(judge, text, is_call=False) if judge else None
    took = int((time.perf_counter() - began) * 1000)
    if answer is None:
        engine = "reader" if reader and not knows_script(text) else "rules"
        return _verdict(score_message(flags), flags, engine=engine, latency_ms=took)
    offline = score_message(flags)
    if offline >= DANGER_AT > answer.risk:
        return _verdict(offline, _merge(flags, answer.flags), engine="rules", latency_ms=took)
    return _verdict(
        answer.risk,
        _merge(answer.flags, flags) if answer.risk >= DANGER_AT else answer.flags,
        kind=answer.kind,
        reason=answer.reason,
        engine="agent",
        latency_ms=took,
    )


class CallAssessor:
    """Follows one live call.

    Three speeds. `hear` is instant and runs on every partial line. `read` takes a fraction of a
    second and understands one finished line. `think` asks the agent to weigh the whole call and
    can take seconds. Callers run the last two beside the audio. Danger never drops back during a call: the
    scammer changing the subject doesn't make it safe.
    """

    def __init__(self, judge: Judge | None = None, reader: CueReader | None = None) -> None:
        self._judge = judge
        self._reader = reader
        self._read_flags: dict[int, list[RedFlag]] = {}
        self._segments: dict[int, TranscriptSegment] = {}
        self._answer: Judgement | None = None
        self._read_up_to = 0
        self._peak: Verdict | None = None

    @property
    def transcript(self) -> list[TranscriptSegment]:
        return [self._segments[seq] for seq in sorted(self._segments)]

    def hear(self, segment: TranscriptSegment) -> Verdict:
        self._segments[segment.seq] = segment
        return self._decide()

    async def read(self, segment: TranscriptSegment) -> Verdict | None:
        """Ask the fast reader about one finished line. None when it learned nothing new."""
        if self._reader is None or not segment.is_final:
            return None
        earlier = "\n".join(s.text for s in self.transcript if s.seq < segment.seq)
        reading = await _read(self._reader, segment.text, earlier, segment.seq)
        if reading.speaker:
            heard = self._segments[segment.seq]
            self._segments[segment.seq] = heard.model_copy(update={"speaker": reading.speaker})
        if not reading.flags:
            return None
        self._read_flags[segment.seq] = reading.flags
        return self._decide()

    def _flags(self) -> list[RedFlag]:
        read = [f for seq in sorted(self._read_flags) for f in self._read_flags[seq]]
        return _merge(find_cues_in_call(self.transcript), read)

    def line(self, seq: int) -> TranscriptSegment:
        return self._segments[seq]

    def wants_agent(self) -> bool:
        if self._judge is None:
            return False
        unread = sum(s.is_final for s in self._segments.values()) - self._read_up_to
        return unread > 0 and (unread >= AGENT_EVERY or score(self._flags()) > 0)

    async def think(self) -> Verdict | None:
        final = [s for s in self.transcript if s.is_final]
        if self._judge is None or not final:
            return None
        self._read_up_to = len(final)
        began = time.perf_counter()
        answer = await _ask(self._judge, "\n".join(s.text for s in final), is_call=True)
        if answer is None:
            return None
        self._answer = answer
        return self._decide(int((time.perf_counter() - began) * 1000))

    def _decide(self, latency_ms: int = 0) -> Verdict:
        flags = self._flags()
        risk, answer = score(flags), self._answer
        if answer is None:
            engine = "reader" if self._read_flags else "rules"
            now = _verdict(risk, flags, engine=engine, latency_ms=latency_ms)
        elif risk >= DANGER_AT:
            now = _verdict(
                max(risk, answer.risk), _merge(flags, answer.flags),
                reason=answer.reason, engine="rules+agent", latency_ms=latency_ms,
            )  # fmt: skip
        else:
            # Below danger the agent has the better judgement, including when it says "ordinary".
            now = _verdict(
                answer.risk, _merge(answer.flags, flags) if answer.risk >= 30 else answer.flags,
                kind=answer.kind, reason=answer.reason, engine="agent", latency_ms=latency_ms,
            )  # fmt: skip
        if self._peak and self._peak.risk >= DANGER_AT and now.risk < self._peak.risk:
            return self._peak
        self._peak = now
        return now
