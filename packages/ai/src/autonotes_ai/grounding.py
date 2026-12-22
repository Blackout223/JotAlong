"""Check what a model wrote against the lesson it was given.

This compares words, numbers and names. It catches invented facts and wrong versions well. It cannot
catch a sentence that uses the right words to say the wrong thing, so the notes are labelled as AI.
"""

from __future__ import annotations

import re

from autonotes_basic.text import content_stems
from autonotes_core.timeline import Sentence

_EXACT = re.compile(r"\d+(?:[.:/]\d+)*%?|\b[\w-]*[a-z][A-Z]\w*|\b\w+(?:[._/]\w+)+|(?<!\w)--?[a-z][\w-]+")
_NUMBER_WORDS = dict(
    zip("zero one two three four five six seven eight nine ten".split(), map(str, range(11)), strict=True)
)


class Source:
    """The text of a lesson, or of one part, prepared for checking."""

    def __init__(self, sentences: list[Sentence], extra: str = "") -> None:
        self.sentences = sentences
        self.bags = [set(content_stems(s.text)) for s in sentences]
        self.all = set().union(*self.bags, content_stems(extra)) if self.bags else set(content_stems(extra))
        text = " ".join(s.text for s in sentences) + " " + extra
        self.flat = re.sub(r"\s+", " ", text).lower()
        self.numbers = set(re.findall(r"\d+", text)) | {
            n for w, n in _NUMBER_WORDS.items() if re.search(rf"\b{w}\b", self.flat)
        }

    def supports(self, text: str, share: float = 0.6) -> bool:
        """Do the meaningful words of this text come from the lesson?"""
        bag = set(content_stems(text))
        if not bag or len(bag & self.all) / len(bag) < share:
            return False
        return all(self._has(token) for token in _EXACT.findall(text))

    def _has(self, token: str) -> bool:
        if token.lower() in self.flat or token[-1:] == "s" and token[:-1].lower() in self.flat:
            return True  # "ReplicaSets" is backed by "ReplicaSet"
        digits = re.findall(r"\d+", token)
        return bool(digits) and token[:1].isdigit() and all(d in self.numbers for d in digits)

    def locate(self, text: str, lines: list[int] | None = None) -> float | None:
        """Start time of the sentence that backs this text, preferring the lines the model named."""
        bag = set(content_stems(text))

        def overlap(i: int) -> float:
            return len(bag & self.bags[i]) / (len(bag) or 1)

        named = [n - 1 for n in lines or [] if 0 < n <= len(self.sentences)]
        good = [i for i in named if overlap(i) >= 0.15]
        if good:
            return self.sentences[min(good)].start
        best = max(range(len(self.sentences)), key=overlap, default=None)
        return self.sentences[best].start if best is not None and overlap(best) >= 0.3 else None
