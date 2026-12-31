"""SQLite storage. One connection per thread, write-ahead logging, foreign keys on."""

from __future__ import annotations

import json
import re
import shutil
import sqlite3
import threading
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import asdict, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .backup import copy_database
from .corrections import correct
from .models import Block, Cue, Frame, Lesson, LessonData, Mark, Note, OcrLine, Scenario
from .timeline import merge_ranges, merge_sources, only_watched, page_cues

KEPT_TIMINGS = 500
NTH_VIDEO = "#video="  # in the key of a lesson: the second and later videos of one page
SCHEMA_VERSION = 8
SCHEMA = """
CREATE TABLE courses (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, created TEXT NOT NULL
);
CREATE TABLE lessons (
  id INTEGER PRIMARY KEY, key TEXT NOT NULL UNIQUE, course_id INTEGER REFERENCES courses(id),
  number INTEGER, title TEXT NOT NULL, renamed INTEGER NOT NULL DEFAULT 0, url TEXT NOT NULL,
  platform TEXT NOT NULL, duration REAL, language TEXT NOT NULL, time_link TEXT NOT NULL DEFAULT '',
  state TEXT NOT NULL DEFAULT 'watching', message TEXT NOT NULL DEFAULT '',
  created TEXT NOT NULL, updated TEXT NOT NULL, teacher TEXT NOT NULL DEFAULT ''
);
CREATE TABLE cues (
  id INTEGER PRIMARY KEY, lesson_id INTEGER NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
  source TEXT NOT NULL, start REAL NOT NULL, "end" REAL NOT NULL, text TEXT NOT NULL,
  UNIQUE (lesson_id, source, start, text)
);
CREATE TABLE watched (
  id INTEGER PRIMARY KEY, lesson_id INTEGER NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
  start REAL NOT NULL, "end" REAL NOT NULL
);
CREATE TABLE frames (
  id INTEGER PRIMARY KEY, lesson_id INTEGER NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
  t REAL NOT NULL, path TEXT NOT NULL, hash TEXT NOT NULL, reason TEXT NOT NULL,
  ocr_done INTEGER NOT NULL DEFAULT 0, lines TEXT NOT NULL DEFAULT '[]'
);
CREATE TABLE marks (
  id INTEGER PRIMARY KEY, lesson_id INTEGER NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
  t REAL NOT NULL, kind TEXT NOT NULL, text TEXT NOT NULL DEFAULT ''
);
CREATE TABLE audio (
  id INTEGER PRIMARY KEY, lesson_id INTEGER NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
  t REAL NOT NULL, rate REAL NOT NULL, path TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE notes (
  lesson_id INTEGER PRIMARY KEY REFERENCES lessons(id) ON DELETE CASCADE,
  engine TEXT NOT NULL, data TEXT NOT NULL, markdown TEXT NOT NULL,
  edited INTEGER NOT NULL DEFAULT 0, updated TEXT NOT NULL
);
CREATE TABLE course_memory (
  lesson_id INTEGER PRIMARY KEY REFERENCES lessons(id) ON DELETE CASCADE, data TEXT NOT NULL
);
CREATE TABLE exports (
  lesson_id INTEGER NOT NULL REFERENCES lessons(id) ON DELETE CASCADE, destination TEXT NOT NULL,
  target TEXT NOT NULL, hash TEXT NOT NULL, updated TEXT NOT NULL,
  PRIMARY KEY (lesson_id, destination)
);
CREATE TABLE guides (
  course_id INTEGER PRIMARY KEY REFERENCES courses(id) ON DELETE CASCADE,
  state TEXT NOT NULL DEFAULT 'queued', message TEXT NOT NULL DEFAULT '', use_ai INTEGER NOT NULL DEFAULT 0,
  engine TEXT NOT NULL DEFAULT '', ai TEXT NOT NULL DEFAULT '', markdown TEXT NOT NULL DEFAULT '',
  edited INTEGER NOT NULL DEFAULT 0, updated TEXT NOT NULL
);
CREATE TABLE guide_exports (
  course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE, destination TEXT NOT NULL,
  target TEXT NOT NULL, hash TEXT NOT NULL, updated TEXT NOT NULL,
  PRIMARY KEY (course_id, destination)
);
CREATE TABLE reviews (
  lesson_id INTEGER NOT NULL REFERENCES lessons(id) ON DELETE CASCADE, card TEXT NOT NULL,
  step INTEGER NOT NULL, due TEXT NOT NULL, first TEXT NOT NULL, missed INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (lesson_id, card)
);
CREATE TABLE exams (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, source TEXT NOT NULL, text TEXT NOT NULL,
  done TEXT NOT NULL DEFAULT '[]'
);
CREATE TABLE corrections (
  id INTEGER PRIMARY KEY, wrong TEXT NOT NULL UNIQUE COLLATE NOCASE, "right" TEXT NOT NULL
);
CREATE TABLE consents (
  id INTEGER PRIMARY KEY, course_id INTEGER REFERENCES courses(id) ON DELETE CASCADE,
  lesson_id INTEGER REFERENCES lessons(id) ON DELETE CASCADE, service TEXT NOT NULL, allowed INTEGER NOT NULL,
  updated TEXT NOT NULL
);
CREATE TABLE vectors (
  lesson_id INTEGER NOT NULL REFERENCES lessons(id) ON DELETE CASCADE, model TEXT NOT NULL, key TEXT NOT NULL,
  vector BLOB NOT NULL, PRIMARY KEY (lesson_id, model, key)
);
CREATE TABLE practised (
  lesson_id INTEGER NOT NULL REFERENCES lessons(id) ON DELETE CASCADE, kind TEXT NOT NULL, key TEXT NOT NULL,
  good INTEGER NOT NULL, updated TEXT NOT NULL, PRIMARY KEY (lesson_id, kind, key)
);
CREATE TABLE scores (
  id INTEGER PRIMARY KEY, exam_id INTEGER NOT NULL REFERENCES exams(id) ON DELETE CASCADE,
  taken TEXT NOT NULL, "right" INTEGER NOT NULL, asked INTEGER NOT NULL
);
CREATE TABLE documents (
  id INTEGER PRIMARY KEY, course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE, kind TEXT NOT NULL,
  times INTEGER NOT NULL DEFAULT 0, created TEXT NOT NULL, updated TEXT NOT NULL, UNIQUE (course_id, kind)
);
CREATE TABLE chapters (
  id INTEGER PRIMARY KEY, document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  key TEXT NOT NULL, position INTEGER NOT NULL, title TEXT NOT NULL, made TEXT NOT NULL, text TEXT NOT NULL,
  updated TEXT NOT NULL, UNIQUE (document_id, key)
);
CREATE TABLE chapter_versions (
  id INTEGER PRIMARY KEY, chapter_id INTEGER NOT NULL REFERENCES chapters(id) ON DELETE CASCADE,
  text TEXT NOT NULL, edited INTEGER NOT NULL, saved TEXT NOT NULL
);
CREATE TABLE document_exports (
  document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE, destination TEXT NOT NULL,
  target TEXT NOT NULL, hash TEXT NOT NULL, updated TEXT NOT NULL,
  PRIMARY KEY (document_id, destination)
);
CREATE TABLE timings (
  id INTEGER PRIMARY KEY, work TEXT NOT NULL, seconds REAL NOT NULL, size REAL NOT NULL, at TEXT NOT NULL
);
CREATE TABLE numbers (
  name TEXT PRIMARY KEY, last INTEGER NOT NULL
);
CREATE TABLE pages (
  lesson_id INTEGER PRIMARY KEY REFERENCES lessons(id) ON DELETE CASCADE, blocks TEXT NOT NULL
);
CREATE INDEX cues_lesson ON cues(lesson_id, start);
CREATE INDEX frames_lesson ON frames(lesson_id, t);
CREATE VIRTUAL TABLE search USING fts5(text, lesson_id UNINDEXED, kind UNINDEXED, t UNINDEXED);
"""


def _as_lesson(row: dict[str, Any]) -> Lesson:
    known = {k: v for k, v in row.items() if k in Lesson.__dataclass_fields__}
    return Lesson(**{**known, "reading": bool(row["reading"])})


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


OLD_DATABASES = ("lessoncairn.db", "autonotes.db")  # from before the app was renamed


class Store:
    def __init__(self, home: Path) -> None:
        self.home = home
        self.path = home / "jotalong.db"
        for name in OLD_DATABASES:
            if self.path.exists() or not (home / name).exists():
                continue
            for end in ("-wal", "-shm", ""):
                if (home / f"{name}{end}").exists():
                    (home / f"{name}{end}").rename(home / f"jotalong.db{end}")
        self.media = home / "media"
        self.media.mkdir(parents=True, exist_ok=True)
        self._local = threading.local()
        self._write = threading.RLock()
        version = self.db.execute("PRAGMA user_version").fetchone()[0]
        if version == 0:
            self.db.executescript(f"BEGIN; {SCHEMA} PRAGMA user_version = {SCHEMA_VERSION}; COMMIT;")
        elif version < SCHEMA_VERSION:
            (home / "backups").mkdir(exist_ok=True)
            copy_database(self.path, home / "backups" / f"before-update-{version}-{datetime.now():%Y%m%d%H%M%S}.db")
            self._upgrade(version)
        elif version > SCHEMA_VERSION:
            raise RuntimeError("This database was made by a newer version of JotAlong. Please update.")

    def _upgrade(self, version: int) -> None:
        """Version 2 added course guides, and code and screen text to the search. Version 3 added reviews and exams,
        version 4 corrections and the number of misses, version 5 the teacher of a lesson, permissions to send a course
        to an AI service, and vectors for the search by meaning, version 6 finished steps of labs and exam scores,
        version 7 documents with their chapters, how long work took, and the numbers that were given out, and version 8
        web pages that were read.
        """
        came = {2: r"guide\w*", 3: "reviews|exams", 4: "corrections", 5: "consents|vectors", 6: "practised|scores"}
        came[7] = r"documents|chapters|chapter_versions|document_exports|timings|numbers"
        came[8] = "pages"
        added = "|".join(names for number, names in came.items() if number > version)
        tables = "".join(re.findall(rf"CREATE TABLE (?:{added}) \(.*?\n\);\n", SCHEMA, re.S))
        if version == 3:
            tables += "ALTER TABLE reviews ADD COLUMN missed INTEGER NOT NULL DEFAULT 0;"
        if version < 5:
            tables += "ALTER TABLE lessons ADD COLUMN teacher TEXT NOT NULL DEFAULT '';"
        self.db.executescript(f"BEGIN; {tables} PRAGMA user_version = {SCHEMA_VERSION}; COMMIT;")
        if version < 2:
            for row in self.rows("SELECT lesson_id, markdown FROM notes"):
                self.index(row["lesson_id"], row["markdown"])

    @property
    def db(self) -> sqlite3.Connection:
        if not hasattr(self._local, "db"):
            db = sqlite3.connect(self.path, timeout=15, isolation_level=None)
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA journal_mode = WAL")
            db.execute("PRAGMA foreign_keys = ON")
            self._local.db = db
        return self._local.db

    def run(self, sql: str, *args: Any) -> sqlite3.Cursor:
        with self._write:
            return self.db.execute(sql, args)

    @contextmanager
    def together(self) -> Iterator[sqlite3.Connection]:
        """Several changes, all or none. A change left half done would keep everyone else from writing."""
        with self._write:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                yield self.db
            except BaseException:
                self.db.execute("ROLLBACK")
                raise
            self.db.execute("COMMIT")

    def rows(self, sql: str, *args: Any) -> list[dict[str, Any]]:
        return [dict(r) for r in self.db.execute(sql, args).fetchall()]

    def _number(self, table: str) -> int:
        """The next number for a lesson or a screenshot. SQLite would give the one of a deleted lesson again, and what
        the person wrote about that lesson in a document would then lead to another one."""
        used = self.rows(
            f"SELECT MAX(COALESCE((SELECT MAX(id) FROM {table}), 0),"  # noqa: S608 - only our own names
            " COALESCE((SELECT last FROM numbers WHERE name = ?), 0)) AS last",
            table,
        )[0]["last"]
        self.run("INSERT OR REPLACE INTO numbers (name, last) VALUES (?, ?)", table, used + 1)
        return used + 1

    # Lessons

    def _course_id(self, name: str) -> int | None:
        name = name.strip()
        if not name:
            return None
        self.run("INSERT OR IGNORE INTO courses (name, created) VALUES (?, ?)", name, now())
        return self.db.execute("SELECT id FROM courses WHERE name = ?", (name,)).fetchone()[0]

    def open_lesson(self, info: dict[str, Any]) -> int:
        """Create a lesson, or reopen it when the same video is watched again."""
        with self._write:
            if info.get("several_videos"):
                info = {**info, **self._which_video(info["key"], info["title"], info.get("duration"))}
            course = self._course_id(info.get("course") or "")
            row = self.db.execute("SELECT id, renamed FROM lessons WHERE key = ?", (info["key"],)).fetchone()
            if row is None:
                new = self.run(
                    "INSERT INTO lessons (id, key, course_id, number, title, url, platform, duration, language,"
                    " time_link, created, updated, teacher) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    self._number("lessons"),
                    info["key"],
                    course,
                    info.get("number"),
                    info["title"],
                    info["url"],
                    info.get("platform") or "generic",
                    info.get("duration"),
                    info.get("language") or "en",
                    info.get("time_link") or "",
                    now(),
                    now(),
                    info.get("teacher") or "",
                ).lastrowid
                if info.get("reading"):
                    self.run("INSERT INTO pages (lesson_id, blocks) VALUES (?, '[]')", new)
                return new
            if not row["renamed"]:
                self.run(
                    "UPDATE lessons SET title = ?, course_id = COALESCE(?, course_id),"
                    " number = COALESCE(?, number), teacher = COALESCE(NULLIF(?, ''), teacher) WHERE id = ?",
                    info["title"],
                    course,
                    info.get("number"),
                    info.get("teacher") or "",
                    row["id"],
                )
            if info.get("reading"):
                return row["id"]  # opening a page again changes nothing until it says something new
            self.run(
                "UPDATE lessons SET url = ?, time_link = ?, duration = COALESCE(?, duration),"
                " state = CASE state WHEN 'queued' THEN state ELSE 'watching' END, message = '', updated = ?"
                " WHERE id = ?",
                info["url"],
                info.get("time_link") or "",
                info.get("duration"),
                now(),
                row["id"],
            )
            return row["id"]

    def _which_video(self, key: str, title: str, duration: float | None) -> dict[str, str]:
        """An address without a video id can show several videos, so their length tells them apart."""
        rows = self.db.execute(
            "SELECT key, duration FROM lessons WHERE key = ? OR substr(key, 1, ?) = ? ORDER BY id",
            (key, len(key) + len(NTH_VIDEO), key + NTH_VIDEO),
        ).fetchall()
        for row in rows:
            known = row["duration"]
            if not duration or not known or abs(known - duration) <= max(5, known * 0.02):
                break
        else:
            if not rows:
                return {}
            row = {"key": f"{key}{NTH_VIDEO}{len(rows) + 1}"}
        nth = row["key"][len(key) + len(NTH_VIDEO) :]
        return {"key": row["key"], "title": f"{title} ({nth})"} if nth else {}

    def rename_lesson(
        self, lesson_id: int, title: str, course: str, number: int | None, teacher: str | None = None
    ) -> None:
        self.run(
            "UPDATE lessons SET title = ?, course_id = ?, number = ?, teacher = COALESCE(?, teacher), renamed = 1,"
            " updated = ? WHERE id = ?",
            title.strip() or "Untitled",
            self._course_id(course),
            number,
            teacher,
            now(),
            lesson_id,
        )

    def set_state(self, lesson_id: int, state: str, message: str = "") -> None:
        self.run(
            "UPDATE lessons SET state = ?, message = ?, updated = ? WHERE id = ?",
            state,
            message,
            now(),
            lesson_id,
        )

    def touch(self, lesson_id: int) -> None:
        self.run("UPDATE lessons SET updated = ? WHERE id = ?", now(), lesson_id)

    _READING = "EXISTS (SELECT 1 FROM pages p WHERE p.lesson_id = l.id) AS reading"
    _LESSON = (
        f"SELECT l.*, COALESCE(c.name, '') AS course, {_READING}"  # noqa: S608 - our own words
        " FROM lessons l LEFT JOIN courses c ON c.id = l.course_id"
    )

    def lesson(self, lesson_id: int) -> Lesson | None:
        rows = self.rows(f"{self._LESSON} WHERE l.id = ?", lesson_id)
        if not rows:
            return None
        return _as_lesson(rows[0])

    def lessons(self) -> list[dict[str, Any]]:
        return self.rows(
            "SELECT l.id, l.title, l.number, l.platform, l.state, l.message, l.duration, l.url, l.created,"  # noqa: S608 - our own words
            f" l.updated, COALESCE(c.name, '') AS course, n.engine, n.edited, n.updated AS noted, {self._READING}"
            " FROM lessons l LEFT JOIN courses c ON c.id = l.course_id"
            " LEFT JOIN notes n ON n.lesson_id = l.id ORDER BY l.updated DESC, l.id DESC"
        )

    def in_state(self, *states: str) -> list[dict[str, Any]]:
        marks = ",".join("?" * len(states))
        return self.rows(f"SELECT id, state, updated FROM lessons WHERE state IN ({marks})", *states)  # noqa: S608

    def lesson_dir(self, lesson_id: int) -> Path:
        path = self.media / str(int(lesson_id))
        path.mkdir(parents=True, exist_ok=True)
        return path

    def delete_lesson(self, lesson_id: int) -> None:
        with self._write:
            self.run("DELETE FROM search WHERE lesson_id = ?", lesson_id)
            self.run("DELETE FROM lessons WHERE id = ?", lesson_id)
            self.forget_empty_courses()
        shutil.rmtree(self.media / str(int(lesson_id)), ignore_errors=True)

    def forget_empty_courses(self) -> None:
        """A course without lessons goes, but never together with a guide or a document that the person changed."""
        self.run(
            "DELETE FROM courses WHERE id NOT IN (SELECT course_id FROM lessons WHERE course_id > 0)"
            " AND id NOT IN (SELECT course_id FROM guides WHERE edited)"
            " AND id NOT IN (SELECT d.course_id FROM documents d JOIN chapters c ON c.document_id = d.id"
            " WHERE c.text <> c.made)"
        )

    def took(self, work: str, seconds: float, size: float = 0) -> None:
        """Remember how long something took, on this computer only. `size` is in minutes of video, or 0."""
        self.run("INSERT INTO timings (work, seconds, size, at) VALUES (?,?,?,?)", work, seconds, size, now())
        self.run("DELETE FROM timings WHERE id <= (SELECT MAX(id) FROM timings) - ?", KEPT_TIMINGS)

    # Courses

    def course_of(self, lesson_id: int) -> int | None:
        rows = self.rows("SELECT course_id FROM lessons WHERE id = ?", lesson_id)
        return rows[0]["course_id"] if rows else None

    def courses(self) -> list[dict[str, Any]]:
        return self.rows(
            "SELECT c.id, c.name, COUNT(n.lesson_id) AS notes, g.state, g.engine, g.updated"
            " FROM courses c JOIN lessons l ON l.course_id = c.id LEFT JOIN notes n ON n.lesson_id = l.id"
            " LEFT JOIN guides g ON g.course_id = c.id GROUP BY c.id ORDER BY c.name"
        )

    def notes(self, course_id: int | None = None) -> list[tuple[Lesson, Note]]:
        """Lessons with their notes, in course order. All courses when none is named."""
        rows = self.rows(
            f"SELECT l.*, COALESCE(c.name, '') AS course, n.data, {self._READING}"  # noqa: S608 - our own words
            " FROM lessons l JOIN notes n ON n.lesson_id = l.id"
            " LEFT JOIN courses c ON c.id = l.course_id WHERE ? IS NULL OR l.course_id = ?"
            " ORDER BY c.name, l.number IS NULL, l.number, l.id",
            course_id,
            course_id,
        )
        return [(_as_lesson(r), Note.from_dict(json.loads(r["data"]))) for r in rows]

    def guide(self, course_id: int) -> dict[str, Any] | None:
        rows = self.rows(
            "SELECT g.*, c.name AS course FROM guides g JOIN courses c ON c.id = g.course_id WHERE c.id = ?", course_id
        )
        return {**rows[0], "ai": json.loads(rows[0]["ai"] or "null")} if rows else None

    def queue_guide(self, course_id: int, use_ai: bool = False) -> None:
        self.run(
            "INSERT INTO guides (course_id, use_ai, updated) VALUES (?, ?, ?) ON CONFLICT (course_id) DO UPDATE SET"
            " state = 'queued', message = '', use_ai = MAX(excluded.use_ai, use_ai)",
            course_id,
            int(use_ai),
            now(),
        )

    def save_guide(self, course_id: int, engine: str, ai: dict[str, Any] | None, markdown: str) -> None:
        self.run(
            "UPDATE guides SET engine = ?, ai = ?, markdown = ?, edited = 0, use_ai = 0, updated = ?"
            " WHERE course_id = ?",
            engine,
            json.dumps(ai, ensure_ascii=False) if ai else "",
            markdown,
            now(),
            course_id,
        )

    def edit_guide(self, course_id: int, markdown: str) -> None:
        self.run(
            "UPDATE guides SET markdown = ?, edited = 1, updated = ? WHERE course_id = ?", markdown, now(), course_id
        )

    def set_guide_state(self, course_id: int, state: str, message: str = "") -> None:
        self.run("UPDATE guides SET state = ?, message = ? WHERE course_id = ?", state, message, course_id)

    # Captured material

    def add_cues(self, lesson_id: int, cues: Iterable[Cue]) -> int:
        with self.together() as db:
            before = db.total_changes
            db.executemany(
                'INSERT OR IGNORE INTO cues (lesson_id, source, start, "end", text) VALUES (?,?,?,?,?)',
                [(lesson_id, c.source, round(c.start, 2), round(c.end, 2), c.text) for c in cues],
            )
            return db.total_changes - before

    def set_page(self, lesson_id: int, blocks: list[Block], number: int = 0, task: str = "") -> bool:
        """What a web page says now, in place of what it said before. Returns whether that is anything new.

        With the number of a task, only that task is replaced. The others stay, because a room is read in many visits.
        """
        with self._write:
            blocks = [replace(b, number=number, task=task) for b in blocks]
            others = [b for b in self.page(lesson_id) if b.number != number]
            blocks = sorted([*others, *blocks], key=lambda b: b.number)
            found = json.dumps([asdict(b) for b in blocks], ensure_ascii=False)
            before = self.rows("SELECT blocks FROM pages WHERE lesson_id = ?", lesson_id)
            if before and before[0]["blocks"] == found:
                return False
            self.run("INSERT OR REPLACE INTO pages (lesson_id, blocks) VALUES (?, ?)", lesson_id, found)
            return True

    def page(self, lesson_id: int) -> list[Block]:
        rows = self.rows("SELECT blocks FROM pages WHERE lesson_id = ?", lesson_id)
        return [Block(**b) for b in json.loads(rows[0]["blocks"])] if rows else []

    def cues(self, lesson_id: int) -> list[Cue]:
        """What was said, or what a web page says. Corrections are for words that were misheard, so not for a page."""
        if page := self.page(lesson_id):
            return page_cues(page)
        rows = self.rows(
            'SELECT start, "end", text, source FROM cues WHERE lesson_id = ? ORDER BY start, id', lesson_id
        )
        return correct([Cue(**r) for r in rows], self.corrections())

    def corrections(self) -> list[dict[str, Any]]:
        return self.rows('SELECT id, wrong, "right" FROM corrections ORDER BY id')

    def add_correction(self, wrong: str, right: str) -> None:
        self.run(
            'INSERT INTO corrections (wrong, "right") VALUES (?,?) ON CONFLICT (wrong) DO UPDATE SET'
            ' "right" = excluded."right"',
            wrong,
            right,
        )

    def delete_correction(self, number: int) -> None:
        self.run("DELETE FROM corrections WHERE id = ?", number)

    def add_watched(self, lesson_id: int, ranges: list[tuple[float, float]]) -> None:
        with self.together() as db:
            merged = merge_ranges(self.watched(lesson_id) + list(ranges), gap=1.5)
            db.execute("DELETE FROM watched WHERE lesson_id = ?", (lesson_id,))
            db.executemany(
                'INSERT INTO watched (lesson_id, start, "end") VALUES (?,?,?)',
                [(lesson_id, a, b) for a, b in merged],
            )

    def watched(self, lesson_id: int) -> list[tuple[float, float]]:
        rows = self.rows('SELECT start, "end" FROM watched WHERE lesson_id = ? ORDER BY start', lesson_id)
        return [(r["start"], r["end"]) for r in rows]

    def add_frame(self, lesson_id: int, t: float, path: str, phash: str, reason: str) -> int:
        with self._write:
            return self.run(
                "INSERT INTO frames (id, lesson_id, t, path, hash, reason) VALUES (?,?,?,?,?,?)",
                *(self._number("frames"), lesson_id, t, path, phash, reason),
            ).lastrowid

    def frame_hashes(self, lesson_id: int) -> list[str]:
        return [r["hash"] for r in self.rows("SELECT hash FROM frames WHERE lesson_id = ?", lesson_id)]

    def frame(self, frame_id: int) -> tuple[int, str]:
        """The lesson and the file of a screenshot. Raises KeyError when there is none."""
        rows = self.rows("SELECT lesson_id, path FROM frames WHERE id = ? AND path <> ''", frame_id)
        if not rows:
            raise KeyError(frame_id)
        return rows[0]["lesson_id"], rows[0]["path"]

    def forget_frame(self, frame_id: int) -> None:
        """Only the tiny grey copy stays, so that the same picture is not taken again when the video goes on."""
        self.run("UPDATE frames SET path = '', lines = '[]', ocr_done = 1, reason = 'deleted' WHERE id = ?", frame_id)

    def frames(self, lesson_id: int) -> list[Frame]:
        out = []
        for r in self.rows("SELECT * FROM frames WHERE lesson_id = ? AND path <> '' ORDER BY t, id", lesson_id):
            lines = [OcrLine(**x) for x in json.loads(r["lines"])]
            out.append(Frame(r["id"], r["t"], r["path"], r["reason"], lines, "\n".join(x.text for x in lines)))
        return out

    def add_mark(self, lesson_id: int, t: float, kind: str, text: str) -> int:
        return self.run(
            "INSERT INTO marks (lesson_id, t, kind, text) VALUES (?,?,?,?)", lesson_id, t, kind, text
        ).lastrowid

    def delete_mark(self, lesson_id: int, mark_id: int) -> None:
        self.run("DELETE FROM marks WHERE id = ? AND lesson_id = ?", mark_id, lesson_id)

    def marks(self, lesson_id: int) -> list[Mark]:
        rows = self.rows("SELECT id, t, kind, text FROM marks WHERE lesson_id = ? ORDER BY t", lesson_id)
        return [Mark(**r) for r in rows]

    def lesson_data(self, lesson_id: int, scope: str = "watched") -> LessonData:
        lesson = self.lesson(lesson_id)
        if lesson is None:
            raise KeyError(lesson_id)
        watched = self.watched(lesson_id)
        cues = merge_sources(self.cues(lesson_id))
        if scope == "watched":
            cues = only_watched(cues, watched)
        return LessonData(
            lesson,
            cues,
            self.frames(lesson_id),
            self.marks(lesson_id),
            watched,
            self.course_memory(lesson),
            self.other_courses(lesson.course),
            str(self.media),
            self.page(lesson_id),
        )

    # Notes

    def save_note(self, lesson_id: int, engine: str, data: dict[str, Any], markdown: str) -> None:
        with self._write:
            self.run(
                "INSERT INTO notes (lesson_id, engine, data, markdown, updated) VALUES (?,?,?,?,?)"
                " ON CONFLICT (lesson_id) DO UPDATE SET engine = excluded.engine, data = excluded.data,"
                " markdown = excluded.markdown, edited = 0, updated = excluded.updated",
                lesson_id,
                engine,
                json.dumps(data, ensure_ascii=False),
                markdown,
                now(),
            )
            self.run(
                "INSERT INTO course_memory (lesson_id, data) VALUES (?, ?)"
                " ON CONFLICT (lesson_id) DO UPDATE SET data = excluded.data",
                lesson_id,
                json.dumps(data.get("memory") or {}, ensure_ascii=False),
            )
        self.index(lesson_id, markdown)

    def edit_note(self, lesson_id: int, markdown: str) -> None:
        self.run(
            "UPDATE notes SET markdown = ?, edited = 1, updated = ? WHERE lesson_id = ?",
            markdown,
            now(),
            lesson_id,
        )
        self.index(lesson_id, markdown)

    def note(self, lesson_id: int) -> dict[str, Any] | None:
        rows = self.rows("SELECT * FROM notes WHERE lesson_id = ?", lesson_id)
        return {**rows[0], "data": json.loads(rows[0]["data"])} if rows else None

    def keep_scenarios(self, lesson_id: int, made: list[Scenario]) -> None:
        """Replace the questions of an AI model in what is stored of a note. Its text stays as it is."""
        with self.together() as db:
            row = db.execute("SELECT data FROM notes WHERE lesson_id = ?", (lesson_id,)).fetchone()
            if row:
                data = {**json.loads(row["data"]), "scenarios": [vars(s) for s in made]}
                db.execute("UPDATE notes SET data = ? WHERE lesson_id = ?", (json.dumps(data), lesson_id))

    def shots(self, lesson_id: int) -> list[dict[str, Any]]:
        """The screenshots of a lesson that were not deleted, without their text."""
        return self.rows("SELECT id, t FROM frames WHERE lesson_id = ? AND path != '' ORDER BY t", lesson_id)

    def course_memory(self, lesson: Lesson) -> list[dict[str, Any]]:
        """What earlier lessons of the same course covered, oldest first."""
        if not lesson.course:
            return []
        rows = self.rows(
            "SELECT m.data, l.id, l.title, l.number FROM course_memory m JOIN lessons l ON l.id = m.lesson_id"
            " JOIN courses c ON c.id = l.course_id WHERE c.name = ? AND l.id != ?"
            " AND (l.number < ? OR (? IS NULL OR l.number IS NULL) AND l.id < ?) ORDER BY l.number, l.id",
            lesson.course,
            lesson.id,
            lesson.number,
            lesson.number,
            lesson.id,
        )
        return [
            {**json.loads(r["data"]), "lesson_id": r["id"], "title": r["title"], "number": r["number"]} for r in rows
        ]

    def other_courses(self, course: str) -> list[dict[str, Any]]:
        """What lessons of all other courses explained."""
        rows = self.rows(
            "SELECT m.data, l.id, l.title, c.name FROM course_memory m JOIN lessons l ON l.id = m.lesson_id"
            " JOIN courses c ON c.id = l.course_id WHERE c.name != ? ORDER BY l.id",
            course,
        )
        return [
            {"terms": json.loads(r["data"]).get("terms", {}), "lesson_id": r["id"], "title": r["title"]}
            | {"course": r["name"]}
            for r in rows
        ]

    # Permission to send a course to an AI service outside this computer

    def consent(self, lesson_id: int | None, course_id: int | None, service: str) -> bool | None:
        """What the person answered for a course, or for a lesson that is in no course. None when never asked."""
        rows = self.rows(
            "SELECT allowed FROM consents WHERE course_id IS ? AND lesson_id IS ? AND service = ?",
            course_id,
            None if course_id else lesson_id,
            service,
        )
        return bool(rows[0]["allowed"]) if rows else None

    def set_consent(self, lesson_id: int | None, course_id: int | None, service: str, allowed: bool) -> None:
        about = (course_id, None if course_id else lesson_id, service)
        with self.together():
            self.db.execute("DELETE FROM consents WHERE course_id IS ? AND lesson_id IS ? AND service = ?", about)
            self.db.execute(
                "INSERT INTO consents (course_id, lesson_id, service, allowed, updated) VALUES (?, ?, ?, ?, ?)",
                (*about, int(allowed), now()),
            )

    # Search

    def index(self, lesson_id: int, markdown: str) -> None:
        with self.together():
            self.db.execute("DELETE FROM search WHERE lesson_id = ?", (lesson_id,))
            self.db.execute("INSERT INTO search VALUES (?, ?, 'note', NULL)", (markdown, lesson_id))
            self.db.executemany(
                "INSERT INTO search VALUES (?, ?, 'transcript', ?)",
                [(c.text, lesson_id, c.start) for c in merge_sources(self.cues(lesson_id))],
            )
            data = (self.note(lesson_id) or {"data": {}})["data"]
            code = [*data.get("commands", []), *data.get("snippets", [])]
            self.db.executemany(
                "INSERT INTO search VALUES (?, ?, 'code', ?)",
                [(f"{c.get('name', '')}\n{c['code']}".strip(), lesson_id, c.get("t")) for c in code],
            )
            self.db.executemany(
                "INSERT INTO search VALUES (?, ?, 'screen', ?)",
                [(f.text, lesson_id, f.t) for f in self.frames(lesson_id) if f.text],
            )

    def find(self, query: str, limit: int = 40) -> list[dict[str, Any]]:
        terms = re.findall(r"\w+", query)
        if not terms:
            return []
        match = " ".join(f'"{t}"' for t in terms[:-1]) + f' "{terms[-1]}"*'
        return self.rows(
            "SELECT s.lesson_id, s.kind, CASE WHEN p.lesson_id IS NULL THEN s.t END AS t, l.title,"
            " COALESCE(c.name, '') AS course,"
            " snippet(search, 0, '\u0001', '\u0002', '…', 18) AS snippet"
            " FROM search s JOIN lessons l ON l.id = s.lesson_id LEFT JOIN courses c ON c.id = l.course_id"
            " LEFT JOIN pages p ON p.lesson_id = l.id WHERE search MATCH ? ORDER BY bm25(search) LIMIT ?",
            match,
            limit,
        )

    def heard(self, words: list[str], limit: int) -> list[dict[str, Any]]:
        """Lines of transcripts with any of these words, the closest first."""
        if not words:
            return []
        return self.rows(
            "SELECT lesson_id FROM search WHERE search MATCH ? AND kind = 'transcript' ORDER BY bm25(search) LIMIT ?",
            " OR ".join(f'"{w}"' for w in words),
            limit,
        )

    # Exports

    def export_record(self, lesson_id: int, destination: str) -> dict[str, Any] | None:
        rows = self.rows("SELECT * FROM exports WHERE lesson_id = ? AND destination = ?", lesson_id, destination)
        return rows[0] if rows else None

    def targets(self, destination: str) -> set[str]:
        """Every file that was written to a destination, guides included."""
        rows = self.rows(
            "SELECT target FROM exports WHERE destination = ?1 UNION SELECT target FROM guide_exports"
            " WHERE destination = ?1",
            destination,
        )
        return {r["target"] for r in rows}

    def save_export(self, lesson_id: int, destination: str, target: str, digest: str) -> None:
        self.run(
            "INSERT INTO exports VALUES (?,?,?,?,?) ON CONFLICT (lesson_id, destination) DO UPDATE SET"
            " target = excluded.target, hash = excluded.hash, updated = excluded.updated",
            lesson_id,
            destination,
            target,
            digest,
            now(),
        )
