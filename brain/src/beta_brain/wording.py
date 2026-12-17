"""Spots messages worded like known scams, using a small text model that runs in plain Python.

Trained by brain/eval/train_wording.py on the benchmark's dev split. It works on SMS and chat
text in Hindi, English and Hinglish. It is not used for calls: speech is worded too differently.
"""

import json
import math
import re
from collections import Counter
from functools import cache
from pathlib import Path

from beta_contracts import CueKind, RedFlag

from .cues import sentences
from .text import fold

PATH = Path(__file__).parent / "data" / "wording.json"
SIZES = range(2, 6)


def grams(text: str) -> Counter[str]:
    """Letter groups inside each word, with a space marking where the word begins and ends."""
    found: Counter[str] = Counter()
    for word in re.sub(r"\s+", " ", text).split():
        padded = f" {word} "
        for size in SIZES:
            if len(padded) <= size:
                found[padded] += 1
                break
            found.update(padded[i : i + size] for i in range(len(padded) - size + 1))
    return found


def knows_script(text: str) -> bool:
    """The model was trained on Latin and Devanagari letters only."""
    letters = [c for c in text if c.isalpha()]
    known = sum(c.isascii() or "\u0900" <= c <= "\u097f" for c in letters)
    return known >= 0.7 * len(letters)


@cache
def _model() -> dict:
    return json.loads(PATH.read_text())


def scam_probability(text: str) -> float:
    model = _model()
    weights = model["weights"]  # letter group -> [how rare it is, how scam-like it is]
    parts = [
        ((1 + math.log(count)) * weights[gram][0], weights[gram][1])
        for gram, count in grams(fold(text)).items()
        if gram in weights
    ]
    length = math.sqrt(sum(value * value for value, _ in parts)) or 1.0
    total = model["bias"] + sum(value * weight for value, weight in parts) / length
    return 1 / (1 + math.exp(-total))


def wording_flag(text: str) -> RedFlag | None:
    if scam_probability(text) < _model()["threshold"]:
        return None
    worst = max(sentences(text) or [text], key=scam_probability)
    return RedFlag(cue=CueKind.SCAM_WORDING, quote=worst)
