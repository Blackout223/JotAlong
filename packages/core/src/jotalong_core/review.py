"""When to ask a question again. Known questions come back after longer and longer breaks, missed ones tomorrow."""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import date, timedelta
from typing import Any

from .course import term_key
from .storage import Store

BREAKS = (1, 3, 7, 16, 35, 90)  # days until a question that was known comes back
NEW_EACH_DAY = 15
MOST_AT_ONCE = 30


def _cards(store: Store) -> Iterator[dict[str, Any]]:
    """Every question with an answer, from the lesson watched last to the first one."""
    for row in store.rows(
        "SELECT l.id, l.title, json_extract(n.data, '$.questions') AS questions FROM notes n"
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
        del card["card"]
    return {"questions": questions[:MOST_AT_ONCE], "due": len(questions), "next": min(later, default=None)}


def answer(store: Store, lesson: int, question: str, known: bool, today: date | None = None) -> str:
    """Remember how the first try went. Returns the day the question comes back."""
    today = today or date.today()
    card = term_key(question)
    rows = store.rows("SELECT * FROM reviews WHERE lesson_id = ? AND card = ?", lesson, card)
    row = rows[0] if rows else {"step": 0, "due": today.isoformat(), "first": today.isoformat()}
    if known and row["due"] > today.isoformat():
        return row["due"]  # practice before it was due says little about remembering it for long
    step = min(row["step"] + 1, len(BREAKS)) if known else 0
    back = (today + timedelta(days=BREAKS[step - 1] if known else 1)).isoformat()
    store.run(
        "INSERT OR REPLACE INTO reviews (lesson_id, card, step, due, first) VALUES (?,?,?,?,?)",
        lesson,
        card,
        step,
        back,
        row["first"],
    )
    return back
