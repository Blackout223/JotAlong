"""Split a lesson into topics where the vocabulary shifts, the speaker moves on or a new slide appears."""

from __future__ import annotations

import re
from collections import Counter
from math import sqrt

from jotalong_core.media import screen_title
from jotalong_core.models import Frame
from jotalong_core.timeline import Sentence

from .text import content_stems, find_tools, key_phrases

MIN_SECONDS = 30
TARGET_SECONDS = 150

_MOVE_ON = re.compile(
    r"^(?:(?:so|okay|ok|now|alright|all right|great|and)[\s,]+)*"
    r"(?:(?:now )?let(?:'|’)?s (?:now )?(?:move on|talk about|look at|take a look|start with|discuss|jump|go ahead"
    r"|see how|create|continue)|next(?:,| up| we| is| let)|moving on|another (?:important |key )?(?:concept|topic|"
    r"thing|type|feature)|the (?:next|second|third|fourth|last|final) (?:thing|one|topic|concept|step|type|part)"
    r"|(?:first|second|third|finally|lastly)(?: of all)?,|to (?:recap|summari[sz]e|wrap up)|in summary)",
    re.I,
)


def split_topics(sentences: list[Sentence], frames: list[Frame]) -> list[tuple[int, int]]:
    """Return [start, stop) sentence index pairs that cover the whole lesson."""
    n = len(sentences)
    if n == 0:
        return []
    length = sentences[-1].end - sentences[0].start
    if length < 2 * MIN_SECONDS or n < 8:
        return [(0, n)]
    bags = [Counter(content_stems(s.text)) for s in sentences]
    slides, last = [], ""
    for frame in frames:
        title = screen_title(frame.lines)
        if title and title != last:
            slides.append(frame.t)
            last = title
    width = 6
    scores = [0.0] * n
    for i in range(1, n):
        left = sum(bags[max(0, i - width) : i], Counter())
        right = sum(bags[i : i + width], Counter())
        both = sqrt(sum(v * v for v in left.values()) * sum(v * v for v in right.values())) or 1
        scores[i] = 1 - sum(left[w] * right[w] for w in left) / both
        if _MOVE_ON.match(sentences[i].text):
            scores[i] += 0.5
        if sentences[i].start - sentences[i - 1].end > 1.5:
            scores[i] += 0.15
        if any(sentences[i - 1].start < t <= sentences[i].start + 3 for t in slides):
            scores[i] += 0.4

    want = max(1, round(length / TARGET_SECONDS)) - 1
    cuts: list[int] = []
    for i in sorted(range(1, n), key=lambda i: -scores[i]):
        t = sentences[i].start
        edges = [sentences[0].start, sentences[-1].end, *(sentences[c].start for c in cuts)]
        if min(abs(t - e) for e in edges) < MIN_SECONDS:
            continue
        # Always follow a clear sign of a new topic, otherwise only cut until the usual size is reached.
        if len(cuts) < want or scores[i] >= 1.1:
            cuts.append(i)
    edges = [0, *sorted(cuts), n]
    return list(zip(edges, edges[1:], strict=False))


def name_topic(sentences: list[Sentence], frames: list[Frame], terms: list[str], used: set[str]) -> str:
    """A slide heading if one was on screen, else the terms defined here, else the dominant phrases."""
    for frame in frames:
        title = screen_title(frame.lines)
        if title and title.lower() not in used:
            used.add(title.lower())
            return title
    phrases = key_phrases(sentences, 6) or find_tools(" ".join(s.text for s in sentences))
    fresh: list[str] = []
    for phrase in [*terms, *phrases]:
        bag = set(content_stems(phrase))
        if phrase.lower() not in used and not any(bag & set(content_stems(f)) for f in fresh):
            fresh.append(phrase)
    fresh = fresh[:2]
    used.update(p.lower() for p in fresh)
    again = not fresh and phrases[:1]
    names = [(find_tools(p) or [p])[0] if len(p.split()) < 3 else p for p in again or fresh]
    title = " and ".join(p if any(c.isupper() for c in p) else p.lower() for p in names)
    if again:
        return f"More on {title}"
    return title[:1].upper() + title[1:] if title else "More on this lesson"
