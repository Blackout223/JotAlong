"""Find the parts of all notes that answer a question.

This compares words, so it works the same in both editions. With AI, parts that say the same in other words can join
them (see meaning.py), and a model can write an answer from what was found. The parts stay next to it as the source.
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterator
from dataclasses import asdict, dataclass, field
from functools import partial
from itertools import zip_longest
from typing import Any

from .course import term_key
from .meaning import Near, key
from .models import Item, Lesson, Note
from .render import address
from .storage import Store
from .timeline import merge_sources, to_sentences

MAX_FOUND = 8
MAX_LESSONS = 6  # whose transcripts are read as well
MAX_ANSWER = 3  # parts that answer without a model, each from another lesson
SHOWN_FOR = 120  # seconds that a screenshot may be older than the words that go with it
AS_GOOD = 0.8  # of the best part, for another lesson to join the answer
ENOUGH = 0.34  # share of the question that a part must be about
_NO_MEANING = frozenset(
    "a about am an and any are as at be been between but by can could course did difference different do doe does"
    " explain find for from get give had has have how i if in into is it its lesson make me mean meaning my note"
    " of on or our say should so tell than that the their them there these they thing this to use used using versu"
    " versus video vs was we were what when where which who why will with work would you your".split()
)

_COMPARES = re.compile(r"\b(?:difference|differ|differs|versus|vs|compared?|compares|between|or)\b", re.I)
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
    teacher: str = ""
    near: bool = False  # found by its meaning only
    fits: float = 0.0  # how much of the question it is about, by words
    frame: int | None = None  # the screenshot that was on screen
    also: list[dict[str, Any]] = field(default_factory=list)  # other lessons that say the same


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
    t = None if lesson.reading else t
    link = address(lesson.time_link).replace("{t}", str(int(t))) if lesson.time_link and t is not None else ""
    return Passage(lesson.id, lesson.title, lesson.course, kind, text, t, link, term, added, lesson.teacher)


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


def _spoken(store: Store, lesson: Lesson) -> list[Passage]:
    return [
        _passage(lesson, "said", s.text, s.start)
        for s in to_sentences(merge_sources(store.cues(lesson.id)))
        if len(s.text.split()) > 5 and not _ANNOUNCES.match(s.text)
    ]


def about(p: Passage) -> str:
    """What a model compares by meaning. The title tells it which subject a short point is about."""
    return f"{p.title}. {p.text}"


def texts(store: Store, lesson: Lesson, note: Note) -> list[str]:
    """Everything of a lesson that can be found."""
    return [about(p) for p in (*_parts(lesson, note), *_spoken(store, lesson))]


def find(store: Store, question: str, course_id: int | None = None, near: Near | None = None) -> list[Passage]:
    """The best parts for a question, best first. Empty when nothing is really about it.

    `near` are the parts that a model found close in meaning. Parts found both ways lead, then the two take turns.
    """
    near = near or {}
    wanted = stems(question)
    notes = store.notes(course_id)
    lessons = {lesson.id: lesson for lesson, _ in notes}
    parts = [p for lesson, note in notes for p in _parts(lesson, note)]
    rows = store.heard([w for w in re.findall(r"\w+", question) if stems(w)], 60)
    heard = [n for n in dict.fromkeys(r["lesson_id"] for r in rows) if n in lessons][:MAX_LESSONS]
    for lesson_id in dict.fromkeys((*heard, *(n for n, _ in near if n in lessons))):
        parts += _spoken(store, lessons[lesson_id])
    # "MFA" also finds "Multi-factor authentication".
    bags = [stems(p.text) | {"".join(w[0] for w in term_key(p.term).split())} for p in parts]

    def same(a: int, b: int) -> bool:
        return len(bags[a] & bags[b]) > 0.7 * min(len(bags[a]), len(bags[b]))

    by_words = _by_words(parts, bags, wanted)
    scores = {n: near.get((p.lesson, key(about(p))), 0.0) for n, p in enumerate(parts)} if near else {}
    by_meaning = sorted((n for n, s in scores.items() if s), key=lambda n: -scores[n])
    both = [n for n in by_words if n in by_meaning]
    turns = [n for pair in zip_longest(by_words, by_meaning) for n in pair if n is not None]
    out: list[int] = []
    for n in (*both, *turns):
        if n in out:
            continue
        if twin := next((o for o in out if same(n, o)), None):
            _say_also(parts[twin], parts[n])
        elif len(out) < MAX_FOUND:
            out.append(n)
    for n in out:
        p = parts[n]
        p.near = n not in by_words
        for other in by_words.get(n, []):
            _say_also(p, parts[other])
        if p.t is not None:
            before = [f for f in store.shots(p.lesson) if p.t - SHOWN_FOR <= f["t"] <= p.t + 2]
            p.frame = before[-1]["id"] if before else None
    return [parts[n] for n in out]


def _say_also(kept: Passage, other: Passage) -> None:
    if other.lesson not in {kept.lesson, *(a["lesson"] for a in kept.also)}:
        kept.also.append({k: getattr(other, k) for k in ("lesson", "title", "course", "t", "link")})


def _by_words(parts: list[Passage], bags: list[set[str]], wanted: set[str]) -> dict[int, list[int]]:
    """The parts that share words with a question, best first, each with the parts that say the same."""
    if not wanted:
        return {}
    has = [{w for w in wanted if any(_same(w, x) for x in bag)} for bag in bags]
    # A word that every lesson uses says little about which part is meant.
    worth = {w: math.log(1 + len(parts) / (1 + sum(w in h for h in has))) for w in wanted}
    known = {w for w in wanted if any(w in h for h in has)}
    if len(known) < len(wanted) / 2:
        return {}  # the question is about something that no lesson mentions
    total = sum(worth[w] * (1 if w in known else 0.5) for w in wanted)

    def value(n: int, covered: set[str]) -> float:
        part = parts[n]
        score = sum(worth[w] * (0.4 if w in covered else 1) for w in has[n]) / total
        term = stems(part.term)
        asked = bool(term) and all(any(_same(x, w) for w in wanted) for x in term)
        score += 0.35 * asked
        score += {"concept": 0.12, "point": 0.08, "code": 0.05, "said": 0.0}[part.kind]
        return score - 0.04 * (len(part.text.split()) > 45) - 0.1 * (len(bags[n]) < 4)

    left = [n for n, h in enumerate(has) if h and sum(worth[w] for w in h) >= ENOUGH * total]
    out: dict[int, list[int]] = {}
    covered: set[str] = set()
    while left and len(out) < MAX_FOUND:
        best = max(left, key=lambda n: (value(n, covered), -n))
        left.remove(best)
        parts[best].fits = value(best, set())
        twin = next((n for n in out if len(bags[best] & bags[n]) > 0.7 * min(len(bags[best]), len(bags[n]))), None)
        if twin is not None:
            out[twin].append(best)  # another part says the same
            continue
        out[best] = []
        covered |= has[best]
    return out


def answer(question: str, found: list[Passage]) -> list[int]:
    """An answer without a model: the best part, and what other lessons say that fits as well. Numbers from 1.

    A question about the difference between things gets one part about each of them.
    """
    said = [n for n, p in enumerate(found, 1) if not p.added]
    if not said:
        return []
    if _COMPARES.search(question):
        each = [next((n for n in said if _is_about(found[n - 1], w)), None) for w in sorted(stems(question))]
        if len(found_each := sorted({n for n in each if n})) > 1:
            return found_each[:MAX_ANSWER]
    out = said[:1]
    best = found[out[0] - 1]
    for n in said[1:]:
        p = found[n - 1]
        if not p.near and p.fits >= AS_GOOD * best.fits > 0 and p.lesson not in {found[o - 1].lesson for o in out}:
            out.append(n)
    return out[:MAX_ANSWER]


def _is_about(p: Passage, word: str) -> bool:
    """Does it explain this one thing? "NodePort opens a port on every node" is about NodePort."""
    start = re.sub(r"^(?:an?|the) ", "", term_key(p.term or p.text)).split()[:1]
    return p.kind != "code" and bool(start) and _same(_stem(start[0]), word)


def to_dicts(found: list[Passage]) -> list[dict[str, Any]]:
    return [asdict(p) for p in found]


def as_notes(found: list[Passage]) -> list[str]:
    """What the model reads. The title tells it which subject a short point is about."""
    return [f"({p.title}) {' '.join(p.text.split())[:500]}" for p in found]
