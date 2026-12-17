"""Official advisories. Every quote is copied from its source page.

`uv run python brain/scripts/verify_advisories.py` fetches each page and checks the quote.
"""

import json
from functools import cache
from pathlib import Path

from beta_contracts import Advisory, ScamKind

PATH = Path(__file__).parent / "data" / "advisories.json"


@cache
def all_advisories() -> tuple[Advisory, ...]:
    return tuple(Advisory.model_validate(row) for row in json.loads(PATH.read_text()))


def advisory_for(kind: ScamKind | None) -> Advisory | None:
    if kind is None:
        return None
    return next((a for a in all_advisories() if kind in a.kinds), None)
