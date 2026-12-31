"""Keeps the documents of each course: their chapters, the person's changes, and earlier versions.

Every chapter is stored twice, as JotAlong wrote it and as it is now. That tells a chapter that the person changed from
one that may be renewed, and shows without any bookkeeping which chapters the notes have moved on from.
"""

from __future__ import annotations

import json
import re
from typing import Any

from .. import plugins
from ..config import Config
from ..models import Lesson, LessonData
from ..storage import Store, now
from ..timeline import merge_sources
from .base import Chapter, Course, DocumentKind, Finished

VERSIONS = 20  # earlier texts that are kept of each chapter


class DocumentError(Exception):
    """A reason, in words for the person."""


class Shelf:
    def __init__(self, store: Store, config: Config, allow_ai: bool = True) -> None:
        self.store, self.config, self.allow_ai = store, config, allow_ai

    # What a document can be made from

    def course(self, course_id: int, times: bool = False) -> Course:
        rows = self.store.rows("SELECT name FROM courses WHERE id = ?", course_id)
        if not rows:
            raise DocumentError("There is no such course.")
        notes = self.store.notes(course_id)
        marks = ",".join(str(int(x.id)) for x, _ in notes)
        changed = self.store.rows(
            f"SELECT lesson_id, markdown FROM notes WHERE edited AND lesson_id IN ({marks})"  # noqa: S608
        )
        guide = self.store.guide(course_id)
        return Course(
            rows[0]["name"],
            notes,
            times,
            {r["lesson_id"]: r["markdown"] for r in changed},
            lambda n: self._read(next(x for x, _ in notes if x.id == n)),
            guide["ai"] if guide and guide["ai"] and self.allow_ai else None,
        )

    def _read(self, lesson: Lesson) -> LessonData:
        """Only what is in the lesson itself. What other lessons know is not needed here, and takes long to collect."""
        store, n = self.store, lesson.id
        cues = merge_sources(store.cues(n))
        return LessonData(
            lesson, cues, store.frames(n), store.marks(n), store.watched(n), media=str(store.media), page=store.page(n)
        )

    def kinds(self) -> dict[str, DocumentKind]:
        return {n: plugins.create("documents", n, self.config.all()) for n in plugins.load("documents")}

    def _build(self, course_id: int, kind: str, times: bool) -> list[Chapter]:
        maker = self.kinds().get(kind)
        if maker is None:
            raise DocumentError(f"There is no kind of document called {kind}.")
        course = self.course(course_id, times)
        if not course.notes:
            return []
        made = [Chapter(c.key, c.title, c.text.strip()) for c in maker.build(course)]
        if len({c.key for c in made}) != len(made):
            raise DocumentError(f"The {maker.label} gave two chapters the same key, so it was not used.")
        return made

    # Documents

    def all(self) -> list[dict[str, Any]]:
        labels = {n: k.label for n, k in self.kinds().items()}
        rows = self.store.rows(
            "SELECT d.id, d.kind, d.course_id, c.name AS course, d.updated, COUNT(x.id) AS chapters,"
            " COALESCE(SUM(x.text <> x.made), 0) AS edited FROM documents d JOIN courses c ON c.id = d.course_id"
            " LEFT JOIN chapters x ON x.document_id = d.id GROUP BY d.id ORDER BY c.name, d.id"
        )
        return [{**r, "label": labels.get(r["kind"], r["kind"])} for r in rows]

    def make(self, course_id: int, kind: str) -> int:
        """Write a document. One that exists already is only looked up, so nothing in it changes."""
        known = self.store.rows("SELECT id FROM documents WHERE course_id = ? AND kind = ?", course_id, kind)
        if known:
            return known[0]["id"]
        times = bool(self.config["timestamps"])
        made = self._build(course_id, kind, times)
        if not made:
            raise DocumentError("The notes of this course hold nothing for this document yet.")
        with self.store.together():
            row = self.store.run(
                "INSERT INTO documents (course_id, kind, times, created, updated) VALUES (?,?,?,?,?)",
                *(course_id, kind, times, now(), now()),
            )
            for position, chapter in enumerate(made):
                self._add(row.lastrowid, position, chapter)
        return row.lastrowid

    def _add(self, document_id: int, position: int, chapter: Chapter) -> None:
        self.store.run(
            "INSERT INTO chapters (document_id, key, position, title, made, text, updated) VALUES (?,?,?,?,?,?,?)",
            *(document_id, chapter.key, position, chapter.title, chapter.text, chapter.text, now()),
        )

    def delete(self, document_id: int) -> None:
        self.document(document_id)
        self.store.run("DELETE FROM documents WHERE id = ?", document_id)
        self.store.forget_empty_courses()

    def document(self, document_id: int) -> dict[str, Any]:
        rows = self.store.rows(
            "SELECT d.*, c.name AS course FROM documents d JOIN courses c ON c.id = d.course_id WHERE d.id = ?",
            document_id,
        )
        if not rows:
            raise DocumentError("There is no such document.")
        kind = plugins.load("documents").get(rows[0]["kind"])
        return {**rows[0], "label": kind.label if kind else rows[0]["kind"]}

    def _chapters(self, document_id: int) -> list[dict[str, Any]]:
        return self.store.rows(
            "SELECT x.*, (SELECT COUNT(*) FROM chapter_versions v WHERE v.chapter_id = x.id) AS versions"
            " FROM chapters x WHERE document_id = ? ORDER BY position, id",
            document_id,
        )

    def view(self, document_id: int) -> dict[str, Any]:
        """The document with the state of each chapter.

        fresh: it says what the notes say. changed: the notes say something else by now. gone: no lesson has it any
        more. new: the notes have it, and the document does not yet.
        """
        about = self.document(document_id)
        try:
            made = {c.key: c for c in self._build(about["course_id"], about["kind"], bool(about["times"]))}
            problem = ""
        except DocumentError as error:  # its plugin was removed. The text is still here.
            made, problem = None, str(error)
        out = []
        for row in self._chapters(document_id):
            fresh = made.get(row["key"]) if made is not None else None
            state = "fresh" if made is None or fresh and fresh.text == row["made"] else "changed" if fresh else "gone"
            chapter = {k: row[k] for k in ("id", "key", "title", "text", "updated", "versions")}
            out.append({**chapter, "edited": row["text"] != row["made"], "state": state})
        have = {c["key"] for c in out}
        new = [{"key": c.key, "title": c.title} for c in (made or {}).values() if c.key not in have]
        return {
            **{k: about[k] for k in ("id", "kind", "label", "course", "course_id", "updated")},
            "timestamps": bool(about["times"]),
            "chapters": out,
            "new": new,
            "problem": problem,
        }

    # Chapters

    def chapter(self, chapter_id: int) -> dict[str, Any]:
        rows = self.store.rows("SELECT * FROM chapters WHERE id = ?", chapter_id)
        if not rows:
            raise DocumentError("There is no such chapter.")
        return rows[0]

    def _change(self, row: dict[str, Any], text: str, made: str | None = None, title: str | None = None) -> None:
        """Put in a new text and keep the one that was there."""
        with self.store.together():
            if row["text"] != text:
                self.store.run(
                    "INSERT INTO chapter_versions (chapter_id, text, edited, saved) VALUES (?,?,?,?)",
                    *(row["id"], row["text"], row["text"] != row["made"], now()),
                )
                self.store.run(
                    "DELETE FROM chapter_versions WHERE chapter_id = ? AND id NOT IN"
                    " (SELECT id FROM chapter_versions WHERE chapter_id = ? ORDER BY id DESC LIMIT ?)",
                    *(row["id"], row["id"], VERSIONS),
                )
            self.store.run(
                "UPDATE chapters SET text = ?, made = ?, title = ?, updated = ? WHERE id = ?",
                *(text, row["made"] if made is None else made, title or row["title"], now(), row["id"]),
            )
            self._touch(row["document_id"])

    def _touch(self, document_id: int) -> None:
        self.store.run("UPDATE documents SET updated = ? WHERE id = ?", now(), document_id)

    def edit(self, chapter_id: int, text: str) -> None:
        self._change(self.chapter(chapter_id), text.replace("\r\n", "\n").strip())

    def versions(self, chapter_id: int) -> list[dict[str, Any]]:
        self.chapter(chapter_id)
        rows = self.store.rows(
            "SELECT id, text, edited, saved FROM chapter_versions WHERE chapter_id = ? ORDER BY id DESC", chapter_id
        )
        return [{**r, "edited": bool(r["edited"])} for r in rows]

    def go_back(self, chapter_id: int, version_id: int) -> None:
        """Use an earlier version again. The text of now becomes an earlier version itself."""
        rows = self.store.rows(
            "SELECT text FROM chapter_versions WHERE id = ? AND chapter_id = ?", version_id, chapter_id
        )
        if not rows:
            raise DocumentError("There is no such version.")
        self._change(self.chapter(chapter_id), rows[0]["text"])

    def renew(self, chapter_id: int, replace: bool = False) -> None:
        """Write one chapter again from the notes of now. The other chapters are not touched."""
        row = self.chapter(chapter_id)
        if row["text"] != row["made"] and not replace:
            raise DocumentError("You changed this chapter, so it was not replaced.")
        about = self.document(row["document_id"])
        made = self._build(about["course_id"], about["kind"], bool(about["times"]))
        fresh = next((c for c in made if c.key == row["key"]), None)
        if fresh is None:
            raise DocumentError("Your notes have nothing for this chapter any more, so it was left as it is.")
        self._change(row, fresh.text, fresh.text, fresh.title)

    def remove(self, chapter_id: int) -> None:
        row = self.chapter(chapter_id)
        self.store.run("DELETE FROM chapters WHERE id = ?", chapter_id)
        self._touch(row["document_id"])

    def catch_up(self, document_id: int, times: bool | None = None) -> dict[str, int]:
        """Renew what the notes changed, add what is new, drop what is gone. What the person changed always stays."""
        about = self.document(document_id)
        times = bool(about["times"]) if times is None else times
        made = self._build(about["course_id"], about["kind"], times)
        done = {"renewed": 0, "added": 0, "removed": 0, "kept": 0}
        rows = {r["key"]: r for r in self._chapters(document_id)}
        with_place = {c.key: n for n, c in enumerate(made)}
        for row in rows.values():
            fresh = next((c for c in made if c.key == row["key"]), None)
            edited = row["text"] != row["made"]
            if fresh and fresh.text == row["made"]:
                continue
            if edited:
                done["kept"] += 1
            elif fresh:
                self._change(row, fresh.text, fresh.text, fresh.title)
                done["renewed"] += 1
            else:
                self.store.run("DELETE FROM chapters WHERE id = ?", row["id"])
                done["removed"] += 1
        with self.store.together():
            for place, chapter in enumerate(made):
                if chapter.key in rows:
                    self.store.run(
                        "UPDATE chapters SET position = ? WHERE document_id = ? AND key = ?",
                        *(place, document_id, chapter.key),
                    )
                else:
                    self._add(document_id, place, chapter)
                    done["added"] += 1
            for key in rows.keys() - with_place.keys():
                self.store.run(
                    "UPDATE chapters SET position = ? WHERE document_id = ? AND key = ?", len(made), document_id, key
                )
            self.store.run("UPDATE documents SET times = ? WHERE id = ?", times, document_id)
            self._touch(document_id)
        return done

    # On the way out

    def finished(self, document_id: int) -> Finished:
        about = self.document(document_id)
        chapters = [Chapter(r["key"], r["title"], r["text"]) for r in self._chapters(document_id)]
        course = self.course(about["course_id"])
        files: dict[str, str] = {}
        if about["kind"] in ("handbook", "configuration"):
            for entry in course.guide.files:
                if entry.code.name:
                    files.setdefault(entry.code.name, entry.code.code)
        title = f"{about['course']}: {about['label'].lower()}"
        return self._finish(title, chapters, [x for x, _ in course.notes], files)

    def lesson(self, lesson_id: int) -> Finished:
        """The note of one lesson, to be written into a file like a document."""
        note, lesson = self.store.note(lesson_id), self.store.lesson(lesson_id)
        if not note or not lesson:
            raise DocumentError("This lesson has no note yet.")
        title, _, text = note["markdown"].partition("\n")
        if not title.startswith("# "):
            text = note["markdown"]
        data = note["data"] if isinstance(note["data"], dict) else json.loads(note["data"])
        files = {c["name"]: c["code"] for c in data.get("snippets", []) if c.get("name")}
        return self._finish(lesson.title, [Chapter("", "", text.strip())], [lesson], files)

    def _finish(self, title: str, chapters: list[Chapter], lessons: list[Lesson], files: dict[str, str]) -> Finished:
        made = Finished(title, chapters, {}, {x.id: x for x in lessons}, files)
        for number in frames_in(made.markdown):
            try:
                file = self.store.media / self.store.frame(number)[1]
            except KeyError:
                continue
            if file.is_file():
                made.pictures[number] = file
        return made


def frames_in(markdown: str) -> list[int]:
    return list(dict.fromkeys(int(n) for n in re.findall(r"\]\(frame:(\d+)\)", markdown)))
