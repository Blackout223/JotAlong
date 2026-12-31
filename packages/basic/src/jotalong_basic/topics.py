"""Split a lesson into topics where the vocabulary shifts, the speaker moves on or a new slide appears."""

from __future__ import annotations

import re
from collections import Counter
from math import sqrt

from jotalong_core.media import screen_title
from jotalong_core.models import Block, Frame
from jotalong_core.timeline import Sentence

from .extract import find_snippets
from .slides import is_page, read_slide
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


def slide_title(frame: Frame) -> str:
    """The heading of a slide. The logo of a web page is not one, and neither is a line of code."""
    if slide := read_slide(frame):
        title = slide.title
    else:
        title = "" if is_page(frame.lines) else screen_title(frame.lines)
    code = [x.strip() for snippet in find_snippets([frame]) for x in snippet.code.split("\n")] if title else []
    return "" if title in code else title


def split_topics(sentences: list[Sentence], frames: list[Frame]) -> list[tuple[int, int]]:
    """Return [start, stop) sentence index pairs that cover the whole lesson."""
    n = len(sentences)
    if n == 0:
        return []
    length = sentences[-1].end - sentences[0].start
    if length < 2 * MIN_SECONDS or n < 8:
        return [(0, n)]
    bags = [Counter(content_stems(s.text)) for s in sentences]
    slides: list[tuple[float, float]] = []  # when a new slide appears, and how clear a sign that is
    last = ""
    for frame in frames:
        title = slide_title(frame)
        if title and title != last:
            slides.append((frame.t, 0.9 if read_slide(frame) else 0.4))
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
        scores[i] += max((s for t, s in slides if sentences[i - 1].start < t <= sentences[i].start + 3), default=0)

    want = max(1, round(length / TARGET_SECONDS)) - 1
    cuts: list[int] = []
    for i in sorted(range(1, n), key=lambda i: -scores[i]):
        t = sentences[i].start
        edges = [sentences[0].start, sentences[-1].end, *(sentences[c].start for c in cuts)]
        if min(abs(t - e) for e in edges) < MIN_SECONDS:
            continue
        # Always follow a clear sign of a new topic, otherwise only cut until the usual size is reached.
        # Where slides mark the topics, shifts in vocabulary only cut long stretches.
        around = min(e for e in edges if e > t) - max(e for e in edges if e <= t)
        if scores[i] >= 1.1 or len(cuts) < want and (len(slides) < 2 or around > 1.5 * TARGET_SECONDS):
            cuts.append(i)
    edges = [0, *sorted(cuts), n]
    return list(zip(edges, edges[1:], strict=False))


def begins(sentences: list[Sentence], frames: list[Frame], i: int, page: list[Block] = ()) -> float:
    """When the topic that starts at sentence i begins. Its slide or heading often comes before the next sentence."""
    if i <= 0:
        return 0.0
    if i >= len(sentences):
        return float("inf")
    before, start = sentences[i - 1].start, sentences[i].start
    if page:
        own = next((b.number for b in reversed(page) if b.t <= start), 0)
        return min((b.t for b in page if b.number == own and b.kind != "text" and before < b.t < start), default=start)
    return min((f.t for f in frames if before < f.t < start and read_slide(f)), default=start)


def name_topic(sentences: list[Sentence], frames: list[Frame], terms: list[str], used: set[str]) -> str:
    """A slide heading if one was on screen, else the terms defined here, else the dominant phrases."""
    for frame in frames:
        title = slide_title(frame)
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
