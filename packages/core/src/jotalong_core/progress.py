"""How far somebody is with each lesson, and what to do next. Counted from what they did, never guessed."""

from __future__ import annotations

from datetime import date
from typing import Any

from . import review, scenarios
from .course import term_key
from .lab import build_lab
from .storage import Store, now

NEXT = 5  # suggestions


def tick(store: Store, lesson_id: int, key: str, done: bool) -> None:
    """Remember that a step of a lab was done."""
    if done:
        store.run("INSERT OR REPLACE INTO practised VALUES (?, 'step', ?, 1, ?)", lesson_id, key, now())
    else:
        store.run("DELETE FROM practised WHERE lesson_id = ? AND kind = 'step' AND key = ?", lesson_id, key)


def ticked(store: Store, lesson_id: int) -> list[str]:
    return [r["key"] for r in store.rows("SELECT key FROM practised WHERE lesson_id = ? AND kind = 'step'", lesson_id)]


def answered(store: Store, lesson_id: int, key: str, right: bool) -> None:
    """Remember how the last try of a scenario question went."""
    store.run("INSERT OR REPLACE INTO practised VALUES (?, 'scenario', ?, ?, ?)", lesson_id, key, right, now())


def overview(store: Store, today: date | None = None) -> dict[str, Any]:
    today = today or date.today()
    asked = {(r["lesson_id"], r["card"]): r for r in store.rows("SELECT * FROM reviews")}
    did: dict[tuple[int, str], dict[str, int]] = {}
    for r in store.rows("SELECT * FROM practised"):
        did.setdefault((r["lesson_id"], r["kind"]), {})[r["key"]] = r["good"]
    ids = {r["name"]: r["id"] for r in store.rows("SELECT id, name FROM courses")}
    courses: dict[str, dict[str, Any]] = {}
    labs, missed, untested = [], [], []
    notes = store.notes()
    situations: dict[int, list[str]] = {}
    for q in scenarios.build(notes, notes, seed=0):
        situations.setdefault(q["lesson"], []).append(q["key"])
    for lesson, note in notes:
        cards = {term_key(q.question) for q in note.questions if q.answer}
        steps = [asked[lesson.id, c]["step"] for c in cards if (lesson.id, c) in asked]
        known = sum(s >= review.KNOWN_WELL for s in steps)
        row: dict[str, Any] = {
            "id": lesson.id,
            "title": lesson.title,
            "number": lesson.number,
            "questions": {"all": len(cards), "known": known, "learning": len(steps) - known},
            "lab": None,
        }
        done = did.get((lesson.id, "step"), {})
        if lab := build_lab(lesson, note):
            finished = [s for s in lab.steps if s.key in done]
            row["lab"] = {"all": len(lab.steps), "done": len(finished)}
            left = sum(c.key not in done for c in lab.clean)
            changed = any(s.kind != "look" for s in finished)
            labs.append((lesson, lab, len(finished), left if changed else 0))
        tried = did.get((lesson.id, "scenario"), {})
        mine = situations.get(lesson.id, [])
        row["scenarios"] = {"all": len(mine), "right": sum(tried.get(k, 0) for k in mine)}
        missed.append((lesson, sum(tried.get(k) == 0 for k in mine)))
        if cards and not steps:
            untested.append(lesson)
        course = courses.setdefault(lesson.course, {"id": ids.get(lesson.course), "name": lesson.course, "lessons": []})
        course["lessons"].append(row)
    return {
        "courses": list(courses.values()),
        "next": _next(store, today, labs, missed, untested)[:NEXT],
        "exams": _scores(store),
    }


def _next(store: Store, today: date, labs: list, missed: list, untested: list) -> list[dict[str, str]]:
    """What helps most now. What can cost money comes first."""
    out = []

    def add(text: str, href: str) -> None:
        out.append({"text": text, "href": href})

    for lesson, lab, _, left in labs:
        if left and lab.costs:
            add(f"Clean up the lab of {lesson.title}. What it made can cost money.", f"#/lab/{lesson.id}")
    if count := review.due(store, today)["due"]:
        add(f"Answer the {count} question{'' if count == 1 else 's'} of today's review.", "#/review")
    for spot in review.weak(store)[:1]:
        t = spot["questions"][0]["t"]
        place = f"#/learn/{spot['lesson']}/{int(t)}" if t is not None else f"#/lesson/{spot['lesson']}"
        about = spot["topic"] if spot["topic"] == spot["title"] else f"{spot['topic']} in {spot['title']}"
        times = f"{spot['missed']} time{'' if spot['missed'] == 1 else 's'}"
        add(f"Look at {about} again. You missed its questions {times}.", place)
    for lesson, lab, finished, left in labs:
        if 0 < finished < len(lab.steps):
            add(
                f"Go on with the lab of {lesson.title}. You did {finished} of {len(lab.steps)} steps.",
                f"#/lab/{lesson.id}",
            )
        elif left and not lab.costs:
            add(f"Clean up the lab of {lesson.title}.", f"#/lab/{lesson.id}")
    for lesson, wrong in sorted(missed, key=lambda x: -x[1])[:1]:
        if wrong:
            add(f"Try the scenarios of {lesson.title} again. {wrong} went wrong.", f"#/scenarios/lesson/{lesson.id}")
    for lesson in untested[:1]:
        add(f"Test yourself on {lesson.title}. You have not tried its questions yet.", f"#/test/lesson/{lesson.id}")
    return out


def _scores(store: Store) -> list[dict[str, Any]]:
    return store.rows(
        'SELECT e.id, e.name, s.taken, s."right", s.asked FROM scores s JOIN exams e ON e.id = s.exam_id ORDER BY s.id'
    )
