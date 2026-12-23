"""Check what a model wrote against the lesson it was given.

This compares words, numbers and names. It catches invented facts, wrong versions, and a statement
moved from one thing to another ("an Ingress keeps its address" when a Service does). It cannot always
catch a sentence that uses the right words to say the wrong thing, so the notes are labelled as AI.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from lessoncairn_basic.text import content_stems
from lessoncairn_core.timeline import Sentence

_EXACT = re.compile(r"\d+(?:[.:/]\d+)*%?|\b[\w-]*[a-z][A-Z]\w*|\b\w+(?:[._/]\w+)+|(?<!\w)--?[a-z][\w-]+")
_NUMBER_WORDS = dict(
    zip("zero one two three four five six seven eight nine ten".split(), map(str, range(11)), strict=True)
)

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z])")


class Source:
    """The text of a lesson, or of one part, prepared for checking."""

    def __init__(self, sentences: list[Sentence], extra: str = "", earlier: Iterable[str] = ()) -> None:
        self.sentences = sentences
        self.earlier = [set(content_stems(x)) for x in earlier]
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
        if not bag or len(bag & self.all) / len(bag) < share or self.without_mix_ups(text) != text:
            return False
        return all(self._has(token) for token in _EXACT.findall(text))

    def without_mix_ups(self, text: str) -> str:
        """Leave out sentences that repeat the lesson but say it about something else in the lesson."""
        parts = _SENTENCE_END.split(text)
        kept = [p for p in parts if not self._mixed_up(p)]
        return text if len(kept) == len(parts) else " ".join(kept)

    def _mixed_up(self, sentence: str) -> bool:
        stems = content_stems(sentence)
        bag = set(stems)
        if len(bag) < 4 or stems[0] not in self.all:
            return False
        shared = max((len(bag & b) for b in self.bags), default=0)
        closest = [s for s, b in zip(self.sentences, self.bags, strict=True) if len(bag & b) == shared]
        if shared / len(bag) < 0.7:
            return False
        # Every sentence it could come from must be about another thing.
        subjects = [content_stems(s.text) for s in closest]
        return all(stems[0] not in s and s[0] not in bag for s in subjects)

    def _has(self, token: str) -> bool:
        if token.lower() in self.flat or token[-1:] == "s" and token[:-1].lower() in self.flat:
            return True  # "ReplicaSets" is backed by "ReplicaSet"
        digits = re.findall(r"\d+", token)
        return bool(digits) and token[:1].isdigit() and all(d in self.numbers for d in digits)

    def from_elsewhere(self, text: str) -> bool:
        """Was this copied from an earlier lesson that the model was shown for context?

        It is true there, but dating it to this lesson would name the wrong source.
        """
        bag = set(content_stems(text))
        if not bag:
            return False
        before = max((len(bag & b) for b in self.earlier), default=0) / len(bag)
        here = max((len(bag & b) for b in self.bags), default=0) / len(bag)
        return before >= 0.7 and before > here + 0.15

    def locate(self, text: str, lines: list[int] | None = None) -> float | None:
        """Start time of the sentence that backs this text, preferring the lines the model named.

        Models often name a whole range of lines, so only the ones that match about as well as the best count.
        """
        bag = set(content_stems(text))

        def overlap(i: int) -> float:
            return len(bag & self.bags[i]) / (len(bag) or 1)

        named = [n - 1 for n in lines or [] if 0 < n <= len(self.sentences)]
        best = max(range(len(self.sentences)), key=overlap, default=None)
        good = [i for i in named if overlap(i) >= max(0.15, 0.8 * overlap(best))]
        if good:
            return self.sentences[min(good)].start
        return self.sentences[best].start if best is not None and overlap(best) >= 0.3 else None
