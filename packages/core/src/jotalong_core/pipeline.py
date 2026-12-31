"""Background work: speech to text, reading screenshots, writing notes and exporting them.

Everything waiting to be done is recorded in the database, so a crash or a reboot loses nothing.
"""

from __future__ import annotations

import logging
import platform
import re
import threading
import time
import wave
from collections import deque
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from . import __version__, plugins
from .ask import Passage, find, texts
from .config import Config
from .consent import WAITS, Consent
from .corrections import correct_note
from .course import build_guide
from .documents.shelf import DocumentError, Shelf
from .exporters.base import Bundle, ExportError, Result, fill_template, note_template
from .guide import GuideRenderer
from .meaning import Meaning
from .media import changed, is_blank, open_image, signature
from .models import Cue, Lesson, LessonData, Note
from .render import Renderer
from .storage import Store
from .templates import BUILT_IN, LIVE, load_templates
from .timeline import stamp, without_words

log = logging.getLogger(__name__)

# Share of the picture that may differ, by how many screenshots are wanted. The middle one is about one short word.
SAME_PICTURE = {"few": 0.03, "normal": 0.006, "many": 0.002}
MAX_FRAMES = 300
MIN_WORDS = 25
PATIENCE = {False: 60, True: 600}  # seconds a note waits for sound and screenshots, by whether a model writes it
INTERRUPTED = 10  # added to the attempts of a sound while it is read, so a crash leaves a trace
LEARN_AGAIN = 120  # seconds until a model that did not answer is tried again
WAITING = f"attempts % {INTERRUPTED} < 3 AND attempts < {2 * INTERRUPTED}"


class Pipeline:
    def __init__(self, store: Store, config: Config, allow_ai: bool = True) -> None:
        self.allow_ai = allow_ai
        self.store, self.config = store, config
        self._reading = self._writing = ""  # what each of the two workers is doing
        self._wake = {"media": threading.Event(), "notes": threading.Event()}
        self._stop = threading.Event()
        self._threads: list[threading.Thread] = []
        self._asked: dict[int, float] = {}  # when each note was asked for
        self._late: set[int] = set()  # lessons with sound or screenshots that were read after their note was written
        self.playing: dict[int, float] = {}  # where each video is now, which can be before the last part watched
        self._draft: tuple[Any, str] = (None, "")  # what the last live notes were made from, and those notes
        self._careful = False
        self._unfinished = ""
        self._recent_errors: deque[str] = deque(maxlen=20)
        self.meaning_problem = ""  # why the search by meaning does not work now
        self._learn_after = 0.0

    @property
    def paused(self) -> bool:
        return self.config["paused"]

    @property
    def activity(self) -> str:
        return self._writing or self._reading

    def wake(self) -> None:
        for event in self._wake.values():
            event.set()

    # Capture side, called from the web server

    def add_frame(self, lesson_id: int, t: float, data: bytes, reason: str) -> tuple[int | None, str]:
        image = open_image(data)
        if is_blank(image):
            return None, "blank"
        picture = signature(image)
        known = self.store.frame_hashes(lesson_id)
        if reason != "manual":
            same = SAME_PICTURE.get(self.config["screenshot_changes"], SAME_PICTURE["normal"])
            if any(changed(picture, other) <= same for other in known):
                return None, "duplicate"
            if len(known) >= MAX_FRAMES:
                return None, "full"
        name = f"{int(t * 1000):09d}-{len(known)}.jpg"
        image.save(self.store.lesson_dir(lesson_id) / name, "JPEG", quality=85)
        frame_id = self.store.add_frame(lesson_id, t, f"{lesson_id}/{name}", picture, reason)
        self.wake()
        return frame_id, "saved"

    def delete_frame(self, frame_id: int) -> str:
        """Take a screenshot out of the note, too. What was read from it stays until the note is written again."""
        lesson_id, path = self.store.frame(frame_id)
        note = self.store.note(lesson_id)
        if self.store.lesson(lesson_id).state in ("queued", "processing"):
            raise NoteError("This note is being written. Try again when it is ready.")
        self.store.forget_frame(frame_id)
        (self.store.media / path).unlink(missing_ok=True)
        if not note:
            return ""
        if note["edited"]:
            text = re.sub(rf"!\[[^\]]*\]\(frame:{frame_id}\)\n*", "", note["markdown"])
            if text == note["markdown"]:
                return ""
            self.store.edit_note(lesson_id, text)
            try:
                return self.export(lesson_id).message
            except (ExportError, OSError) as error:
                return f"Not exported: {error}"
        look = note["data"].get("look") or {"length": "full", "timestamps": True}
        return self.restyle(lesson_id, look["length"], look["timestamps"])

    def add_audio(self, lesson_id: int, t: float, rate: float, data: bytes) -> None:
        if self.store.rows("SELECT 1 FROM audio WHERE lesson_id = ? AND t = ? AND rate = ?", lesson_id, t, rate):
            return  # sent again, because the answer to the first time got lost
        folder = self.store.lesson_dir(lesson_id)
        path = folder / f"audio-{int(t * 1000):09d}-{datetime.now(UTC):%H%M%S%f}.wav"
        path.write_bytes(data)
        try:
            with wave.open(str(path)) as wav:
                if (wav.getnchannels(), wav.getsampwidth()) != (1, 2) or not wav.getnframes():
                    raise ValueError("audio must be 16-bit mono WAV")
        except (wave.Error, EOFError, ValueError):
            path.unlink()
            raise ValueError("audio must be 16-bit mono WAV") from None
        self.store.run(
            "INSERT INTO audio (lesson_id, t, rate, path) VALUES (?,?,?,?)",
            lesson_id,
            t,
            rate,
            f"{lesson_id}/{path.name}",
        )
        # The last words are heard a moment after the video ended, when its note may be written already.
        if self.store.lesson(lesson_id).state not in ("watching", "queued"):
            self.store.set_state(lesson_id, "watching")
        self.wake()

    def request_note(self, lesson_id: int) -> None:
        self.store.set_state(lesson_id, "queued")
        self.wake()

    # Two workers. Reading sound and screenshots can be slow or get stuck, and must never hold back a note.

    def start(self) -> None:
        for row in self.store.in_state("processing"):  # interrupted by a crash
            self.store.set_state(row["id"], "queued")
        self.store.run("UPDATE guides SET state = 'queued' WHERE state = 'processing'")
        # What was wrong may be solved since the last start. Sound that JotAlong stopped on twice is given up.
        self.store.run(f"UPDATE audio SET attempts = attempts / {INTERRUPTED} * {INTERRUPTED}")  # noqa: S608
        self._careful = bool(self.store.rows("SELECT id FROM audio WHERE attempts > 0 LIMIT 1"))
        for name, work in (("media", self._read_next), ("notes", self._write_next)):
            thread = threading.Thread(target=self._loop, args=(name, work), name=f"jotalong-{name}", daemon=True)
            self._threads.append(thread)
            thread.start()

    def stop(self) -> None:
        self._stop.set()
        self.wake()
        for thread in self._threads:
            thread.join(timeout=5)

    def _loop(self, name: str, work: Callable[[], bool]) -> None:
        wake = self._wake[name]
        while not self._stop.is_set():
            wake.clear()
            try:
                busy = work()
            except Exception as error:  # noqa: BLE001 - the worker must survive anything
                log.warning(
                    "background step failed: %s", type(error).__name__, exc_info=log.isEnabledFor(logging.DEBUG)
                )
                busy = False
            if not busy:
                wake.wait(timeout=5)

    def drain(self) -> None:
        """Do all waiting work now. Used by the command line and by tests."""
        while self.step():
            pass

    def step(self) -> bool:
        """Do one piece of work. Returns False when nothing is waiting."""
        return self._read_next() or self._write_next()

    def _read_next(self) -> bool:
        try:
            lesson_id = self._next_audio() or self._next_frame()
            if not lesson_id:
                return False
            lesson = self.store.lesson(lesson_id)
            if lesson and lesson.state not in ("watching", "queued") and not self._unread(lesson_id):
                self._late.add(lesson_id)
            self._wake["notes"].set()
            return True
        finally:
            self._reading = ""

    def _write_next(self) -> bool:
        try:
            self._finish_idle()
            self._finish_late()
            return self._next_note() or self._next_guide() or self._learn_next()
        finally:
            self._writing = ""

    def _unread(self, lesson_id: int) -> bool:
        """True while sound or screenshots of a lesson still wait to be turned into text."""
        return bool(
            self.store.rows(
                f"SELECT 1 FROM audio WHERE lesson_id = ? AND {WAITING}"  # noqa: S608
                " UNION ALL SELECT 1 FROM frames WHERE lesson_id = ? AND ocr_done = 0 LIMIT 1",
                lesson_id,
                lesson_id,
            )
        )

    def waiting(self) -> dict[int, dict[str, int]]:
        """How many pieces of sound and screenshots of each lesson are still to be read."""
        out: dict[int, dict[str, int]] = {}
        for kind, table in (("sound", f"audio WHERE {WAITING}"), ("pictures", "frames WHERE ocr_done = 0")):
            for row in self.store.rows(f"SELECT lesson_id, COUNT(*) AS n FROM {table} GROUP BY lesson_id"):  # noqa: S608
                out.setdefault(row["lesson_id"], {"sound": 0, "pictures": 0})[kind] = row["n"]
        return out

    def phase(self, lesson_id: int, state: str, waiting: dict[int, Any]) -> str:
        """Where a lesson is, for people: live, then review, then complete. A problem is a lesson without a note."""
        if state == "watching":
            return "live"
        if state == "failed":
            return "problem"
        if state == "done" and lesson_id not in waiting and lesson_id not in self._late:
            return "complete"
        return "review"

    def _finish_late(self) -> None:
        """Write a note again that was written, or given up, before all of its sound and screenshots were read."""
        for lesson_id in list(self._late):
            lesson = self.store.lesson(lesson_id)
            if lesson and lesson.state == "processing":
                continue
            self._late.discard(lesson_id)
            if lesson and lesson.state in ("done", "failed"):
                self.finish(lesson_id)

    def engines(self) -> dict[str, Any]:
        """Note engines. The model-free edition ignores AI engines, even when they are installed beside it."""
        return {n: c for n, c in plugins.load("engines").items() if self.allow_ai or not c.uses_ai}

    def transcriber(self) -> Any | None:
        settings = {**self.config.all(), "processor_only": self._careful}
        return plugins.create_picked("transcribers", self.config["speech"], settings)

    def _next_audio(self) -> int:
        """Turn one piece of sound into text. Returns the number of its lesson, or 0."""
        rows = self.store.rows(f"SELECT * FROM audio WHERE {WAITING} ORDER BY id LIMIT 1")  # noqa: S608
        if not rows:
            return 0
        job = rows[0]
        path = self.store.media / job["path"]
        engine = self.transcriber()
        if engine is None:
            # Audio is never kept once there is nothing that could turn it into text.
            path.unlink(missing_ok=True)
            self.store.run("DELETE FROM audio WHERE id = ?", job["id"])
            return job["lesson_id"]
        self._reading = "Turning sound into text"
        self.store.run("UPDATE audio SET attempts = attempts + ? WHERE id = ?", INTERRUPTED, job["id"])
        try:
            began = time.monotonic()
            cues = engine.transcribe(str(path), self.store.lesson(job["lesson_id"]).language)
            self.store.took("Speech to text", time.monotonic() - began, wav_seconds(path) / 60)
        except Exception as error:  # noqa: BLE001
            # The words of a RuntimeError come from the speech engine and say what is missing on this computer.
            reason = f". {str(error)[:300]}" if isinstance(error, RuntimeError) else ""
            message = f"Speech recognition failed: {type(error).__name__}{reason}"
            log.warning(message)
            self._recent_errors.append(message)
            self.store.run("UPDATE audio SET attempts = ? WHERE id = ?", job["attempts"] + 1, job["id"])
            return job["lesson_id"]
        rate, t = job["rate"], job["t"]
        self.store.add_cues(
            job["lesson_id"],
            [Cue(t + c.start * rate, t + c.end * rate, c.text, "speech") for c in cues if c.text],
        )
        self.store.run("DELETE FROM audio WHERE id = ?", job["id"])
        path.unlink(missing_ok=True)
        return job["lesson_id"]

    def _next_frame(self) -> int:
        """Read the text on one screenshot. Returns the number of its lesson, or 0."""
        import json
        from dataclasses import asdict

        # The lesson whose note is waiting comes first.
        rows = self.store.rows(
            "SELECT f.id, f.path, f.lesson_id, COUNT(*) OVER () AS waiting"
            " FROM frames f JOIN lessons l ON l.id = f.lesson_id"
            " WHERE f.ocr_done = 0 ORDER BY l.state <> 'queued', f.id LIMIT 1"
        )
        if not rows:
            return 0
        reader = plugins.create_picked("ocr", self.config["ocr"], self.config.all())
        lines = []
        if reader:
            left = rows[0]["waiting"]
            self._reading = f"Reading screenshots, {left} left" if left > 1 else "Reading a screenshot"
            try:
                began = time.monotonic()
                lines = reader.read(str(self.store.media / rows[0]["path"]))
                self.store.took("Reading a screenshot", time.monotonic() - began)
            except Exception as error:  # noqa: BLE001
                message = f"Reading a screenshot failed: {type(error).__name__}"
                log.warning(message)
                self._recent_errors.append(message)
        self.store.run(
            "UPDATE frames SET ocr_done = 1, lines = ? WHERE id = ?",
            json.dumps([asdict(x) for x in lines]),
            rows[0]["id"],
        )
        return rows[0]["lesson_id"]

    def _finish_idle(self) -> None:
        """Write the note when a video was left without ending, for example by closing the tab."""
        limit = datetime.now(UTC) - timedelta(minutes=max(1, self.config["idle_minutes"]))
        for row in self.store.in_state("watching"):
            if datetime.fromisoformat(row["updated"]) < limit:
                self.finish(row["id"])

    def finish(self, lesson_id: int) -> None:
        """Watching stopped. Queue a note, unless there is nothing new to write about."""
        note = self.store.note(lesson_id)
        if not self.config["auto_generate"]:
            self.store.set_state(lesson_id, "captured", "Ready. Choose Write note when you want it.")
        elif note and note["edited"]:
            self.store.set_state(lesson_id, "done", "New material was captured. Your edited note was kept.")
        else:
            self.request_note(lesson_id)

    def _next_note(self) -> bool:
        queued = [r["id"] for r in self.store.rows("SELECT id FROM lessons WHERE state = 'queued' ORDER BY updated")]
        now = time.monotonic()
        self._asked = {n: self._asked.get(n, now) for n in queued}
        patience = PATIENCE[self.config["engine"] != "rules" and self.allow_ai]
        lesson_id = next((n for n in queued if now - self._asked[n] >= patience or not self._unread(n)), None)
        if lesson_id is None:
            return False
        self.store.set_state(lesson_id, "processing")
        self._writing = "Writing notes"
        early = "Some sound or screenshots are still being read. The note completes itself after that."
        self._unfinished = early if self._unread(lesson_id) else ""
        try:
            self.write_note(lesson_id)
        except Exception as error:  # noqa: BLE001
            log.warning(
                "note for lesson %s failed: %s",
                lesson_id,
                type(error).__name__,
                exc_info=log.isEnabledFor(logging.DEBUG),
            )
            message = str(error) if isinstance(error, NoteError) else f"Unexpected {type(error).__name__}"
            self._settle(lesson_id, "failed", message)
        return True

    def _settle(self, lesson_id: int, state: str, message: str) -> None:
        """Record how writing ended, unless watching went on meanwhile. Then the rest still has to be written."""
        now = self.store.lesson(lesson_id)
        if now and now.state not in ("watching", "queued"):
            self.store.set_state(lesson_id, state, " ".join(x for x in (message, self._unfinished) if x))

    def write_note(self, lesson_id: int) -> None:
        settings = self.config.all()
        data = self.store.lesson_data(lesson_id, settings["notes_scope"])
        words = sum(len(c.text.split()) for c in data.cues)
        if words < MIN_WORDS and not data.marks and not any(f.text for f in data.frames):
            if data.lesson.reading:
                raise NoteError("This page had too little text for a note.")
            raise NoteError(
                "There was not enough text to write a note. Turn on captions, or use Listen in the extension."
            )
        engines = self.engines()
        chosen = settings["engine"] if settings["engine"] in engines else "rules"
        kept_here = ""
        if engines[chosen].uses_ai:
            consent = Consent(self.store, settings)
            answer = consent.answer(lesson_id)
            if not answer:
                chosen = "rules"
                kept_here = consent.why_not(answer, "course" if data.lesson.course else "lesson")
                if answer is None:
                    kept_here = f"{WAITS} {kept_here}"
        engine = self._engine(chosen)

        def progress(done: int, total: int) -> None:
            self._writing = f"Writing notes, part {done} of {total}"

        before = self.store.note(lesson_id)
        began = time.monotonic()
        note = engine.generate(data, progress)
        how = "With AI" if note.engine != "rules" else "Without AI"
        self.store.took(f"Note, {how}", time.monotonic() - began, (data.lesson.duration or 0) / 60)
        note.made_with = __version__
        if (
            data.cues
            and not data.lesson.reading
            and (missing := without_words(data.cues, data.watched, data.lesson.duration))
        ):
            parts = ", ".join(f"{stamp(a)} to {stamp(b)}" for a, b in missing[:5])
            note.warnings.insert(
                0,
                f"No captions or speech arrived for {parts}, so this note leaves out what was said there. If somebody"
                " was talking, play that part again with captions showing and the video's tab in view.",
            )
        if self.store.lesson(lesson_id) is None:
            return  # deleted meanwhile
        if before:  # these took a model minutes
            old = Note.from_dict(before["data"])
            note.practice, note.scenarios = old.practice, old.scenarios
        if _edited_since(before, self.store.note(lesson_id)):
            self._settle(lesson_id, "done", "You edited this note while it was written again, so yours was kept.")
            return
        self._save(data, note, settings["note_length"], settings["timestamps"])
        try:
            result = self.export(lesson_id)
            message = result.message
        except ExportError as error:
            message = f"Not exported: {error}"
        except OSError as error:
            message = f"Not exported: {error.strerror or 'the file could not be saved'}"
        except Exception as error:  # noqa: BLE001 - the note itself is written and safe
            log.warning("export of lesson %s failed: %s", lesson_id, type(error).__name__)
            message = f"Not exported: unexpected {type(error).__name__}"
        self._settle(lesson_id, "done", " ".join(x for x in (kept_here, message) if x))
        self.course_changed(self.store.course_of(lesson_id))

    def _save(self, data: LessonData, note: Note, length: str, times: bool) -> None:
        settings = self.config.all()
        template = load_templates(self.store.home).get(settings["template"], BUILT_IN["study"])
        markdown = Renderer(data, note, template, settings["max_screenshots"], length != "full", times).render()
        look = {"length": length, "timestamps": times}
        self.store.save_note(data.lesson.id, note.engine, {**note.to_dict(), "look": look}, markdown)

    def _engine(self, name: str) -> Any:
        return plugins.create("engines", name, self.config.all())

    def draft(self, lesson_id: int) -> str:
        """The notes so far, by the rules, for the page beside the video. Nothing is stored."""
        data = self.store.lesson_data(lesson_id, "watched")
        state = (
            lesson_id,
            len(data.cues),
            data.watched,
            [bool(f.text) for f in data.frames],
            len(data.marks),
            self.config["timestamps"],
        )
        if self._draft[0] == state:
            return self._draft[1]
        if sum(len(c.text.split()) for c in data.cues) < MIN_WORDS:
            return ""
        settings = self.config.all()
        note = self._engine("rules").generate(data)
        live = Renderer(data, note, LIVE, settings["max_screenshots"], True, settings["timestamps"])
        text = "\n\n".join(live.sections())
        self._draft = (state, text)
        return text

    def ai_engine(self) -> Any:
        """The AI engine that was chosen, or None."""
        cls = self.engines().get(self.config["engine"])
        return self._engine(self.config["engine"]) if cls and cls.uses_ai else None

    def allow(self, allowed: bool, lesson_id: int | None = None, course_id: int | None = None) -> int:
        """Record whether a course may be sent to the AI service. Returns the number of notes that are written again."""
        consent = Consent(self.store, self.config.all())
        if not consent.service:
            raise NoteError("The AI model runs on this computer, so there is nothing to ask.")
        if lesson_id is not None:
            course_id = self.store.course_of(lesson_id)
        self.store.set_consent(lesson_id, course_id, consent.service, allowed)
        mine = [
            r["id"]
            for r in self.store.rows(
                "SELECT l.id FROM lessons l JOIN notes n ON n.lesson_id = l.id WHERE l.state = 'done' AND n.edited = 0"
                " AND (l.course_id = ?1 OR ?1 IS NULL AND l.id = ?2) AND substr(l.message, 1, length(?3)) = ?3",
                course_id,
                lesson_id,
                WAITS,
            )
        ]
        for n in mine:
            if allowed:
                self.request_note(n)
            else:
                self.store.set_state(n, "done", "")
        return len(mine) if allowed else 0

    def meaning(self) -> Meaning | None:
        """The search by meaning, for those who chose a model for it."""
        engine, model = self.ai_engine(), self.config["search_model"].strip()
        return Meaning(self.store, engine.embed, model) if model and hasattr(engine, "embed") else None

    def _learn_next(self) -> bool:
        """Prepare one lesson for the search by meaning."""
        if time.monotonic() < self._learn_after or not (meaning := self.meaning()):
            return False
        if not (found := meaning.next()):
            self.meaning_problem = ""
            return False
        lesson_id, version = found
        self._writing = "Preparing the search by meaning"
        lesson, stored = self.store.lesson(lesson_id), self.store.note(lesson_id)
        if not lesson or not stored:
            return True
        try:
            meaning.learn(lesson_id, texts(self.store, lesson, Note.from_dict(stored["data"])), version)
        except (NoteError, OSError, ValueError, KeyError, TypeError) as error:
            self.meaning_problem = str(error) if isinstance(error, NoteError) else "The model gave no usable answer."
            self._learn_after = time.monotonic() + LEARN_AGAIN
            return False
        self.meaning_problem = ""
        return True

    def find(self, question: str, course_id: int | None = None) -> tuple[list[Passage], str]:
        """The parts of the notes that answer a question, and what kept the search by meaning from helping."""
        near, problem = {}, ""
        if meaning := self.meaning():
            try:
                near, problem = meaning.near(question), self.meaning_problem
            except NoteError as error:
                problem = str(error)
            except (OSError, ValueError, KeyError, TypeError):
                problem = "The model gave no usable answer."
        return find(self.store, question, course_id, near), problem

    def practice(self, lesson_id: int) -> str:
        """Let the model write a task for a lesson and add it to the note. This takes as long as the model needs."""
        engine = self._engine_for(lesson_id, "practice", "A practice task needs")
        before = self._changeable(lesson_id)
        if before["edited"]:
            raise NoteError("You edited this note, so nothing was added. Write it again first to get a practice task.")
        data = self.store.lesson_data(lesson_id, self.config["notes_scope"])
        made = engine.practice(data, Note.from_dict(before["data"]))
        now = self._changeable(lesson_id)
        if _edited_since(before, now):
            raise NoteError("You edited this note while the task was written, so yours was kept.")
        note = Note.from_dict(now["data"])
        note.practice = made
        look = now["data"].get("look") or {"length": "full", "timestamps": True}
        return self._show(data, note, look["length"], look["timestamps"])

    def scenarios(self, lesson_id: int) -> int:
        """Let the model write scenario questions. They are kept beside the note, so the note itself does not change."""
        engine = self._engine_for(lesson_id, "scenarios", "Scenarios by AI need")
        before = self._changeable(lesson_id)
        data = self.store.lesson_data(lesson_id, self.config["notes_scope"])
        made = engine.scenarios(data, Note.from_dict(before["data"]))
        self.store.keep_scenarios(lesson_id, made)
        return len(made)

    def _engine_for(self, lesson_id: int, what: str, needs: str) -> Any:
        """The AI engine, when there is one that can do this and the lesson may be sent to it."""
        engine = self.ai_engine()
        if not hasattr(engine, what):
            raise NoteError(f"{needs} an AI model. Choose With AI in the settings.")
        consent = Consent(self.store, self.config.all())
        if not (answer := consent.answer(lesson_id)):
            raise NoteError(consent.why_not(answer))
        return engine

    def _changeable(self, lesson_id: int) -> dict[str, Any]:
        lesson, stored = self.store.lesson(lesson_id), self.store.note(lesson_id)
        if not lesson or not stored:
            raise NoteError("This lesson has no note yet.")
        if lesson.state in ("queued", "processing"):
            raise NoteError("This note is being written. Try again when it is ready.")
        return stored

    def restyle(self, lesson_id: int, length: str, times: bool) -> str:
        """Print a stored note again, shorter or longer or without times. Nothing is written anew, so it is instant."""
        stored = self._changeable(lesson_id)
        data = self.store.lesson_data(lesson_id, self.config["notes_scope"])
        return self._show(data, Note.from_dict(stored["data"]), length, times)

    def _show(self, data: LessonData, note: Note, length: str, times: bool) -> str:
        self._save(data, note, length, times)
        try:
            return self.export(data.lesson.id).message
        except (ExportError, OSError) as error:
            return f"Not exported: {error}"

    def restyle_all(self) -> tuple[int, int]:
        """Give all notes the look from the settings. Returns how many changed, and how many were kept as edited."""
        kept = done = 0
        for lesson, _ in self.store.notes():
            stored = self.store.note(lesson.id)
            if stored["edited"]:
                kept += 1
                self._export_quietly(lambda n=lesson.id: self.export(n))
            elif lesson.state not in ("queued", "processing"):
                self.restyle(lesson.id, self.config["note_length"], self.config["timestamps"])
                done += 1
        for course in self.store.courses():
            self.course_changed(course["id"])
            guide = self.store.guide(course["id"])
            if guide and guide["edited"] and self.config["course_guides"]:
                self._export_quietly(lambda n=course["id"]: self.export_guide(n))
        return done, kept

    def corrected(self, before: dict[int, list[str]]) -> dict[str, int]:
        """Bring the notes up to date after a change to the corrections. `before` is what each lesson said until then.

        Notes by the rules are written again. A model needs minutes for that, so its notes are corrected in place.
        """
        out = {"lessons": 0, "kept": 0}
        for lesson, _ in self.store.notes():
            if before.get(lesson.id) == self.said(lesson.id):
                continue
            stored = self.store.note(lesson.id)
            self.store.index(lesson.id, stored["markdown"])
            if stored["edited"] or lesson.state in ("queued", "processing", "watching"):
                out["kept"] += bool(stored["edited"])
                continue
            out["lessons"] += 1
            if stored["engine"] == "rules":
                self.request_note(lesson.id)
                continue
            look = stored["data"].pop("look", None) or {"length": "full", "timestamps": True}
            note = Note.from_dict(correct_note(stored["data"], self.store.corrections()))
            data = self.store.lesson_data(lesson.id, self.config["notes_scope"])
            self._show(data, note, look["length"], look["timestamps"])
            self.course_changed(self.store.course_of(lesson.id))
        return out

    def said(self, lesson_id: int) -> list[str]:
        return [c.text for c in self.store.cues(lesson_id)]

    def not_saved(self) -> list[int]:
        """Lessons with a note that is not in the notes app that was chosen, or in another folder of the disk."""
        destination = self.config["destination"]
        target = self._exporter(destination)
        out = []
        for row in self.store.rows(
            "SELECT n.lesson_id, e.target FROM notes n LEFT JOIN exports e"
            " ON e.lesson_id = n.lesson_id AND e.destination = ?",
            destination,
        ):
            files = hasattr(target, "root")
            there = row["target"] and (not files or Path(row["target"]).is_relative_to(target.root()))
            if not there:
                out.append(row["lesson_id"])
        return out

    def save_missing(self) -> tuple[int, str]:
        """Returns how many notes were saved, and what stopped the others."""
        saved, problem, courses = 0, "", set()
        for lesson_id in self.not_saved():
            try:
                self.export(lesson_id)
                saved += 1
                courses.add(self.store.course_of(lesson_id))
            except ExportError as error:
                problem = str(error)
            except OSError as error:
                problem = error.strerror or "a file could not be saved"
            else:
                self.store.run(
                    "UPDATE lessons SET message = '' WHERE id = ? AND message LIKE 'Not exported%'", lesson_id
                )
        for course_id in courses - {None} if self.config["course_guides"] else ():
            if (self.store.guide(course_id) or {"markdown": ""})["markdown"]:
                self._export_quietly(lambda n=course_id: self.export_guide(n))
        return saved, problem

    def _export_quietly(self, work: Callable[[], Any]) -> None:
        try:
            work()
        except (ExportError, OSError) as error:
            log.warning("export failed: %s", type(error).__name__)

    # Course guides

    def course_changed(self, course_id: int | None) -> None:
        """Keep the guide of a course up to date, for those who want one. One lesson alone does not need a guide."""
        if course_id is None:
            return
        guide = self.store.guide(course_id)
        if not self.config["course_guides"]:
            if guide and guide["markdown"] and guide["state"] not in ("queued", "processing"):
                self.store.set_guide_state(course_id, "done", "Your notes changed since this guide was written.")
        elif guide and guide["edited"]:
            message = "Your notes changed since you edited this guide. Write it again to include them."
            self.store.set_guide_state(course_id, "done", message)
        elif guide or len(self.store.notes(course_id)) > 1:
            self.store.queue_guide(course_id)
            self.wake()

    def request_guide(self, course_id: int) -> None:
        self.store.queue_guide(course_id, use_ai=self.config["engine"] != "rules" and self.allow_ai)
        self.wake()

    def _next_guide(self) -> bool:
        rows = self.store.rows("SELECT course_id, use_ai FROM guides WHERE state = 'queued' LIMIT 1")
        if not rows:
            return False
        course_id = rows[0]["course_id"]
        self.store.set_guide_state(course_id, "processing")
        self._writing = "Writing a course guide"
        try:
            message = self.write_guide(course_id, bool(rows[0]["use_ai"]))
            if self.store.guide(course_id)["state"] == "processing":  # not when a change queued it again meanwhile
                self.store.set_guide_state(course_id, "done", message)
        except Exception as error:  # noqa: BLE001
            log.warning("guide for course %s failed: %s", course_id, type(error).__name__)
            message = str(error) if isinstance(error, NoteError) else f"Unexpected {type(error).__name__}"
            self.store.set_guide_state(course_id, "failed", message)
        return True

    def write_guide(self, course_id: int, use_ai: bool = False) -> str:
        """Write and export a guide. Returns a message for the person, or an empty one."""
        old = self.store.guide(course_id)
        notes = self.store.notes(course_id)
        if not old or not notes:
            raise NoteError("No lesson of this course has a note yet.")
        guide = build_guide(old["course"], notes, self.store.other_courses(old["course"]))
        if use_ai:
            settings = self.config.all()
            engine = self.engines().get(settings["engine"])
            consent = Consent(self.store, settings)
            if not (answer := consent.answer(course_id=course_id)):
                guide.warnings.insert(0, f"This guide was written without AI. {consent.why_not(answer)}")
            elif hasattr(engine, "course"):
                self._engine(settings["engine"]).course(guide)
        elif old["ai"] and self.allow_ai:
            guide.restore_ai(old["ai"])
        markdown = GuideRenderer(guide, self.config["timestamps"]).render()
        if _edited_since(old, self.store.guide(course_id)):
            return "You edited this guide while it was written again, so yours was kept."
        self.store.save_guide(course_id, guide.engine, guide.ai_part() if guide.engine != "rules" else None, markdown)
        if not self.config["course_guides"]:
            return "This guide is in JotAlong. To add it to your notes as a file, press Save to notes app."
        try:
            return self.export_guide(course_id).message
        except ExportError as error:
            return f"Not exported: {error}"
        except OSError as error:
            return f"Not exported: {error.strerror or 'the file could not be saved'}"

    def export_guide(self, course_id: int, destination: str = "", force: bool = False) -> Result:
        destination = destination or self.config["destination"]
        guide = self.store.guide(course_id)
        if not guide or not guide["markdown"]:
            raise ExportError("This course has no guide yet.")
        previous = self.store.rows(
            "SELECT * FROM guide_exports WHERE course_id = ? AND destination = ?", course_id, destination
        )
        result = self._export_about_course(
            *(course_id, "Course guide", f"course:{guide['course']}", guide), previous, destination, force
        )
        self.store.run(
            "INSERT OR REPLACE INTO guide_exports VALUES (?,?,?,?,datetime('now'))",
            course_id,
            destination,
            result.target,
            result.digest,
        )
        return result

    def export_document(self, document_id: int, destination: str = "", force: bool = False) -> Result:
        """Save a document as one note. It only happens when the person asks for it."""
        destination = destination or self.config["destination"]
        shelf = Shelf(self.store, self.config, self.allow_ai)
        try:
            about, made = shelf.document(document_id), shelf.finished(document_id)
        except DocumentError as error:
            raise ExportError(str(error)) from None
        previous = self.store.rows(
            "SELECT * FROM document_exports WHERE document_id = ? AND destination = ?", document_id, destination
        )
        text = {"course": about["course"], "markdown": made.markdown, "updated": about["updated"]}
        result = self._export_about_course(
            about["course_id"],
            about["label"],
            f"document:{about['kind']}:{about['course']}",
            text,
            previous,
            destination,
            force,
        )
        self.store.run(
            "INSERT OR REPLACE INTO document_exports VALUES (?,?,?,?,datetime('now'))",
            *(document_id, destination, result.target, result.digest),
        )
        return result

    def _export_about_course(
        self,
        course_id: int,
        name: str,
        key: str,
        text: dict[str, Any],
        previous: list[dict[str, Any]],
        destination: str,
        force: bool,
    ) -> Result:
        """Save a text about a whole course next to its lessons."""
        exporter = self._exporter(destination)
        shown = {int(n) for n in re.findall(r"\(frame:(\d+)\)", text["markdown"])}
        frames = {f.id: f for lesson, _ in self.store.notes(course_id) for f in self.store.frames(lesson.id)}
        # Without a folder for each course, every file needs the name of its course.
        alone = "{course}" in self.config["path_template"]
        title = name if alone else f"{text['course']} - {name}"
        as_lesson = Lesson(0, key, "", title, text["course"], platform="")
        as_lesson.created = text["updated"]
        bundle = Bundle(
            lesson=as_lesson,
            markdown=text["markdown"],
            frames={n: f for n, f in frames.items() if n in shown},
            media=self.store.media,
            keywords=[name.lower().replace(" ", "-")],
            previous=previous[0] if previous else None,
            lesson_name=lambda n: self._lesson_name(n, destination),
            lesson_target=lambda n: self._lesson_target(n, destination),
        )
        return exporter.export(bundle, force)

    def _exporter(self, destination: str) -> Any:
        if destination not in plugins.load("exporters"):
            raise ExportError(f"There is no destination called {destination}.")
        return plugins.create("exporters", destination, self.config.all(), self.store.home)

    def _lesson_target(self, lesson_id: int, destination: str) -> str:
        return (self.store.export_record(lesson_id, destination) or {"target": ""})["target"]

    def _lesson_name(self, lesson_id: int, destination: str) -> str:
        target = self._lesson_target(lesson_id, destination)
        if target.endswith(".md"):
            return Path(target).stem
        found = self.store.lesson(lesson_id)
        return fill_template(note_template(self.config["path_template"]), found)[-1] if found else ""

    def export(self, lesson_id: int, destination: str = "", force: bool = False) -> Result:
        settings = self.config.all()
        destination = destination or settings["destination"]
        exporter = self._exporter(destination)
        lesson, note = self.store.lesson(lesson_id), self.store.note(lesson_id)
        if not lesson or not note:
            raise ExportError("This lesson has no note yet.")

        bundle = Bundle(
            lesson=lesson,
            markdown=note["markdown"],
            frames={f.id: f for f in self.store.frames(lesson_id)},
            media=self.store.media,
            keywords=note["data"].get("keywords", []),
            previous=self.store.export_record(lesson_id, destination),
            lesson_name=lambda n: self._lesson_name(n, destination),
            lesson_target=lambda n: self._lesson_target(n, destination),
            terms=[
                *(c["term"] for c in note["data"].get("concepts", [])),
                *note["data"].get("tools", []),
                *note["data"].get("keywords", [])[:8],
            ],
            ours=self.store.targets(destination),
        )
        result = exporter.export(bundle, force)
        self.store.save_export(lesson_id, destination, result.target, result.digest)
        return result

    def report(self, edition: str) -> str:
        """What a developer needs to find a fault. It never holds titles, addresses or words from a lesson."""
        settings, rows = self.config.all(), self.store.rows
        ocr, speech = plugins.pick("ocr", settings["ocr"]), plugins.pick("transcribers", settings["speech"])
        out = [
            f"JotAlong {__version__}, {edition}, {platform.system()} {platform.release()},"
            f" Python {platform.python_version()}",
            f"Notes: {settings['engine']}. Saved to: {settings['destination']}. Automatic: {settings['auto_generate']}",
            f"Screen text: {ocr.name if ocr else 'none'}. Speech: {speech.name if speech else 'none'}",
            f"Paused: {self.paused}. Now: {self.activity or 'nothing'}. Workers: "
            + ", ".join(f"{t.name} {'runs' if t.is_alive() else 'STOPPED'}" for t in self._threads),
        ]
        out += [f"Problem: {x}" for x in self._recent_errors]
        for lesson in self.store.lessons()[:6]:
            n = lesson["id"]
            minutes = (datetime.now(UTC) - datetime.fromisoformat(lesson["updated"])).total_seconds() / 60
            lines = rows("SELECT source, COUNT(*) AS n FROM cues WHERE lesson_id = ? GROUP BY source", n)
            sound = rows("SELECT COUNT(*) AS n, COALESCE(MAX(attempts), 0) AS tries FROM audio WHERE lesson_id = ?", n)[
                0
            ]
            shots = rows("SELECT COUNT(*) AS n, COALESCE(SUM(ocr_done), 0) AS read FROM frames WHERE lesson_id = ?", n)[
                0
            ]
            seen = sum(b - a for a, b in self.store.watched(n))
            heard = ", ".join(f"{r['source']} {r['n']}" for r in lines)
            out.append(
                f"Lesson {n} ({lesson['platform']}): {lesson['state']} for {minutes:.0f} min,"
                f" watched {seen:.0f} of {lesson['duration'] or 0:.0f} s,"
                f" lines {heard or 'none'},"
                f" sound waiting {sound['n']} (tries {sound['tries']}),"
                f" screenshots read {shots['read']} of {shots['n']},"
                f" note {lesson['engine'] or 'none'}. {lesson['message']}"
            )
        return "\n".join(out).replace(str(Path.home()), "~")

    def status(self) -> dict[str, Any]:
        def options(group: str) -> list[dict[str, Any]]:
            out = []
            for name, cls in sorted(plugins.load(group).items()):
                ok, message = cls.available()
                out.append({"name": name, "available": ok, "message": message})
            return out

        waiting = self.store.rows(f"SELECT COUNT(*) AS n FROM audio WHERE {WAITING}")[0]["n"]  # noqa: S608
        return {
            "paused": self.paused,
            "activity": self.activity,
            "audio_waiting": waiting,
            "errors": list(self._recent_errors)[-3:],
            "speech_ready": self.transcriber() is not None,
            "ai": self.ai_engine() is not None,
            "engines": [
                {"name": n, "label": c.label, "uses_ai": c.uses_ai}
                for n, c in sorted(self.engines().items(), key=lambda x: x[1].uses_ai)
            ],
            "transcribers": options("transcribers"),
            "ocr": options("ocr"),
            "exporters": [{"name": n, "label": c.label} for n, c in plugins.load("exporters").items()],
            "providers": sorted(plugins.load("providers")),
            "templates": [
                {"name": t.name, "description": t.description} for t in load_templates(self.store.home).values()
            ],
        }


def wav_seconds(path: Path) -> float:
    with wave.open(str(path)) as wav:
        return wav.getnframes() / (wav.getframerate() or 1)


def _edited_since(before: dict[str, Any] | None, after: dict[str, Any] | None) -> bool:
    """True when the person changed the text while a new one was being written, which can take a model minutes."""
    return bool(after and after["edited"] and (before is None or after["markdown"] != before["markdown"]))


class NoteError(Exception):
    """A reason, in words meant for the person, why no note could be written."""
