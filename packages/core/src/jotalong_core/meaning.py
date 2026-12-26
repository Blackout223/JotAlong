"""Search by meaning: which parts of the lessons are close to a question that uses other words.

A model turns texts into vectors, and this file stores and compares them. The model comes from an engine, so without
AI nothing here runs and the search by words does all the work. Vectors are kept for each lesson until its note changes.
"""

from __future__ import annotations

import hashlib
import math
from array import array
from collections.abc import Callable, Iterable
from itertools import product

from .storage import Store

BATCH = 32
MAX_NEAR = 8
# Everyday questions with their answers. Models score very differently, so these show what "close" is for each one.
_ALIKE = (
    ("How do I bake bread that rises well?", "Let the dough rest for an hour in a warm place, so the yeast can work."),
    ("Which shoes should I buy for a marathon?", "For long distances, runners choose a light pair with soft soles."),
    ("How do plants make their food?", "Leaves use sunlight to turn water and carbon dioxide into sugar."),
    ("When did the Roman Empire fall?", "The last emperor in the west was removed in the year 476."),
    ("How can I sleep better at night?", "Go to bed at the same hour each day and keep the room dark and cool."),
    ("What should I check before I buy a used car?", "Look for rust, test the brakes and ask for the service history."),
)

Embed = Callable[[list[str], bool], list[list[float]]]  # texts, and whether they are questions
Near = dict[tuple[int, str], float]


def key(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:20]


def _unit(vector: Iterable[float]) -> array:
    numbers = array("f", vector)
    size = math.sqrt(sum(x * x for x in numbers)) or 1.0
    return array("f", (x / size for x in numbers))


def _alike(a: array, b: array) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


class Meaning:
    def __init__(self, store: Store, embed: Embed, model: str) -> None:
        self.store, self.embed, self.model = store, embed, model

    def learn(self, lesson_id: int, texts: Iterable[str], version: str) -> None:
        """Store the vectors of a lesson. Texts that did not change keep theirs."""
        wanted = {key(t): t for t in texts if t.strip()}
        rows = self.store.rows("SELECT key FROM vectors WHERE lesson_id = ? AND model = ?", lesson_id, self.model)
        known = {r["key"] for r in rows}
        new = [k for k in wanted if k not in known]
        made: list[tuple[str, bytes]] = []
        for n in range(0, len(new), BATCH):
            part = new[n : n + BATCH]
            vectors = self.embed([wanted[k] for k in part], False)
            made += [(k, _unit(v).tobytes()) for k, v in zip(part, vectors, strict=True)]
        gone = [(lesson_id, self.model, k) for k in known - set(wanted)]
        with self.store.together() as db:
            if not db.execute("SELECT 1 FROM lessons WHERE id = ?", (lesson_id,)).fetchone():
                return  # deleted meanwhile
            db.execute("DELETE FROM vectors WHERE lesson_id = ? AND model != ?", (lesson_id, self.model))
            db.executemany("DELETE FROM vectors WHERE lesson_id = ? AND model = ? AND key = ?", gone)
            db.executemany(
                "INSERT INTO vectors VALUES (?, ?, ?, ?)",
                [(lesson_id, self.model, k, v) for k, v in (*made, (f"@{version}", b""))],
            )

    def next(self) -> tuple[int, str] | None:
        """A lesson whose note is new to this model, and the version of that note."""
        rows = self.store.rows(
            "SELECT n.lesson_id, n.updated FROM notes n WHERE NOT EXISTS (SELECT 1 FROM vectors v"
            " WHERE v.lesson_id = n.lesson_id AND v.model = ? AND v.key = '@' || n.updated) LIMIT 1",
            self.model,
        )
        return (rows[0]["lesson_id"], rows[0]["updated"]) if rows else None

    def near(self, question: str) -> Near:
        """The parts that are closest to a question. Empty when none is really close."""
        rows = self.store.rows("SELECT lesson_id, key, vector FROM vectors WHERE model = ? AND key < '@'", self.model)
        if not rows:
            return {}
        asked, *questions = (_unit(v) for v in self.embed([question, *(q for q, _ in _ALIKE)], True))
        answers = [_unit(v) for v in self.embed([a for _, a in _ALIKE], False)]
        pairs = {(i, j): _alike(q, a) for (i, q), (j, a) in product(enumerate(questions), enumerate(answers))}
        related = sum(pairs[i, i] for i in range(len(_ALIKE))) / len(_ALIKE)
        unrelated = max(v for (i, j), v in pairs.items() if i != j)
        enough = unrelated + max(related - unrelated, 0.05) / 3
        found: Near = {}
        for r in rows:
            vector = array("f", r["vector"])
            if len(vector) == len(asked) and (value := _alike(asked, vector)) >= enough:
                found[r["lesson_id"], r["key"]] = value
        return dict(sorted(found.items(), key=lambda x: -x[1])[:MAX_NEAR])
