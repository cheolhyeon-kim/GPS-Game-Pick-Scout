"""Review text -> whether each aspect is mentioned.

Review text is never stored. While collecting, each review is read once,
reduced to 0/1 flags ("which aspects does it mention?") and discarded. Only per-game
counts are kept in the repository and the app.
"""
from __future__ import annotations

import re

from .config import ASPECTS

ASPECT_NAMES: list[str] = list(ASPECTS)


def _compile(words: list[str]) -> re.Pattern:
    """Build a regex: word boundaries for Latin words, plain substring matching for Hangul."""
    parts = []
    for w in words:
        if re.fullmatch(r"[a-z0-9 \-]+", w):
            parts.append(r"(?<![a-z0-9])" + re.escape(w) + r"(?![a-z0-9])")
        else:
            parts.append(re.escape(w))
    return re.compile("|".join(parts))


_PATTERNS: dict[str, re.Pattern] = {name: _compile(words) for name, words in ASPECTS.items()}


def aspect_flags(text: str) -> list[int]:
    """0/1 per aspect for one review, in ASPECT_NAMES order."""
    low = (text or "").lower()
    return [1 if _PATTERNS[name].search(low) else 0 for name in ASPECT_NAMES]


def has_text(text: str) -> bool:
    """Is the review long enough to count toward the summary?"""
    return len((text or "").strip()) >= 15
