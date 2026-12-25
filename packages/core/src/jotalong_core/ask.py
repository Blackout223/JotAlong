"""Find the parts of all notes that answer a question.

This compares words, so it works the same in both editions. With AI, a model then writes an answer from what was
found here, and the parts stay next to it as the source.
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterator
from dataclasses import asdict, dataclass
from functools import partial
from typing import Any

from .course import term_key
from .models import Item, Lesson, Note
from .render import address
from .storage import Store
from .timeline import merge_sources, to_sentences

MAX_FOUND = 8
MAX_LESSONS = 6  # whose transcripts are read as well
ENOUGH = 0.34  # share of the question that a part must be about
_NO_MEANING = frozenset(
    "a about am an and any are as at be been between but by can could course did difference different do doe does"
    " explain find for from get give had has have how i if in into is it its lesson make me mean meaning my note"
    " of on or our say should so tell than that the their them there these they thing this to use used using versu"
    " versus video vs was we were what when where which who why will with work would you your".split()
)

_ANNOUNCES = re.compile(r"(?:\w+ )?in this (?:lesson|video|lecture|module|section)\b", re.I)


@dataclass
class Passage:
    lesson: int
    title: str
    course: str
    kind: str  # concept | point | code | said
    text: str
    t: float | None = None
    link: str = ""
    term: str = ""  # what a definition explains
    added: bool = False  # written by a model and not found in the lesson


def _stem(word: str) -> str:
    for end in ("ing", "ed", "e"):
        if len(word) - len(end) > 3 and word.endswith(end):
            word = word[: -len(end)]
    return word[:7]  # "encryption" and "encrypted" stay apart, "deployment" and "deploy" meet in `_same`


def stems(text: str) -> set[str]:
    return {_stem(w) for w in term_key(text).split() if w not in _NO_MEANING}


def _same(a: str, b: str) -> bool:
    short, long = sorted((a, b), key=len)
    return a == b or len(short) >= 5 and long.startswith(short) or len(short) >= 6 and short[:6] == long[:6]


def _passage(lesson: Lesson, kind: str, text: str, t: float | None, added: bool = False, term: str = "") -> Passage:
    link = address(lesson.time_link).replace("{t}", str(int(t))) if lesson.time_link and t is not None else ""
    return Passage(lesson.id, lesson.title, lesson.course, kind, text, t, link, term, added)


def _named(term: str, text: str) -> str:
    """A point that says what it is about, also away from the note it stands in."""
    begins = re.sub(r"^(?:an?|the) ", "", term_key(text)).startswith(term_key(term))
    return text if begins or not term else f"{term}: {text}"


def _parts(lesson: Lesson, note: Note) -> Iterator[Passage]:
    part = partial(_passage, lesson)

    def item(i: Item) -> Passage:
        return part("point", _named(i.term, i.text), i.t, i.origin == "extra")

    for c in note.concepts:
        yield part("concept", _named(c.term, c.definition.text), c.definition.t, c.definition.origin == "extra", c.term)
    for table in note.comparisons:
        for aspect, *values in table.rows:
            told = "; ".join(f"{t}: {v}" for t, v in zip(table.things, values, strict=False) if v)
            yield part("point", f"{aspect}. {told}", None)
    for topic in note.topics:
        above = ""
        for point in topic.points:
            found = item(point)
            if point.level and above:
                found.text = _named(above.rstrip(".:"), found.text)
            elif not point.level:
                above = point.text if len(point.text.split()) <= 8 else ""
            yield found
    yield from map(item, [*note.takeaways, *note.examples])
    for c in note.commands:
        about = c.explanation or c.said
        yield part("code", f"{c.code}\n{about}".strip(), c.t, bool(c.explanation))


def find(store: Store, question: str) -> list[Passage]:
    """The best parts for a question, best first. Empty when nothing is really about it."""
    wanted = stems(question)
    if not wanted:
        return []
    notes = store.notes()
    parts = [p for lesson, note in notes for p in _parts(lesson, note)]
    rows = store.heard([w for w in re.findall(r"\w+", question) if stems(w)], 60)
    for lesson_id in list(dict.fromkeys(r["lesson_id"] for r in rows))[:MAX_LESSONS]:
        lesson = store.lesson(lesson_id)
        said = [
            s
            for s in to_sentences(merge_sources(store.cues(lesson_id)))
            if len(s.text.split()) > 5 and not _ANNOUNCES.match(s.text)
        ]
        parts += [_passage(lesson, "said", s.text, s.start) for s in said]
    # "MFA" also finds "Multi-factor authentication".
    bags = [stems(p.text) | {"".join(w[0] for w in term_key(p.term).split())} for p in parts]
    has = [{w for w in wanted if any(_same(w, x) for x in bag)} for bag in bags]
    # A word that every lesson uses says little about which part is meant.
    worth = {w: math.log(1 + len(parts) / (1 + sum(w in h for h in has))) for w in wanted}
    known = {w for w in wanted if any(w in h for h in has)}
    if len(known) < len(wanted) / 2:
        return []  # the question is about something that no lesson mentions
    total = sum(worth[w] * (1 if w in known else 0.5) for w in wanted)

    def value(n: int, covered: set[str]) -> float:
        part = parts[n]
        score = sum(worth[w] * (0.4 if w in covered else 1) for w in has[n]) / total
        term = stems(part.term)
        asked = bool(term) and all(any(_same(x, w) for w in wanted) for x in term)
        score += 0.35 * asked
        score += {"concept": 0.12, "point": 0.08, "code": 0.05, "said": 0.0}[part.kind]
        return score - 0.04 * (len(part.text.split()) > 45) - 0.1 * (len(bags[n]) < 4)

    left = [n for n, h in enumerate(has) if h]
    out: list[int] = []
    covered: set[str] = set()
    while left and len(out) < MAX_FOUND:
        best = max(left, key=lambda n: (value(n, covered), -n))
        if sum(worth[w] for w in has[best]) < ENOUGH * total:
            left.remove(best)
            continue
        left.remove(best)
        if any(len(bags[best] & bags[n]) > 0.7 * min(len(bags[best]), len(bags[n])) for n in out):
            continue  # another part says the same
        out.append(best)
        covered |= has[best]
    return [parts[n] for n in out]


def to_dicts(found: list[Passage]) -> list[dict[str, Any]]:
    return [asdict(p) for p in found]


def as_notes(found: list[Passage]) -> list[str]:
    """What the model reads. The title tells it which subject a short point is about."""
    return [f"({p.title}) {' '.join(p.text.split())[:500]}" for p in found]
