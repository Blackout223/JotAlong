"""When to ask a question again. Known questions come back after longer and longer breaks, missed ones tomorrow."""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import date, timedelta
from typing import Any

from .course import term_key
from .render import address
from .storage import Store

BREAKS = (1, 3, 7, 16, 35, 90)  # days until a question that was known comes back
NEW_EACH_DAY = 15
MOST_AT_ONCE = 30
KNOWN_WELL = 2  # times in a row that a missed question must be known before it is no longer a weak spot


def _cards(store: Store) -> Iterator[dict[str, Any]]:
    """Every question with an answer, from the lesson watched last to the first one."""
    for row in store.rows(
        "SELECT l.id, l.title, l.time_link, json_extract(n.data, '$.questions') AS questions,"
        " json_extract(n.data, '$.topics') AS topics FROM notes n"
        " JOIN lessons l ON l.id = n.lesson_id ORDER BY l.id DESC"
    ):
        seen = set()
        for q in json.loads(row["questions"] or "[]"):
            card = term_key(q["question"])
            if q["answer"] and card not in seen:
                seen.add(card)
                yield {
                    "card": card,
                    "question": q["question"],
                    "answer": q["answer"],
                    "lesson": row["id"],
                    "title": row["title"],
                    "t": q.get("t"),
                    "row": row,
                }


def due(store: Store, today: date | None = None) -> dict[str, Any]:
    """The questions for today, and the day the next one is due when there are none."""
    today = today or date.today()
    known = {(r["lesson_id"], r["card"]): r for r in store.rows("SELECT * FROM reviews")}
    old, new, later = [], [], []
    for card in _cards(store):
        row = known.get((card["lesson"], card["card"]))
        if row is None:
            new.append(card)
        elif row["due"] <= today.isoformat():
            old.append((row["due"], card))
        else:
            later.append(row["due"])
    room = max(0, NEW_EACH_DAY - sum(r["first"] == today.isoformat() for r in known.values()))
    questions = [card for _, card in sorted(old, key=lambda x: x[0])] + new[:room]
    if len(new) > room:
        later.append((today + timedelta(days=1)).isoformat())
    for card in questions:
        del card["card"], card["row"], card["t"]
    return {"questions": questions[:MOST_AT_ONCE], "due": len(questions), "next": min(later, default=None)}


def weak(store: Store) -> list[dict[str, Any]]:
    """Topics with questions that were missed and are not known well since, worst first."""
    missed = {(r["lesson_id"], r["card"]): r for r in store.rows("SELECT * FROM reviews WHERE missed > 0")}
    spots: dict[tuple[int, str], dict[str, Any]] = {}
    for card in _cards(store) if missed else ():
        row = missed.get((card["lesson"], card["card"]))
        if row is None or row["step"] >= KNOWN_WELL:
            continue
        t = card["t"]
        topics = [x for x in json.loads(card["row"]["topics"] or "[]") if t is not None and x["start"] <= t]
        topic = topics[-1]["title"] if topics else card["title"]
        link = card["row"]["time_link"]
        spot = spots.setdefault(
            (card["lesson"], topic),
            {"lesson": card["lesson"], "title": card["title"], "topic": topic, "missed": 0, "questions": []},
        )
        spot["missed"] += row["missed"]
        spot["questions"].append(
            {
                "question": card["question"],
                "answer": card["answer"],
                "missed": row["missed"],
                "lesson": card["lesson"],
                "title": card["title"],
                "t": t,
                "link": address(link).replace("{t}", str(int(t))) if link and t is not None else "",
            }
        )
    return sorted(spots.values(), key=lambda s: -s["missed"])


def answer(store: Store, lesson: int, question: str, known: bool, today: date | None = None) -> str:
    """Remember how the first try went. Returns the day the question comes back."""
    today = today or date.today()
    card = term_key(question)
    rows = store.rows("SELECT * FROM reviews WHERE lesson_id = ? AND card = ?", lesson, card)
    row = rows[0] if rows else {"step": 0, "due": today.isoformat(), "first": today.isoformat(), "missed": 0}
    if known and row["due"] > today.isoformat():
        return row["due"]  # practice before it was due says little about remembering it for long
    step = min(row["step"] + 1, len(BREAKS)) if known else 0
    back = (today + timedelta(days=BREAKS[step - 1] if known else 1)).isoformat()
    store.run(
        "INSERT OR REPLACE INTO reviews (lesson_id, card, step, due, first, missed) VALUES (?,?,?,?,?,?)",
        lesson,
        card,
        step,
        back,
        row["first"],
        row["missed"] + (not known),
    )
    return back
