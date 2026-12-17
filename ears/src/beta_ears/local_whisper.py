"""Offline transcription with faster-whisper, so the live guard can be tested without AWS.

Install with `uv sync --extra local`. The general model downloads on first use and handles Hindi,
English and Tamil. For Telugu it writes nonsense, so fetch a model trained for that language:
see ears/scripts/get_language_model.py.
"""

import asyncio
from collections.abc import AsyncIterator, Sequence
from functools import cache
from pathlib import Path

from beta_contracts import Lang, TranscriptSegment

from .utterances import split_utterances

FOLDER = Path(".cache/whisper")
SURE = 0.8


def pick_language(expected: Sequence[Lang], scores: dict[str, float]) -> Lang:
    """The parent's language comes first in `expected` and wins unless another is clear.

    The general model often hears Telugu as Hindi, but rarely with confidence.
    """
    best = max(expected, key=lambda lang: scores.get(lang.value, 0))
    return best if scores.get(best.value, 0) >= SURE else expected[0]


@cache
def load_model(name: str):
    try:
        from faster_whisper import WhisperModel
    except ImportError as error:
        raise RuntimeError("Local transcription needs: uv sync --extra local") from error
    return WhisperModel(name, compute_type="int8", download_root=str(FOLDER))


class WhisperTranscriber:
    name = "local-whisper"

    def __init__(self, languages: Sequence[Lang], model: str = "small") -> None:
        self._model = model
        self._languages = languages

    def _transcribe(self, pcm: bytes) -> tuple[str, Lang]:
        import numpy as np

        audio = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768
        model = load_model(self._model)
        guess, _, scores = model.detect_language(audio)
        ranked = dict(scores or [(guess, 1.0)])
        lang = pick_language(self._languages, ranked)
        if (special := FOLDER / lang.value).exists():
            model = load_model(str(special))
        parts, _ = model.transcribe(
            audio,
            language=lang.value,
            beam_size=1,
            condition_on_previous_text=False,
            without_timestamps=special.exists(),
        )
        return " ".join(p.text.strip() for p in parts if p.no_speech_prob < 0.6).strip(), lang

    async def stream(self, audio: AsyncIterator[bytes]) -> AsyncIterator[TranscriptSegment]:
        seq = 0
        async for part in split_utterances(audio):
            text, lang = await asyncio.to_thread(self._transcribe, part.pcm)
            if text:
                yield TranscriptSegment(
                    seq=seq, text=text, lang=lang, start_ms=part.start_ms, end_ms=part.end_ms
                )
                seq += 1
