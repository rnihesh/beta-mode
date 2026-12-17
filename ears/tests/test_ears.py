import asyncio
import math
import struct
import time
from types import SimpleNamespace as NS

import httpx
import pytest
from beta_contracts import Lang
from beta_ears import (
    call_languages,
    decode_to_pcm,
    get_sample,
    list_samples,
    make_transcriber,
    pace,
)
from beta_ears.aws_transcribe import AwsTranscriber, SegmentNumbers, to_segment
from beta_ears.local_whisper import pick_language
from beta_ears.media import UnreadableMedia
from beta_ears.sarvam import SarvamTranscriber
from beta_ears.scripted import ScriptedTranscriber
from beta_ears.utterances import split_utterances


def tone(ms: int, level: int = 8000) -> bytes:
    return b"".join(struct.pack("<h", int(level * math.sin(i / 5))) for i in range(16 * ms))


async def feed(*parts: bytes):
    for part in parts:
        yield part


def result(text: str, *, rid="a", partial=False, lang="hi-IN"):
    return NS(
        result_id=rid, alternatives=[NS(transcript=text)], is_partial=partial,
        language_code=lang, start_time=1.5, end_time=2.0,
    )  # fmt: skip


async def test_pauses_split_speech_into_utterances():
    audio = feed(tone(600), tone(600, 0), tone(900), tone(600, 0))
    found = [u async for u in split_utterances(audio)]
    assert len(found) == 2
    assert abs(found[1].start_ms - 1200) <= 60


async def test_long_speech_is_cut_so_warnings_are_not_delayed():
    found = [u async for u in split_utterances(feed(tone(13_000)), max_ms=6000)]
    assert len(found) == 3


async def test_clicks_are_ignored():
    found = [u async for u in split_utterances(feed(tone(60), tone(900, 0)))]
    assert found == []


def test_transcribe_partials_keep_one_number():
    numbers = SegmentNumbers()
    first = to_segment(result("मैं सीबीआई", partial=True), numbers)
    last = to_segment(result("मैं सीबीआई से"), numbers)
    other = to_segment(result("hello", rid="b", lang="en-IN"), numbers)
    assert (first.seq, last.seq, other.seq) == (0, 0, 1)
    assert not first.is_final and last.is_final
    assert other.lang is Lang.ENGLISH and last.start_ms == 1500


async def test_aws_stream_sends_audio_and_yields_segments():
    sent: list[bytes] = []

    class Input:
        async def send_audio_event(self, audio_chunk):
            sent.append(audio_chunk)

        async def end_stream(self):
            sent.append(b"end")

    async def output():
        yield NS(transcript=NS(results=[result("नमस्ते")]))

    class Client:
        async def start_stream_transcription(self, **options):
            assert options["language_options"] == ["te-IN", "hi-IN", "en-IN"]
            return NS(input_stream=Input(), output_stream=output())

    found = [
        s
        async for s in AwsTranscriber("ap-south-1", call_languages(Lang.TELUGU), Client()).stream(
            feed(b"x" * 7000)
        )
    ]
    assert [s.text for s in found] == ["नमस्ते"]
    assert [len(s) for s in sent] == [3200, 3200, 600, 3]


@pytest.mark.parametrize("sample", list_samples(), ids=lambda s: s.id)
def test_samples_have_audio_that_matches_the_script(sample):
    assert len(sample.pcm()) / 32 >= sample.lines[-1].end_ms


async def test_scripted_engine_replays_the_lines():
    sample = get_sample("wedding")
    found = [s async for s in ScriptedTranscriber(sample, speed=1000).stream(feed())]
    assert [s.text for s in found] == [line.text for line in sample.lines]


async def test_recordings_are_decoded_and_junk_is_refused():
    pcm = await decode_to_pcm(get_sample("wedding").audio_path.read_bytes())
    assert len(pcm) == len(get_sample("wedding").pcm())
    with pytest.raises(UnreadableMedia):
        await decode_to_pcm(b"not audio")


async def test_pace_keeps_time():
    began = time.monotonic()
    async for _ in pace(b"\0" * 32_000, speed=2):
        await asyncio.sleep(0.01)  # the listener is a little slow
    assert 0.45 < time.monotonic() - began < 0.6


async def test_pace_loses_nothing():
    assert b"".join([p async for p in pace(b"ab" * 5000, speed=0)]) == b"ab" * 5000


async def test_sarvam_sends_each_sentence_and_survives_one_failure():
    replies = iter(
        [
            httpx.Response(503),
            httpx.Response(200, json={"transcript": "నమస్కారం", "language_code": "te-IN"}),
        ]
    )
    web = httpx.AsyncClient(transport=httpx.MockTransport(lambda request: next(replies)))
    audio = feed(tone(600), tone(600, 0), tone(600), tone(600, 0))
    found = [s async for s in SarvamTranscriber("KEY", web).stream(audio)]
    assert [(s.seq, s.text, s.lang) for s in found] == [(0, "నమస్కారం", Lang.TELUGU)]


def test_parents_language_wins_unless_another_is_clear():
    expected = call_languages(Lang.TELUGU)
    assert pick_language(expected, {"hi": 0.5, "te": 0.3}) is Lang.TELUGU
    assert pick_language(expected, {"hi": 0.95}) is Lang.HINDI
    assert pick_language(expected, {"ur": 0.9}) is Lang.TELUGU


def test_scripted_needs_a_sample():
    with pytest.raises(ValueError):
        make_transcriber("scripted", region="ap-south-1", languages=[Lang.HINDI])
