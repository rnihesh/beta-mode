"""Sample calls written for demos and tests. They are scripts, not recordings of real people."""

import json
import wave
from functools import cache
from pathlib import Path

from beta_contracts import Lang
from pydantic import BaseModel

FOLDER = Path(__file__).parent / "sample_calls"


class Line(BaseModel):
    text: str
    lang: Lang
    voice: str = ""
    start_ms: int = 0
    end_ms: int = 0


class Sample(BaseModel):
    id: str
    title: str
    is_scam: bool
    lines: list[Line]

    @property
    def audio_path(self) -> Path:
        return FOLDER / f"{self.id}.wav"

    def pcm(self) -> bytes:
        with wave.open(str(self.audio_path)) as audio:
            return audio.readframes(audio.getnframes())


@cache
def list_samples() -> tuple[Sample, ...]:
    return tuple(
        Sample.model_validate(json.loads(p.read_text())) for p in sorted(FOLDER.glob("*.json"))
    )


def get_sample(sample_id: str) -> Sample | None:
    return next((s for s in list_samples() if s.id == sample_id), None)
