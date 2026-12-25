"""Words that captions or speech recognition keep getting wrong, such as "cube control" for kubectl.

What was captured stays as it is. A correction is applied when it is read, so removing one brings the old words back.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

from .models import Cue


def _pattern(wrong: str) -> re.Pattern[str]:
    words = r"\s+".join(re.escape(w) for w in wrong.split())
    return re.compile(rf"(?<![\w-]){words}(?![\w-])", re.I)


def replace_in(text: str, corrections: Iterable[dict[str, Any]]) -> str:
    for c in corrections:
        # A line break inside the match is the start of the next caption, so it has to stay.
        text = _pattern(c["wrong"]).sub(lambda m, right=c["right"]: right + "\n" * m.group().count("\n"), text)
    return text


def correct(cues: list[Cue], corrections: list[dict[str, Any]]) -> list[Cue]:
    """Correct captions, also when a wrong word is split over two of them."""
    if not corrections:
        return cues
    for source in {c.source for c in cues}:
        own = [c for c in cues if c.source == source]
        lines = replace_in("\n".join(" ".join(c.text.split()) for c in own), corrections).split("\n")
        for cue, line in zip(own, lines, strict=True):
            cue.text = line.strip()
    return [c for c in cues if c.text]


def correct_note(value: Any, corrections: list[dict[str, Any]]) -> Any:
    """Correct a stored note. Code that was read from the screen was never misheard, so it is left alone."""
    if isinstance(value, str):
        return replace_in(value, corrections)
    if isinstance(value, list):
        return [correct_note(v, corrections) for v in value]
    if isinstance(value, dict):
        exact = {"code", "output", "name"} if value.get("origin") == "screen" else set()
        return {replace_in(k, corrections): v if k in exact else correct_note(v, corrections) for k, v in value.items()}
    return value
