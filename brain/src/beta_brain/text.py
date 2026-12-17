"""Makes spelling variants of the same word compare equal."""

import unicodedata

_INVISIBLE = dict.fromkeys(map(ord, "\u200b\u200c\u200d\ufeff"))
_NUKTAS = dict.fromkeys(map(ord, "\u093c\u0a3c"))


def drop_marks(text: str) -> str:
    """Remove joiners and the Hindi and Punjabi nukta, so फ़ोन and फोन match."""
    plain = unicodedata.normalize("NFD", text.translate(_INVISIBLE)).translate(_NUKTAS)
    return unicodedata.normalize("NFC", plain)


def fold(text: str) -> str:
    return drop_marks(text).lower().replace("’", "'")
