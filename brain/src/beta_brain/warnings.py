"""What Beta Mode says to the parent. Fixed lines, so a model can never put words in its mouth."""

import json
from functools import cache
from pathlib import Path

from beta_contracts import Lang, ScamKind, Warning

from .voices import voice_url

PATH = Path(__file__).parent / "data" / "warnings.json"


@cache
def _lines() -> dict[str, dict[str, str]]:
    return json.loads(PATH.read_text())


def warning_for(kind: ScamKind | None, lang: Lang) -> Warning:
    kind = kind or ScamKind.OTHER
    text = _lines()[lang][kind]
    return Warning(
        kind=kind,
        lang=lang,
        text=text,
        text_en=_lines()[Lang.ENGLISH][kind],
        audio=voice_url(text, lang),
    )


def all_warnings() -> list[Warning]:
    return [warning_for(kind, lang) for lang in Lang for kind in ScamKind]
