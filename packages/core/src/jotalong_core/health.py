"""Looks whether everything that JotAlong stored is whole, and how long its work takes on this computer."""

from __future__ import annotations

import json
import statistics
from typing import Any

from .models import Note
from .storage import Store


def _unsearchable(store: Store) -> list[int]:
    rows = store.rows(
        "SELECT n.lesson_id FROM notes n WHERE NOT EXISTS (SELECT 1 FROM search s WHERE s.lesson_id = n.lesson_id"
        " AND s.kind = 'note')"
    )
    return [r["lesson_id"] for r in rows]


def check(store: Store) -> list[dict[str, Any]]:
    """What is wrong, in words for the person. `repair` marks what can be put right without losing anything."""
    out: list[dict[str, Any]] = []

    def tell(text: str, repair: bool = False) -> None:
        out.append({"text": text, "repair": repair})

    damage = [r["quick_check"] for r in store.rows("PRAGMA quick_check(5)")]
    if damage != ["ok"]:
        tell(f"The database is damaged. Go back to a backup. SQLite says: {damage[0]}")
    loose = store.rows("PRAGMA foreign_key_check")
    if loose:
        tell(f"{len(loose)} entries belong to something that was deleted. They are not shown anywhere.")
    for row in store.rows("SELECT n.lesson_id, n.data, l.title FROM notes n JOIN lessons l ON l.id = n.lesson_id"):
        try:
            Note.from_dict(json.loads(row["data"]))
        except (ValueError, TypeError, KeyError, AttributeError):
            tell(f"The note of {row['title']} cannot be read. Write it again on its page.")
    missing: dict[str, int] = {}
    for row in store.rows(
        "SELECT f.path, l.title FROM frames f JOIN lessons l ON l.id = f.lesson_id WHERE f.path <> ''"
    ):
        if not (store.media / row["path"]).is_file():
            missing[row["title"]] = missing.get(row["title"], 0) + 1
    for title, count in missing.items():
        tell(f"{count} screenshot{'s' if count > 1 else ''} of {title} cannot be found on the disk.")
    if lost := len(_unsearchable(store)):
        tell(f"{lost} note{'s are' if lost > 1 else ' is'} missing from the search.", repair=True)
    return out


def repair(store: Store) -> int:
    """Put notes back into the search. Nothing is deleted. Returns how many notes that were."""
    lessons = _unsearchable(store)
    for lesson_id in lessons:
        store.index(lesson_id, (store.note(lesson_id) or {"markdown": ""})["markdown"])
    return len(lessons)


def speed(store: Store) -> list[dict[str, Any]]:
    """The usual time of each kind of work. The middle value, so that one slow evening does not count much."""
    kinds: dict[str, list[dict[str, Any]]] = {}
    for row in store.rows("SELECT work, seconds, size FROM timings ORDER BY work"):
        kinds.setdefault(row["work"], []).append(row)
    out = []
    for work, rows in kinds.items():
        each = [r["seconds"] / r["size"] for r in rows if r["size"] > 0]
        out.append(
            {
                "work": work,
                "times": len(rows),
                "seconds": round(statistics.median(r["seconds"] for r in rows), 2),
                "for_each_minute": round(statistics.median(each), 2) if each else None,
            }
        )
    return out
