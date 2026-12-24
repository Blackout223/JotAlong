"""Background work: speech to text, reading screenshots, writing notes and exporting them.

Everything waiting to be done is recorded in the database, so a crash or a reboot loses nothing.
"""

from __future__ import annotations

import logging
import re
import threading
import wave
from collections import deque
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from . import plugins
from .config import Config
from .course import build_guide
from .exporters.base import Bundle, ExportError, Result, fill_template, note_template
from .guide import GuideRenderer
from .media import changed, is_blank, open_image, signature
from .models import Cue, Lesson
from .render import Renderer
from .storage import Store
from .templates import BUILT_IN, load_templates

log = logging.getLogger(__name__)

SAME_PICTURE = 0.006  # share of the picture that may differ, about one short word
MAX_FRAMES = 300
MIN_WORDS = 25


class Pipeline:
    def __init__(self, store: Store, config: Config, allow_ai: bool = True) -> None:
        self.allow_ai = allow_ai
        self.store, self.config = store, config
        self.paused = False
        self.activity = ""
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._recent_errors: deque[str] = deque(maxlen=20)

    # Capture side, called from the web server

    def add_frame(self, lesson_id: int, t: float, data: bytes, reason: str) -> tuple[int | None, str]:
        image = open_image(data)
        if is_blank(image):
            return None, "blank"
        picture = signature(image)
        known = self.store.frame_hashes(lesson_id)
        if reason != "manual":
            if any(changed(picture, other) <= SAME_PICTURE for other in known):
                return None, "duplicate"
            if len(known) >= MAX_FRAMES:
                return None, "full"
        name = f"{int(t * 1000):09d}-{len(known)}.jpg"
        image.save(self.store.lesson_dir(lesson_id) / name, "JPEG", quality=85)
        frame_id = self.store.add_frame(lesson_id, t, f"{lesson_id}/{name}", picture, reason)
        self._wake.set()
        return frame_id, "saved"

    def add_audio(self, lesson_id: int, t: float, rate: float, data: bytes) -> None:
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
        self._wake.set()

    def request_note(self, lesson_id: int) -> None:
        self.store.set_state(lesson_id, "queued")
        self._wake.set()

    # Worker

    def start(self) -> None:
        for row in self.store.in_state("processing"):  # interrupted by a crash
            self.store.set_state(row["id"], "queued")
        self.store.run("UPDATE guides SET state = 'queued' WHERE state = 'processing'")
        self.store.run("UPDATE audio SET attempts = 0")  # what was wrong may be solved since the last start
        self._thread = threading.Thread(target=self._loop, name="jotalong-worker", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()
        if self._thread:
            self._thread.join(timeout=5)

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                busy = self.step()
            except Exception as error:  # noqa: BLE001 - the worker must survive anything
                log.warning(
                    "background step failed: %s", type(error).__name__, exc_info=log.isEnabledFor(logging.DEBUG)
                )
                busy = False
            if not busy:
                self._wake.wait(timeout=5)
                self._wake.clear()

    def drain(self) -> None:
        """Do all waiting work now. Used by the command line and by tests."""
        while self.step():
            pass

    def step(self) -> bool:
        """Do one piece of work. Returns False when nothing is waiting."""
        try:
            if self._next_audio() or self._next_frame():
                return True
            self._finish_idle()
            return self._next_note() or self._next_guide()
        finally:
            self.activity = ""

    def engines(self) -> dict[str, Any]:
        """Note engines. The model-free edition ignores AI engines, even when they are installed beside it."""
        return {n: c for n, c in plugins.load("engines").items() if self.allow_ai or not c.uses_ai}

    def transcriber(self) -> Any | None:
        cls = plugins.pick("transcribers", self.config["speech"])
        return cls(self.config.all()) if cls else None

    def _next_audio(self) -> bool:
        rows = self.store.rows("SELECT * FROM audio WHERE attempts < 3 ORDER BY id LIMIT 1")
        if not rows:
            return False
        job = rows[0]
        path = self.store.media / job["path"]
        engine = self.transcriber()
        if engine is None:
            # Audio is never kept once there is nothing that could turn it into text.
            path.unlink(missing_ok=True)
            self.store.run("DELETE FROM audio WHERE id = ?", job["id"])
            return True
        self.activity = "Transcribing audio"
        try:
            cues = engine.transcribe(str(path), self.store.lesson(job["lesson_id"]).language)
        except Exception as error:  # noqa: BLE001
            # The words of a RuntimeError come from the speech engine and say what is missing on this computer.
            reason = f". {str(error)[:300]}" if isinstance(error, RuntimeError) else ""
            message = f"Speech recognition failed: {type(error).__name__}{reason}"
            log.warning(message)
            self._recent_errors.append(message)
            self.store.run("UPDATE audio SET attempts = attempts + 1 WHERE id = ?", job["id"])
            return True
        rate, t = job["rate"], job["t"]
        self.store.add_cues(
            job["lesson_id"],
            [Cue(t + c.start * rate, t + c.end * rate, c.text, "speech") for c in cues if c.text],
        )
        self.store.run("DELETE FROM audio WHERE id = ?", job["id"])
        path.unlink(missing_ok=True)
        lesson_id = job["lesson_id"]
        waiting = self.store.rows("SELECT id FROM audio WHERE lesson_id = ? AND attempts < 3", lesson_id)
        # Sound that could not be read before can now complete a note that was written, or given up, without it.
        if not waiting and self.store.lesson(lesson_id).state in ("done", "failed"):
            self.finish(lesson_id)
        return True

    def _next_frame(self) -> bool:
        import json
        from dataclasses import asdict

        # The lesson whose note is waiting comes first.
        rows = self.store.rows(
            "SELECT f.id, f.path, COUNT(*) OVER () AS waiting FROM frames f JOIN lessons l ON l.id = f.lesson_id"
            " WHERE f.ocr_done = 0 ORDER BY l.state <> 'queued', f.id LIMIT 1"
        )
        if not rows:
            return False
        cls = plugins.pick("ocr", self.config["ocr"])
        lines = []
        if cls:
            left = rows[0]["waiting"]
            self.activity = f"Reading screenshots, {left} left" if left > 1 else "Reading a screenshot"
            try:
                lines = cls().read(str(self.store.media / rows[0]["path"]))
            except Exception as error:  # noqa: BLE001
                message = f"Reading a screenshot failed: {type(error).__name__}"
                log.warning(message)
                self._recent_errors.append(message)
        self.store.run(
            "UPDATE frames SET ocr_done = 1, lines = ? WHERE id = ?",
            json.dumps([asdict(x) for x in lines]),
            rows[0]["id"],
        )
        return True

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
        rows = self.store.rows("SELECT id FROM lessons WHERE state = 'queued' ORDER BY updated LIMIT 1")
        if not rows:
            return False
        lesson_id = rows[0]["id"]
        self.store.set_state(lesson_id, "processing")
        self.activity = "Writing notes"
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
            self.store.set_state(lesson_id, state, message)

    def write_note(self, lesson_id: int) -> None:
        settings = self.config.all()
        data = self.store.lesson_data(lesson_id, settings["notes_scope"])
        words = sum(len(c.text.split()) for c in data.cues)
        if words < MIN_WORDS and not data.marks and not any(f.text for f in data.frames):
            raise NoteError(
                "There was not enough text to write a note. Turn on captions, or use Listen in the extension."
            )
        engines = self.engines()
        engine = (engines.get(settings["engine"]) or engines["rules"])(settings)

        def progress(done: int, total: int) -> None:
            self.activity = f"Writing notes, part {done} of {total}"

        before = self.store.note(lesson_id)
        note = engine.generate(data, progress)
        if self.store.lesson(lesson_id) is None:
            return  # deleted meanwhile
        if _edited_since(before, self.store.note(lesson_id)):
            self._settle(lesson_id, "done", "You edited this note while it was written again, so yours was kept.")
            return
        templates = load_templates(self.store.home)
        template = templates.get(settings["template"], BUILT_IN["study"])
        markdown = Renderer(data, note, template, settings["max_screenshots"]).render()
        self.store.save_note(lesson_id, note.engine, note.to_dict(), markdown)
        try:
            result = self.export(lesson_id)
            self._settle(lesson_id, "done", result.message)
        except ExportError as error:
            self._settle(lesson_id, "done", f"Not exported: {error}")
        except OSError as error:
            self._settle(lesson_id, "done", f"Not exported: {error.strerror or 'the file could not be saved'}")
        except Exception as error:  # noqa: BLE001 - the note itself is written and safe
            log.warning("export of lesson %s failed: %s", lesson_id, type(error).__name__)
            self._settle(lesson_id, "done", f"Not exported: unexpected {type(error).__name__}")
        self.course_changed(self.store.course_of(lesson_id))

    # Course guides

    def course_changed(self, course_id: int | None) -> None:
        """Keep the guide of a course up to date. One lesson alone does not need a guide."""
        if course_id is None or not self.config["course_guides"]:
            return
        guide = self.store.guide(course_id)
        if guide and guide["edited"]:
            message = "Your notes changed since you edited this guide. Write it again to include them."
            self.store.set_guide_state(course_id, "done", message)
        elif guide or len(self.store.notes(course_id)) > 1:
            self.store.queue_guide(course_id)
            self._wake.set()

    def request_guide(self, course_id: int) -> None:
        self.store.queue_guide(course_id, use_ai=self.config["engine"] != "rules" and self.allow_ai)
        self._wake.set()

    def _next_guide(self) -> bool:
        rows = self.store.rows("SELECT course_id, use_ai FROM guides WHERE state = 'queued' LIMIT 1")
        if not rows:
            return False
        course_id = rows[0]["course_id"]
        self.store.set_guide_state(course_id, "processing")
        self.activity = "Writing a course guide"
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
            if hasattr(engine, "course"):
                engine(settings).course(guide)
        elif old["ai"] and self.allow_ai:
            guide.restore_ai(old["ai"])
        markdown = GuideRenderer(guide).render()
        if _edited_since(old, self.store.guide(course_id)):
            return "You edited this guide while it was written again, so yours was kept."
        self.store.save_guide(course_id, guide.engine, guide.ai_part() if guide.engine != "rules" else None, markdown)
        try:
            return self.export_guide(course_id).message
        except ExportError as error:
            return f"Not exported: {error}"
        except OSError as error:
            return f"Not exported: {error.strerror or 'the file could not be saved'}"

    def export_guide(self, course_id: int, destination: str = "", force: bool = False) -> Result:
        settings = self.config.all()
        destination = destination or settings["destination"]
        cls = self._exporter(destination)
        guide = self.store.guide(course_id)
        if not guide or not guide["markdown"]:
            raise ExportError("This course has no guide yet.")
        shown = {int(n) for n in re.findall(r"\(frame:(\d+)\)", guide["markdown"])}
        frames = {f.id: f for lesson, _ in self.store.notes(course_id) for f in self.store.frames(lesson.id)}
        previous = self.store.rows(
            "SELECT * FROM guide_exports WHERE course_id = ? AND destination = ?", course_id, destination
        )
        as_lesson = Lesson(0, f"course:{guide['course']}", "", "Course guide", guide["course"], platform="")
        as_lesson.created = guide["updated"]
        bundle = Bundle(
            lesson=as_lesson,
            markdown=guide["markdown"],
            frames={n: f for n, f in frames.items() if n in shown},
            media=self.store.media,
            keywords=["course-guide"],
            previous=previous[0] if previous else None,
            lesson_name=lambda n: self._lesson_name(n, destination),
            lesson_target=lambda n: self._lesson_target(n, destination),
        )
        result = cls(settings, self.store.home).export(bundle, force)
        self.store.run(
            "INSERT OR REPLACE INTO guide_exports VALUES (?,?,?,?,datetime('now'))",
            course_id,
            destination,
            result.target,
            result.digest,
        )
        return result

    def _exporter(self, destination: str) -> Any:
        cls = plugins.load("exporters").get(destination)
        if cls is None:
            raise ExportError(f"There is no destination called {destination}.")
        return cls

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
        cls = self._exporter(destination)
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
        )
        result = cls(settings, self.store.home).export(bundle, force)
        self.store.save_export(lesson_id, destination, result.target, result.digest)
        return result

    def status(self) -> dict[str, Any]:
        def options(group: str) -> list[dict[str, Any]]:
            out = []
            for name, cls in sorted(plugins.load(group).items()):
                ok, message = cls.available()
                out.append({"name": name, "available": ok, "message": message})
            return out

        waiting = self.store.rows("SELECT COUNT(*) AS n FROM audio WHERE attempts < 3")[0]["n"]
        return {
            "paused": self.paused,
            "activity": self.activity,
            "audio_waiting": waiting,
            "errors": list(self._recent_errors)[-3:],
            "speech_ready": self.transcriber() is not None,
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


def _edited_since(before: dict[str, Any] | None, after: dict[str, Any] | None) -> bool:
    """True when the person changed the text while a new one was being written, which can take a model minutes."""
    return bool(after and after["edited"] and (before is None or after["markdown"] != before["markdown"]))


class NoteError(Exception):
    """A reason, in words meant for the person, why no note could be written."""
