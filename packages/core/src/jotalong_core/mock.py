"""A mock exam from someone's own notes: which term belongs to a definition.

The questions come from the notes, not from the real exam, so a good score says that the notes are known.
"""

from __future__ import annotations

import random
import re
from typing import Any

from .course import mentions, term_key
from .exams import compare, parse
from .models import Lesson, Note
from .render import address

OPTIONS = 4


def _hidden(term: str, text: str) -> str:
    """The definition with its term blanked out, or nothing when that leaves no question."""
    words = r"[\s-]+".join(re.escape(w) for w in re.split(r"[\s-]+", term.strip()))
    masked = re.sub(rf"(?<!\w){words}(?:e?s)?(?!\w)", "_____", text, flags=re.I)
    rest = term_key(masked.replace("_____", " "))
    if len(rest.split()) < 5 or mentions(term_key(term), rest):
        return ""
    return masked if "_____" in masked else f"_____: {masked}"


def questions(exam: dict[str, Any], notes: list[tuple[Lesson, Note]], count: int, seed: int | None = None) -> list[Any]:
    """Up to `count` questions over the domains of an exam, more from those that have more to ask."""
    objectives = parse(exam["text"])
    section: dict[int, str] = {}
    for objective, lessons in zip(objectives, compare(objectives, exam["name"], notes), strict=True):
        for lesson in lessons:
            section.setdefault(lesson.id, objective["section"])
    pool: dict[str, list[dict[str, Any]]] = {}
    terms: dict[str, str] = {}
    for lesson, note in notes:
        if lesson.id not in section:
            continue
        for c in note.concepts:
            key = term_key(c.term)
            if not key or key in terms or c.definition.origin == "extra":
                continue
            terms[key] = c.term
            if not (text := _hidden(c.term, c.definition.text)):
                continue
            t = c.definition.t
            asked = next((q.question for q in note.questions if q.answer and mentions(key, term_key(q.question))), "")
            pool.setdefault(section[lesson.id], []).append(
                {
                    "question": text,
                    "key": key,
                    "section": section[lesson.id],
                    "lesson": lesson.id,
                    "title": lesson.title,
                    "t": t,
                    "link": address(lesson.time_link).replace("{t}", str(int(t))) if lesson.time_link and t else "",
                    "card": asked,  # the question of the note about the same term, for the daily review
                }
            )
    chance = random.Random(seed)  # noqa: S311 - it only shuffles questions
    for found in pool.values():
        chance.shuffle(found)
    out: list[dict[str, Any]] = []
    while len(out) < count and any(pool.values()):
        for found in pool.values():
            if found and len(out) < count:
                out.append(found.pop())
    ready = []
    for q in out:
        key, said = q.pop("key"), term_key(q["question"])
        # A term that is part of the right one, or that the question names, would be no fair choice.
        others = [
            k for k in terms if k != key and not mentions(k, key) and not mentions(key, k) and not mentions(k, said)
        ]
        if len(others) < OPTIONS - 1:
            continue
        options = [key, *chance.sample(others, OPTIONS - 1)]
        chance.shuffle(options)
        ready.append({**q, "options": [terms[k] for k in options], "answer": options.index(key)})
    return ready
