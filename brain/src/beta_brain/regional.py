"""Scam cues in nine more Indian languages, built from the word lists in regional_words.json.

These are plain word lists, so anyone who speaks the language can correct them without touching
code. They catch the clear cases at once; the agent reads the same languages with more care.
"""

import json
import re
from functools import cache
from pathlib import Path

from beta_contracts import CueKind as C

from .text import fold

PATH = Path(__file__).parent / "data" / "regional_words.json"
GAP = r"[^.!?।\n]{0,60}?"

# A cue needs one word from each list, in either order.
_RECIPES: list[tuple[C, tuple[str, ...]]] = [
    (C.AUTHORITY, ("authority",)),
    (C.ACCUSATION, ("accusation",)),
    (C.ARREST_THREAT, ("arrest",)),
    (C.ISOLATION, ("nobody", "dont_tell")),
    (C.ISOLATION, ("phone", "dont_cut")),
    (C.CREDENTIALS, ("secret", "tell")),
    (C.REMOTE_ACCESS, ("remote",)),
    (C.MONEY, ("money", "send")),
    (C.URGENCY, ("urgent",)),
    (C.ACCOUNT_BLOCK, ("account", "blocked")),
    (C.SIM_BLOCK, ("sim", "blocked")),
    (C.UTILITY_CUT, ("power", "cut")),
    (C.PARCEL, ("parcel", "held")),
    (C.PRIZE_OR_JOB, ("prize",)),
    (C.FAMILY_EMERGENCY, ("kin", "trouble")),
]


def _any(words: list[str]) -> str:
    return "(?:" + "|".join(re.escape(fold(w)) for w in words) + ")"


@cache
def _rules() -> list[tuple[C, re.Pattern, re.Pattern | None]]:
    rules = []
    for words in json.loads(PATH.read_text()).values():
        # In some languages "don't tell" contains the word "tell", so a "no" cancels it.
        no = re.compile(_any(words["negation"])) if "negation" in words else None
        for cue, recipe in _RECIPES:
            parts = [_any(words[name]) for name in recipe]
            pattern = "|".join({GAP.join(parts), GAP.join(reversed(parts))})
            cancel = no if cue in (C.CREDENTIALS, C.MONEY) else None
            rules.append((cue, re.compile(pattern), cancel))
    return rules


def regional_cues(folded_sentence: str) -> set[C]:
    if folded_sentence.isascii():
        return set()
    return {
        cue
        for cue, pattern, cancel in _rules()
        if pattern.search(folded_sentence) and not (cancel and cancel.search(folded_sentence))
    }
