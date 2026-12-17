"""Ears: audio in, transcript segments out."""

from .base import SAMPLE_RATE, Transcriber
from .factory import call_languages, make_transcriber
from .media import UnreadableMedia, decode_to_pcm, pace
from .samples import Sample, get_sample, list_samples

__all__ = [
    "SAMPLE_RATE",
    "Sample",
    "Transcriber",
    "UnreadableMedia",
    "call_languages",
    "decode_to_pcm",
    "get_sample",
    "list_samples",
    "make_transcriber",
    "pace",
]
