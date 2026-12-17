from collections.abc import Sequence

from beta_contracts import Lang

from .base import Transcriber
from .samples import Sample
from .scripted import ScriptedTranscriber


def call_languages(*home: Lang) -> list[Lang]:
    """The parent's language first, then Hindi and English, which callers everywhere also use."""
    return list(dict.fromkeys([*home, Lang.HINDI, Lang.ENGLISH]))


def make_transcriber(
    engine: str,
    *,
    region: str,
    languages: Sequence[Lang],
    sarvam_key: str = "",
    sample: Sample | None = None,
) -> Transcriber:
    if engine == "transcribe":
        from .aws_transcribe import AwsTranscriber

        return AwsTranscriber(region, languages)
    if engine == "whisper":
        from .local_whisper import WhisperTranscriber

        return WhisperTranscriber(languages)
    if engine == "sarvam":
        from .sarvam import SarvamTranscriber

        return SarvamTranscriber(sarvam_key)
    if engine == "scripted":
        if sample is None:
            raise ValueError("The scripted engine can only play sample calls.")
        return ScriptedTranscriber(sample)
    raise ValueError(f"Unknown EARS_ENGINE: {engine}")
