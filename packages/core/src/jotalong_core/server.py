"""Local web server: the capture API used by the extension, and the dashboard.

It listens on 127.0.0.1 only. Any website can send requests to that address, so every API call needs
the access token, and the Host header is checked to stop DNS rebinding.
"""

from __future__ import annotations

import hmac
import json
import re
import secrets
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any, Literal
from urllib.parse import quote

from fastapi import Body, FastAPI, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__, ask, backup, exams, health, lab, mock, plugins, progress, review, scenarios
from .config import Config, access_token
from .consent import Consent
from .course import build_library
from .documents.shelf import DocumentError, Shelf
from .exporters.base import ExportError, safe_name
from .exporters.obsidian import find_vaults
from .knowledge import build_knowledge
from .models import Cue, Lesson, Note, Question
from .models_here import Models
from .pipeline import NoteError, Pipeline
from .render import anki, practice_text
from .risk import warning
from .startup import Startup
from .storage import Store, now
from .timeline import clean_text

WEB = Path(__file__).parent / "web"
PLAYABLE = {".mp4", ".m4v", ".webm", ".mov", ".mkv", ".ogv", ".mp3", ".m4a", ".wav", ".ogg"}
MAX_BODY = 12 * 1024 * 1024
Seconds = Annotated[float, Field(ge=0, le=7 * 86400, allow_inf_nan=False)]


class LessonIn(BaseModel):
    key: str = Field(min_length=1, max_length=600)
    url: str = Field(max_length=3000, pattern=r"^https?://")
    title: str = Field(min_length=1, max_length=400)
    course: str = Field("", max_length=300)
    number: int | None = Field(None, ge=0, le=9999)
    teacher: str = Field("", max_length=200)
    platform: str = Field("generic", max_length=40)
    duration: Seconds | None = None
    language: str = Field("", max_length=20)
    several_videos: bool = False  # the address does not say which video of the page this is
    time_link: str = Field("", max_length=3100, pattern=r"^(https?://.*\{t\}.*)?$")


class CueIn(BaseModel):
    start: Seconds
    end: Seconds
    text: str = Field(max_length=4000)


class CuesIn(BaseModel):
    source: Literal["track", "dom"]
    cues: list[CueIn] = Field(max_length=5000)


class ProgressIn(BaseModel):
    ranges: list[tuple[Seconds, Seconds]] = Field(max_length=500)


class MarkIn(BaseModel):
    t: Seconds
    kind: Literal["important", "note"]
    text: str = Field("", max_length=5000)


class RenameIn(BaseModel):
    title: str = Field(min_length=1, max_length=400)
    course: str = Field("", max_length=300)
    number: int | None = Field(None, ge=0, le=9999)
    teacher: str | None = Field(None, max_length=200)


class AnswerIn(BaseModel):
    lesson: int
    question: str = Field(min_length=1, max_length=5000)
    known: bool


class ExamIn(BaseModel):
    built_in: str = Field("", max_length=40)
    name: str = Field("", max_length=200)
    text: str = Field("", max_length=200_000)


class DoneIn(BaseModel):
    objective: str = Field(min_length=1, max_length=5000)
    done: bool


class StepIn(BaseModel):
    key: str = Field(pattern=r"^[0-9a-f]{12}$")
    done: bool


class ScenarioIn(BaseModel):
    lesson: int
    key: str = Field(pattern=r"^[0-9a-f]{12}$")
    right: bool


class ScoreIn(BaseModel):
    right: int = Field(ge=0, le=90)
    asked: int = Field(ge=1, le=90)


class CorrectionIn(BaseModel):
    wrong: str = Field(min_length=2, max_length=100, pattern=r"\w")
    right: str = Field(min_length=1, max_length=100, pattern=r"\w")


class QuestionIn(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    course: int | None = None  # look in this course only
    answer: bool = False  # let the AI model write an answer from what was found


class DocumentIn(BaseModel):
    course: int
    kind: str = Field(min_length=1, max_length=60)


class LookIn(BaseModel):
    length: Literal["short", "full"]
    timestamps: bool


def _older(made_with: str) -> bool:
    """Was this note made by rules that have become better since? The last number of a version is for repairs."""
    return made_with.split(".")[:2] != __version__.split(".")[:2]


def create_app(
    home: Path,
    edition: str,
    port: int,
    overrides: dict[str, Any] | None = None,
    allow_ai: bool = True,
    startup: Startup | None = None,
) -> FastAPI:
    """`startup` writes shortcuts. The command line puts a function that ends the program into `app.state.stop`."""
    backup.restore_waiting(home)
    config = Config(home, overrides)
    store = Store(home)
    pipeline = Pipeline(store, config, allow_ai)
    shelf = Shelf(store, config, allow_ai)
    token = access_token(home)

    @asynccontextmanager
    async def lifespan(_: FastAPI):  # noqa: ANN202
        pipeline.start()
        yield
        pipeline.stop()

    app = FastAPI(
        title="JotAlong", version=__version__, lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None
    )
    app.state.pipeline = pipeline
    app.state.stop = None
    models = Models(config)
    hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    @app.middleware("http")
    async def guard(request: Request, call_next: Any) -> Any:
        if request.headers.get("host", "") not in hosts:
            return JSONResponse({"detail": "wrong host"}, 403)
        if request.url.path.startswith("/api/"):
            given = request.headers.get("authorization", "").removeprefix("Bearer ")
            if not hmac.compare_digest(given.encode(), token.encode()):
                return JSONResponse({"detail": "Open the dashboard from JotAlong to connect."}, 401)
            big = int(request.headers.get("content-length") or 0) > MAX_BODY
            if big and request.url.path != "/api/restore":
                return JSONResponse({"detail": "too large"}, 413)
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' blob:; media-src 'self' blob:; frame-ancestors 'none'; base-uri 'none';"
            " frame-src https://www.youtube-nocookie.com"  # the learning page, once the person presses play there
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        return response

    def need(lesson_id: int) -> Any:
        lesson = store.lesson(lesson_id)
        if lesson is None:
            raise HTTPException(404, "no such lesson")
        return lesson

    def capturing() -> None:
        if pipeline.paused:
            raise HTTPException(409, "paused")

    async def raw(request: Request) -> bytes:
        body = bytearray()
        async for chunk in request.stream():
            body += chunk
            if len(body) > MAX_BODY:
                raise HTTPException(413, "too large")
        return bytes(body)

    # Capture, used by the extension

    @app.post("/api/capture/lesson")
    def open_lesson(info: LessonIn) -> dict[str, Any]:
        """Say which lesson is playing. The same `key` always gives the same lesson."""
        capturing()
        values = info.model_dump()
        values["language"] = info.language or config["language"]
        return {
            "id": store.open_lesson(values),
            "capture_frames": config["capture_frames"],
            "screenshot_changes": config["screenshot_changes"],
            "screenshot_gap": config["screenshot_gap"],
            "speech_ready": pipeline.transcriber() is not None,
        }

    @app.post("/api/capture/{lesson_id}/cues")
    def add_cues(lesson_id: int, body: CuesIn) -> dict[str, int]:
        """Add captions with their times. A line that is there already is not added twice."""
        capturing()
        need(lesson_id)
        cues = [Cue(c.start, c.end, clean_text(c.text), body.source) for c in body.cues]
        store.touch(lesson_id)
        return {"added": store.add_cues(lesson_id, [c for c in cues if c.text])}

    @app.post("/api/capture/{lesson_id}/progress")
    def add_progress(lesson_id: int, body: ProgressIn) -> dict[str, bool]:
        """Say which parts were played, in seconds. This also shows that the video still goes on."""
        capturing()
        # Playback went on after a note was written. A note that is still waiting to be written must not be forgotten.
        if need(lesson_id).state not in ("watching", "queued"):
            store.set_state(lesson_id, "watching")
        store.add_watched(lesson_id, body.ranges)
        if body.ranges:
            pipeline.playing[lesson_id] = body.ranges[-1][1]
        store.touch(lesson_id)
        return {"ok": True}

    @app.post("/api/capture/{lesson_id}/frame")
    async def add_frame(
        lesson_id: int, request: Request, t: Seconds, reason: Literal["scene", "manual"] = "scene"
    ) -> dict[str, Any]:
        """Add a screenshot at the time `t`. The body is a JPEG or PNG file. A picture like the last one is not kept."""
        capturing()
        need(lesson_id)
        try:
            frame_id, result = pipeline.add_frame(lesson_id, t, await raw(request), reason)
        except ValueError as error:
            raise HTTPException(422, str(error)) from None
        return {"id": frame_id, "result": result}

    @app.post("/api/capture/{lesson_id}/audio")
    async def add_audio(
        lesson_id: int, request: Request, t: Seconds, rate: Annotated[float, Query(gt=0, le=16)] = 1.0
    ) -> dict[str, bool]:
        """Add a piece of sound that starts at `t`. The body is a WAV file (16 bits, mono), deleted once it is text."""
        capturing()
        need(lesson_id)
        try:
            pipeline.add_audio(lesson_id, t, rate, await raw(request))
        except ValueError as error:
            raise HTTPException(422, str(error)) from None
        store.touch(lesson_id)
        return {"ok": True}

    @app.post("/api/capture/{lesson_id}/mark")
    def add_mark(lesson_id: int, body: MarkIn) -> dict[str, int]:
        """Mark a moment as important, or add a note of your own to it."""
        need(lesson_id)
        return {"id": store.add_mark(lesson_id, body.t, body.kind, body.text.strip())}

    @app.post("/api/capture/{lesson_id}/finish")
    def finish(lesson_id: int) -> dict[str, bool]:
        """The video has ended, so its note can be written."""
        if need(lesson_id).state == "watching":
            pipeline.finish(lesson_id)
        return {"ok": True}

    def exported(work: Any) -> dict[str, Any]:
        try:
            return vars(work())
        except ExportError as error:
            raise HTTPException(409, str(error)) from None
        except OSError as error:
            raise HTTPException(409, error.strerror or "the file could not be saved") from None

    # Dashboard

    @app.get("/api/status")
    def status() -> dict[str, Any]:
        """What JotAlong is doing now, and what is installed."""
        waiting = review.due(store)["due"]
        return {"version": __version__, "edition": edition, "review": waiting, **pipeline.status()}

    @app.get("/api/report")
    def report() -> PlainTextResponse:
        """A text for a report of a problem. It holds nothing from lessons."""
        return PlainTextResponse(pipeline.report(edition))

    @app.post("/api/pause")
    def pause(paused: Annotated[bool, Body(embed=True)]) -> dict[str, bool]:
        """Stop or go on taking notes, for all videos."""
        pipeline.paused = paused
        return {"paused": paused}

    @app.get("/api/settings")
    def settings() -> dict[str, Any]:
        """All settings. Keys and passwords are hidden."""
        return {
            "values": config.public(),
            "notes_dir": str(config.notes_dir),
            "vaults": find_vaults(),
            "data_dir": str(home),
        }

    @app.put("/api/settings")
    def change_settings(changes: dict[str, Any]) -> dict[str, Any]:
        """Change the settings that are sent, and leave the others."""
        try:
            config.update(changes)
        except ValueError as error:
            raise HTTPException(422, str(error)) from None
        return settings()

    @app.post("/api/backup")
    def make_backup() -> dict[str, str]:
        """Save a backup into the data folder."""
        try:
            return {"file": str(backup.create(home))}
        except OSError as error:
            raise HTTPException(409, error.strerror or "the backup could not be saved") from None

    @app.post("/api/restore")
    async def restore(request: Request) -> dict[str, bool]:
        """Take a backup. It replaces what is here when JotAlong starts the next time."""
        with tempfile.NamedTemporaryFile(dir=home, suffix=".zip", delete=False) as upload:
            async for chunk in request.stream():
                upload.write(chunk)
        try:
            await run_in_threadpool(backup.accept, home, Path(upload.name))
        except backup.BackupError as error:
            raise HTTPException(422, str(error)) from None
        finally:
            Path(upload.name).unlink(missing_ok=True)
        return {"ok": True}

    # This installation

    @app.get("/api/plugins")
    def all_plugins() -> list[dict[str, Any]]:
        """Everything that is installed as a plugin, the built-in parts included, with the settings it adds."""
        return [p for p in plugins.overview(config.all()) if allow_ai or p["package"] != "jotalong-ai"]

    @app.put("/api/plugins/{group}/{name}")
    def change_plugin(group: str, name: str, changes: dict[str, Any]) -> dict[str, bool]:
        """Change the settings that a plugin added, by their keys."""
        if group not in plugins.GROUPS or name not in plugins.load(group):
            raise HTTPException(404, "There is no such plugin.")
        try:
            config.update_plugin(group, name, changes)
        except ValueError as error:
            raise HTTPException(422, str(error)) from None
        return {"ok": True}

    def managed(work: Any) -> Any:
        if not allow_ai:
            raise HTTPException(404, "This is JotAlong without AI.")
        try:
            return work()
        except NoteError as error:
            raise HTTPException(409, str(error)) from None

    @app.get("/api/models")
    def models_here() -> dict[str, Any]:
        """The AI models on this computer, which ones JotAlong suggests, and how a download is going."""
        return managed(models.overview)

    @app.post("/api/models")
    def download_model(name: Annotated[str, Body(embed=True, max_length=200)]) -> dict[str, bool]:
        """Let Ollama download a model. It can be several gigabytes, so this only follows a click."""
        managed(lambda: models.download(name))
        return {"ok": True}

    @app.post("/api/models/stop")
    def stop_download() -> dict[str, bool]:
        """Stop the download. Ollama keeps what it has, and goes on from there next time."""
        managed(models.stop)
        return {"ok": True}

    @app.delete("/api/models/{name:path}")
    def remove_model(name: str) -> dict[str, bool]:
        """Delete a model from this computer. Other programs that use Ollama lose it too."""
        managed(lambda: models.remove(name))
        return {"ok": True}

    @app.get("/api/health")
    def data_health() -> dict[str, Any]:
        """Problems in the stored data, and how long the work takes on this computer."""
        return {"problems": health.check(store), "speed": health.speed(store)}

    @app.post("/api/health/repair")
    def repair_data() -> dict[str, int]:
        """Put right what can be put right without deleting anything."""
        return {"repaired": health.repair(store)}

    @app.get("/api/startup")
    def startup_state() -> dict[str, Any]:
        """Whether there is a shortcut, whether JotAlong starts with the computer, and whether `stop` works."""
        return {
            "possible": startup is not None,
            "stop": app.state.stop is not None,
            **(startup.state() if startup else {}),
        }

    @app.put("/api/startup/{what}")
    def change_startup(what: Literal["menu", "login"], on: Annotated[bool, Body(embed=True)]) -> dict[str, bool]:
        """Add or remove the shortcut (menu), or the start with the computer (login)."""
        if startup is None:
            raise HTTPException(409, "JotAlong was not started in a way that a shortcut can repeat.")
        try:
            startup.set(what, on)
        except OSError as error:
            raise HTTPException(409, error.strerror or "The system did not allow it.") from None
        return {"ok": True}

    @app.post("/api/stop")
    def stop_program() -> dict[str, bool]:
        """End JotAlong. Work that is not finished goes on when it is started again."""
        if app.state.stop is None:
            raise HTTPException(409, "Close the window that JotAlong was started in.")
        app.state.stop()
        return {"ok": True}

    @app.post("/api/check/{group}")
    def check(group: Literal["destination", "provider"]) -> dict[str, Any]:
        """Try the current settings, so a mistake shows up here and not after an hour of video."""
        name = config[group]
        kind = "exporters" if group == "destination" else "providers"
        if name not in plugins.load(kind):
            return {"ok": False, "message": f"{name} is not installed."}
        if group == "provider":
            ok, message = plugins.create(kind, name, config.all()).check()
            return {"ok": ok, "message": message}
        target = plugins.create(kind, name, config.all(), home)
        ok, message = target.check()
        if not ok:
            return {"ok": ok, "message": message, "instead": getattr(target, "instead", dict)()}
        newest = store.lessons()[:1]
        example = target.example(store.lesson(newest[0]["id"])) if newest and hasattr(target, "example") else ""
        return {"ok": ok, "message": message, "example": example, "missing": len(pipeline.not_saved())}

    @app.get("/api/lessons")
    def lessons() -> list[dict[str, Any]]:
        """All lessons, the newest first, without their text."""
        waiting = pipeline.waiting()
        return [{**x, "phase": pipeline.phase(x["id"], x["state"], waiting)} for x in store.lessons()]

    @app.get("/api/lessons/{lesson_id}")
    def lesson_detail(lesson_id: int) -> dict[str, Any]:
        """One lesson with its note, transcript, screenshots and marks. `note.markdown` is the text of the note."""
        lesson = need(lesson_id)
        data = store.lesson_data(lesson_id, "full")
        note = store.note(lesson_id)
        row = store.rows("SELECT state, message FROM lessons WHERE id = ?", lesson_id)[0]
        last = pipeline.playing.get(lesson_id, data.watched[-1][1] if data.watched else 0)
        waiting = pipeline.waiting()
        return {
            "lesson": {**vars(lesson), **row, "phase": pipeline.phase(lesson_id, row["state"], waiting)},
            "waiting": waiting.get(lesson_id, {"sound": 0, "pictures": 0}),
            "consent": Consent(store, config.all()).to_dict(lesson_id) if pipeline.ai_engine() else None,
            "note": {
                **{k: note[k] for k in ("markdown", "engine", "edited", "updated")},
                "look": note["data"].get("look") or {"length": "full", "timestamps": True},
                "older": _older(note["data"].get("made_with", "")),
                "questions": sum(bool(q["answer"]) for q in note["data"].get("questions", [])),
            }
            if note
            else None,
            "transcript": [{"t": c.start, "text": c.text} for c in data.cues],
            "frames": [{"id": f.id, "t": f.t, "text": f.text} for f in data.frames],
            "marks": [vars(m) for m in data.marks],
            "position": last,
            "exports": store.rows("SELECT destination, target, updated FROM exports WHERE lesson_id = ?", lesson_id),
        }

    videos: dict[str, Path] = {}  # by a secret name, because a video element cannot send the access token

    def video_of(lesson: Any) -> dict[str, str]:
        """How the learning page can play a lesson: from YouTube, from a file that was imported, or not at all."""
        if lesson.platform == "youtube" and re.fullmatch(r"youtube:[\w-]{6,20}", lesson.key):
            return {"kind": "youtube", "id": lesson.key.partition(":")[2]}
        # Only the import on the command line stores a file address. The capture API takes http and https alone.
        if lesson.url.startswith("file:"):
            path = Path(lesson.key.partition(":")[2])
            if path.suffix.lower() in PLAYABLE and path.is_file():
                name = next((n for n, p in videos.items() if p == path), None) or secrets.token_urlsafe(24)
                videos[name] = path
                return {"kind": "file", "url": f"/video/{name}"}
        return {"kind": "none"}

    @app.get("/api/lessons/{lesson_id}/study")
    def study(lesson_id: int) -> dict[str, Any]:
        """Everything of a lesson with its time, for the page that shows it all side by side."""
        lesson, stored = need(lesson_id), store.note(lesson_id)
        note = Note.from_dict(stored["data"]) if stored else Note(title=lesson.title, engine="")
        data = store.lesson_data(lesson_id, "full")
        code = sorted((*note.commands, *note.snippets), key=lambda c: c.t or 0)
        return {
            "lesson": vars(lesson),
            "video": video_of(lesson),
            "markdown": stored["markdown"] if stored else "",
            "topics": [{"title": t.title, "t": t.start} for t in note.topics],
            "transcript": [{"t": c.start, "text": c.text} for c in data.cues],
            "frames": [{"id": f.id, "t": f.t, "text": f.text} for f in data.frames],
            "code": [
                {"code": c.code, "lang": c.lang, "name": c.name, "t": c.t, "careful": warning(c.code)} for c in code
            ],
        }

    @app.get("/video/{name}", include_in_schema=False)
    def video(name: str) -> FileResponse:
        if name not in videos or not videos[name].is_file():
            raise HTTPException(404, "no such video")
        return FileResponse(videos[name])

    @app.patch("/api/lessons/{lesson_id}")
    def rename(lesson_id: int, body: RenameIn) -> dict[str, bool]:
        """Change the title, course, number or instructor of a lesson."""
        need(lesson_id)
        before = store.course_of(lesson_id)
        teacher = None if body.teacher is None else body.teacher.strip()
        store.rename_lesson(lesson_id, body.title, body.course, body.number, teacher)
        store.forget_empty_courses()
        for course in {before, store.course_of(lesson_id)}:
            pipeline.course_changed(course)
        return {"ok": True}

    @app.delete("/api/lessons/{lesson_id}")
    def delete(lesson_id: int) -> dict[str, bool]:
        """Delete a lesson with its transcript and screenshots. Notes in the notes app stay."""
        need(lesson_id)
        course = store.course_of(lesson_id)
        store.delete_lesson(lesson_id)
        pipeline.course_changed(course)
        return {"ok": True}

    @app.put("/api/lessons/{lesson_id}/note")
    def edit_note(lesson_id: int, markdown: Annotated[str, Body(embed=True, max_length=2_000_000)]) -> Any:
        """Replace the text of a note with the person's own. It is not replaced again without asking."""
        need(lesson_id)
        if not store.note(lesson_id):
            raise HTTPException(409, "this lesson has no note yet")
        store.edit_note(lesson_id, markdown)
        return {"ok": True}

    @app.post("/api/lessons/{lesson_id}/write")
    def write(lesson_id: int) -> dict[str, bool]:
        """Write the note again. This happens in the background, so ask for the lesson to see when it is done."""
        need(lesson_id)
        pipeline.request_note(lesson_id)
        return {"ok": True}

    @app.post("/api/lessons/{lesson_id}/look")
    def look(lesson_id: int, body: LookIn) -> dict[str, str]:
        """Print one note short or full, with or without times. A note that the person changed loses the changes."""
        need(lesson_id)
        try:
            return {"message": pipeline.restyle(lesson_id, body.length, body.timestamps)}
        except NoteError as error:
            raise HTTPException(409, str(error)) from None

    @app.post("/api/look")
    def look_of_all() -> dict[str, int]:
        """Give the notes that exist the length and timestamps chosen in the settings."""
        changed, kept = pipeline.restyle_all()
        return {"changed": changed, "kept": kept}

    @app.post("/api/save-missing")
    def save_missing() -> dict[str, Any]:
        """Send the notes to the notes app that are not there yet, such as those from before it was chosen."""
        saved, problem = pipeline.save_missing()
        return {"saved": saved, "problem": problem}

    @app.get("/api/lessons/{lesson_id}/draft")
    def draft(lesson_id: int) -> dict[str, str]:
        """The notes so far, while the lesson is still going on."""
        need(lesson_id)
        return {"markdown": pipeline.draft(lesson_id)}

    @app.delete("/api/lessons/{lesson_id}/marks/{mark_id}")
    def delete_mark(lesson_id: int, mark_id: int) -> dict[str, bool]:
        """Remove a mark."""
        need(lesson_id)
        store.delete_mark(lesson_id, mark_id)
        return {"ok": True}

    @app.post("/api/lessons/{lesson_id}/practice")
    def practice(lesson_id: int) -> dict[str, str]:
        """Let the AI model add a practice task to a note."""
        need(lesson_id)
        try:
            return {"message": pipeline.practice(lesson_id)}
        except NoteError as error:
            raise HTTPException(409, str(error)) from None

    @app.get("/api/lessons/{lesson_id}/lab")
    def lab_of(lesson_id: int) -> dict[str, Any]:
        """What the lesson did, as steps to repeat. `lab` is null when it showed no commands and no files."""
        lesson, note, made = need_lab(lesson_id)
        return {
            "lesson": {"id": lesson.id, "title": lesson.title, "course": lesson.course, "time_link": lesson.time_link},
            "lab": made and made.to_dict() | {"missing": [lab.missing_text(x) for x in made.missing]},
            "done": progress.ticked(store, lesson_id),
            "task": practice_text(note.practice) if note.practice else "",
            "consent": Consent(store, config.all()).to_dict(lesson_id),
        }

    def need_lab(lesson_id: int) -> tuple[Lesson, Note, lab.Lab | None]:
        lesson, stored = need(lesson_id), store.note(lesson_id)
        if not stored:
            raise HTTPException(409, "Write the note of this lesson first.")
        note = Note.from_dict(stored["data"])
        return lesson, note, lab.build_lab(lesson, note, store.notes(store.course_of(lesson_id)))

    @app.put("/api/lessons/{lesson_id}/lab/done")
    def tick_step(lesson_id: int, body: StepIn) -> dict[str, bool]:
        """Tick a step of a lab, or take the tick away. `key` is from the lab."""
        need(lesson_id)
        progress.tick(store, lesson_id, body.key, body.done)
        return {"ok": True}

    @app.get("/api/lessons/{lesson_id}/lab.zip")
    def lab_folder(lesson_id: int) -> Response:
        """The lab of a lesson as a ZIP file."""
        lesson, note, made = need_lab(lesson_id)
        if not made:
            raise HTTPException(409, "This lesson showed no commands and no files.")
        name = lab.folder_name(lesson)
        packed = lab.as_zip(lab.folder(made, lesson, note, config["timestamps"]), name)
        return Response(packed, media_type="application/zip")

    @app.post("/api/lessons/{lesson_id}/scenarios")
    def write_scenarios(lesson_id: int) -> dict[str, int]:
        """Let the AI model write scenario questions for a lesson."""
        need(lesson_id)
        try:
            return {"made": pipeline.scenarios(lesson_id)}
        except NoteError as error:
            raise HTTPException(409, str(error)) from None

    @app.get("/api/{kind}/{number}/scenarios")
    def scenario_questions(kind: Literal["lessons", "courses"], number: int) -> dict[str, Any]:
        """Scenario questions of a lesson or a course. `kind` is lessons or courses."""
        library = store.notes()
        if kind == "lessons":
            title, mine = need(number).title, [x for x in library if x[0].id == number]
        else:
            title = need_course(number)["name"]
            mine = [x for x in library if x[0].course == title]
        return {"title": title, "questions": scenarios.build(mine, library)}

    @app.post("/api/scenarios")
    def scenario_answered(body: ScenarioIn) -> dict[str, bool]:
        """Remember whether a scenario question was answered well."""
        need(body.lesson)
        progress.answered(store, body.lesson, body.key, body.right)
        return {"ok": True}

    @app.get("/api/progress")
    def how_far() -> dict[str, Any]:
        """How far each course and exam is."""
        return progress.overview(store)

    @app.post("/api/ask")
    def ask_notes(body: QuestionIn) -> dict[str, Any]:
        """The parts of all notes that are closest to a question, and an answer by the AI model when asked for.

        `best` are the parts that answer without a model. `kept` names the courses that an AI service outside this
        computer did not get to read.
        """
        found, meaning = pipeline.find(body.question, body.course)
        out: dict[str, Any] = {
            "found": ask.to_dicts(found),
            "best": ask.answer(body.question, found),
            "meaning": meaning,
        }
        out |= {"answer": "", "used": [], "problem": "", "kept": []}
        engine = pipeline.ai_engine() if body.answer and found else None
        if hasattr(engine, "answer"):
            consent = Consent(store, config.all())
            sent = [n for n, p in enumerate(found, 1) if consent.answer(p.lesson)]
            for p in (p for n, p in enumerate(found, 1) if n not in sent):
                place = {"lesson": p.lesson, "course": store.course_of(p.lesson), "name": p.course or p.title}
                if place["name"] not in [k["name"] for k in out["kept"]]:
                    out["kept"].append(place)
            try:
                if sent:
                    text, used = engine.answer(body.question, ask.as_notes([found[n - 1] for n in sent]))
                    out["answer"], out["used"] = text, [sent[n - 1] for n in used]
            except NoteError as error:  # what is wrong with the AI service
                out["problem"] = str(error)
        return out

    @app.get("/api/{kind}/{number}/questions")
    def questions(kind: Literal["lessons", "courses"], number: int) -> dict[str, Any]:
        """The questions of a lesson or a whole course that have an answer."""
        if kind == "lessons":
            lesson, note = need(number), store.note(number)
            found, title = [(lesson, Note.from_dict(note["data"]))] if note else [], lesson.title
        else:
            title, found = need_course(number)["name"], store.notes(number)
        return {
            "title": title,
            "questions": [
                {"question": q.question, "answer": q.answer, "lesson": lesson.id, "title": lesson.title}
                for lesson, note in found
                for q in note.questions
                if q.answer
            ],
        }

    @app.get("/api/review")
    def daily_review() -> dict[str, Any]:
        """The questions that are due today, over all lessons."""
        return {"title": "All lessons", **review.due(store)}

    @app.get("/api/weak")
    def weak_spots() -> list[dict[str, Any]]:
        """The questions that were missed most often."""
        return review.weak(store)

    @app.get("/api/corrections")
    def corrections() -> list[dict[str, Any]]:
        """The misheard words that are corrected everywhere."""
        return store.corrections()

    def correcting(change: Any) -> dict[str, int]:
        before = {lesson["id"]: pipeline.said(lesson["id"]) for lesson in store.lessons()}
        change()
        found = sum(a != b for n, old in before.items() for a, b in [(old, pipeline.said(n))])
        return {"found": found, **pipeline.corrected(before)}

    @app.post("/api/corrections")
    def add_correction(body: CorrectionIn) -> dict[str, int]:
        """Correct a word in all lessons. Notes that the person changed are left alone."""
        wrong, right = (" ".join(x.split()) for x in (body.wrong, body.right))
        if len(wrong) < 2 or wrong == right:
            raise HTTPException(422, "Enter what it says now, and what it should say.")
        return correcting(lambda: store.add_correction(wrong, right))

    @app.delete("/api/corrections/{number}")
    def delete_correction(number: int) -> dict[str, int]:
        """Take a correction back."""
        return correcting(lambda: store.delete_correction(number))

    @app.post("/api/review")
    def reviewed(body: AnswerIn) -> dict[str, str]:
        """Remember whether the answer to a question was known. `back` says when it returns."""
        need(body.lesson)
        return {"back": review.answer(store, body.lesson, body.question, body.known)}

    def exam_detail(exam: dict[str, Any], notes: list[Any]) -> dict[str, Any]:
        objectives = exams.parse(exam["text"])
        done = set(json.loads(exam["done"]))
        found = exams.compare(objectives, exam["name"], notes)
        return {
            "id": exam["id"],
            "name": exam["name"],
            "source": exam["source"],
            "objectives": [
                {
                    "section": o["section"],
                    "text": o["text"],
                    "done": o["text"] in done,
                    "lessons": [{"id": x.id, "title": x.title} for x in lessons[:6]],
                }
                for o, lessons in zip(objectives, found, strict=True)
            ],
        }

    def need_exam(exam_id: int) -> dict[str, Any]:
        rows = store.rows("SELECT * FROM exams WHERE id = ?", exam_id)
        if not rows:
            raise HTTPException(404, "no such exam")
        return rows[0]

    @app.get("/api/exams")
    def all_exams() -> dict[str, Any]:
        """The exams, and the ones whose objectives are built in."""
        notes = store.notes()
        out = []
        for row in store.rows("SELECT * FROM exams ORDER BY name"):
            objectives = exam_detail(row, notes)["objectives"]
            out.append(
                {
                    "id": row["id"],
                    "name": row["name"],
                    "total": len(objectives),
                    "with_notes": sum(bool(o["lessons"]) for o in objectives),
                    "done": sum(o["done"] for o in objectives),
                }
            )
        return {"exams": out, "built_in": [{"key": k, "name": v["name"]} for k, v in exams.BUILT_IN.items()]}

    @app.post("/api/exams")
    def add_exam(body: ExamIn) -> dict[str, int]:
        """Add a built-in exam, or one with its objectives as text, one on each line."""
        given = exams.BUILT_IN.get(body.built_in) or {"name": body.name.strip(), "source": "", "text": body.text}
        if not given["name"]:
            raise HTTPException(422, "Give the exam a name.")
        if not exams.parse(given["text"]):
            raise HTTPException(422, "Paste the objectives of the exam, one on each line.")
        made = store.run(
            "INSERT INTO exams (name, source, text) VALUES (?,?,?)", given["name"], given["source"], given["text"]
        )
        return {"id": made.lastrowid}

    @app.get("/api/exams/{exam_id}")
    def one_exam(exam_id: int) -> dict[str, Any]:
        """The objectives of an exam, with the lessons that cover each."""
        return exam_detail(need_exam(exam_id), store.notes())

    @app.get("/api/exams/{exam_id}/mock")
    def mock_exam(exam_id: int, count: Annotated[int, Query(ge=5, le=90)] = 20) -> dict[str, Any]:
        """Questions for a mock exam."""
        exam = need_exam(exam_id)
        return {"name": exam["name"], "questions": mock.questions(exam, store.notes(), count)}

    @app.post("/api/exams/{exam_id}/score")
    def keep_score(exam_id: int, body: ScoreIn) -> dict[str, bool]:
        """Remember the result of a mock exam."""
        need_exam(exam_id)
        if body.right > body.asked:
            raise HTTPException(422, "More right answers than questions.")
        values = (exam_id, now(), body.right, body.asked)
        store.run('INSERT INTO scores (exam_id, taken, "right", asked) VALUES (?,?,?,?)', *values)
        return {"ok": True}

    @app.put("/api/exams/{exam_id}/done")
    def tick(exam_id: int, body: DoneIn) -> dict[str, bool]:
        """Tick an objective, or take the tick away."""
        with store.together():
            done = set(json.loads(need_exam(exam_id)["done"])) - {body.objective}
            if body.done:
                done.add(body.objective)
            store.run("UPDATE exams SET done = ? WHERE id = ?", json.dumps(sorted(done)), exam_id)
        return {"ok": True}

    @app.delete("/api/exams/{exam_id}")
    def delete_exam(exam_id: int) -> dict[str, bool]:
        """Delete an exam with its scores."""
        need_exam(exam_id)
        store.run("DELETE FROM exams WHERE id = ?", exam_id)
        return {"ok": True}

    @app.post("/api/lessons/{lesson_id}/export")
    def export(lesson_id: int, destination: str = "", force: bool = False) -> dict[str, Any]:
        """Save the note of a lesson to the notes app. `status` is kept when the person changed that file."""
        need(lesson_id)
        return exported(lambda: pipeline.export(lesson_id, destination, force))

    @app.get("/api/lessons/{lesson_id}/anki")
    def anki_cards(lesson_id: int) -> PlainTextResponse:
        """Flashcards of a lesson for Anki, as text with tabs."""
        lesson, note = need(lesson_id), store.note(lesson_id)
        if not note:
            raise HTTPException(409, "this lesson has no note yet")
        cards = Note(title=lesson.title, engine=note["engine"])
        cards.flashcards = [Question(**q) for q in note["data"]["flashcards"]]
        cards.questions = [Question(**q) for q in note["data"]["questions"]]
        return PlainTextResponse(anki(cards, lesson.course or lesson.title))

    def need_course(course_id: int) -> dict[str, Any]:
        found = next((c for c in store.courses() if c["id"] == course_id), None)
        if found is None:
            raise HTTPException(404, "no such course")
        return found

    @app.get("/api/courses")
    def courses() -> list[dict[str, Any]]:
        """All courses with the number of their notes."""
        return store.courses()

    @app.get("/api/courses/{course_id}")
    def course_detail(course_id: int) -> dict[str, Any]:
        """One course with its guide."""
        course, guide = need_course(course_id), store.guide(course_id)
        keys = ("state", "message", "engine", "markdown", "edited", "updated")
        ask_first = Consent(store, config.all()).to_dict(course_id=course_id) if pipeline.ai_engine() else None
        return {**course, "consent": ask_first, "guide": {k: guide[k] for k in keys} if guide else None}

    def allowed(allow: bool, **about: int) -> dict[str, int]:
        try:
            return {"again": pipeline.allow(allow, **about)}
        except NoteError as error:
            raise HTTPException(409, str(error)) from None

    @app.put("/api/courses/{course_id}/consent")
    def allow_course(course_id: int, allow: Annotated[bool, Body(embed=True)]) -> dict[str, int]:
        """May this course be sent to the AI service outside this computer?"""
        need_course(course_id)
        return allowed(allow, course_id=course_id)

    @app.put("/api/lessons/{lesson_id}/consent")
    def allow_lesson(lesson_id: int, allow: Annotated[bool, Body(embed=True)]) -> dict[str, int]:
        """May the course of this lesson be sent to an outside AI service? Without a course, only the lesson."""
        need(lesson_id)
        return allowed(allow, lesson_id=lesson_id)

    @app.post("/api/courses/{course_id}/guide")
    def write_guide(course_id: int) -> dict[str, bool]:
        """Write the guide of a course again, in the background."""
        if not need_course(course_id)["notes"]:
            raise HTTPException(409, "No lesson of this course has a note yet.")
        pipeline.request_guide(course_id)
        return {"ok": True}

    @app.put("/api/courses/{course_id}/guide")
    def edit_guide(course_id: int, markdown: Annotated[str, Body(embed=True, max_length=5_000_000)]) -> dict[str, bool]:
        """Replace the text of a guide with the person's own."""
        need_course(course_id)
        if not store.guide(course_id):
            raise HTTPException(409, "this course has no guide yet")
        store.edit_guide(course_id, markdown)
        return {"ok": True}

    @app.post("/api/courses/{course_id}/export")
    def export_guide(course_id: int, destination: str = "", force: bool = False) -> dict[str, Any]:
        """Save the guide of a course to the notes app."""
        need_course(course_id)
        return exported(lambda: pipeline.export_guide(course_id, destination, force))

    # Documents

    def on_shelf(work: Any) -> Any:
        try:
            return work()
        except DocumentError as error:
            missing = str(error).startswith("There is no such")
            raise HTTPException(404 if missing else 409, str(error)) from None

    @app.get("/api/documents")
    def documents() -> dict[str, Any]:
        """The documents that exist, and the kinds and file formats that this installation knows."""
        formats = []
        for name in plugins.load("formats"):
            one = plugins.create("formats", name, config.all())
            ok, message = one.available()
            formats.append({"name": name, "label": one.label, "ready": ok, "message": message})
        return {
            "documents": shelf.all(),
            "kinds": [
                {"name": n, "label": k.label, "description": k.description} for n, k in sorted(shelf.kinds().items())
            ],
            "formats": formats,
        }

    @app.post("/api/documents")
    def make_document(body: DocumentIn) -> dict[str, int]:
        """Write a document from the notes of a course. One that exists already is only looked up."""
        need_course(body.course)
        return {"id": on_shelf(lambda: shelf.make(body.course, body.kind))}

    @app.get("/api/documents/{document_id}")
    def one_document(document_id: int) -> dict[str, Any]:
        """All chapters. `state` is fresh, changed (the notes say something else by now) or gone."""
        return on_shelf(lambda: shelf.view(document_id))

    @app.post("/api/documents/{document_id}/update")
    def update_document(document_id: int, timestamps: bool | None = None) -> dict[str, int]:
        """Renew the chapters whose notes changed, and add new ones. Chapters that the person changed stay."""
        return on_shelf(lambda: shelf.catch_up(document_id, timestamps))

    @app.delete("/api/documents/{document_id}")
    def delete_document(document_id: int) -> dict[str, bool]:
        """Delete a document with all its chapters and their earlier versions. Files that were saved stay."""
        on_shelf(lambda: shelf.delete(document_id))
        return {"ok": True}

    @app.put("/api/chapters/{chapter_id}")
    def edit_chapter(chapter_id: int, markdown: Annotated[str, Body(embed=True, max_length=2_000_000)]) -> Any:
        """Replace the text of a chapter with the person's own. The text of before is kept as an earlier version."""
        on_shelf(lambda: shelf.edit(chapter_id, markdown))
        return {"ok": True}

    @app.post("/api/chapters/{chapter_id}/renew")
    def renew_chapter(chapter_id: int, replace: bool = False) -> dict[str, bool]:
        """Write one chapter again from the notes. `replace` allows it for a chapter that the person changed."""
        on_shelf(lambda: shelf.renew(chapter_id, replace))
        return {"ok": True}

    @app.delete("/api/chapters/{chapter_id}")
    def remove_chapter(chapter_id: int) -> dict[str, bool]:
        """Take a chapter out of its document."""
        on_shelf(lambda: shelf.remove(chapter_id))
        return {"ok": True}

    @app.get("/api/chapters/{chapter_id}/versions")
    def chapter_versions(chapter_id: int) -> list[dict[str, Any]]:
        """Earlier texts of a chapter, the newest first."""
        return on_shelf(lambda: shelf.versions(chapter_id))

    @app.post("/api/chapters/{chapter_id}/versions/{version_id}")
    def use_version(chapter_id: int, version_id: int) -> dict[str, bool]:
        """Go back to an earlier text of a chapter. The text of now is kept as an earlier version."""
        on_shelf(lambda: shelf.go_back(chapter_id, version_id))
        return {"ok": True}

    @app.post("/api/documents/{document_id}/export")
    def export_document(document_id: int, destination: str = "", force: bool = False) -> dict[str, Any]:
        """Save a document to the notes app. This never happens by itself."""
        return exported(lambda: pipeline.export_document(document_id, destination, force))

    def as_file(finished: Any, wanted: str) -> Response:
        if wanted not in plugins.load("formats"):
            raise HTTPException(404, "There is no such file format.")
        writer = plugins.create("formats", wanted, config.all())
        with tempfile.TemporaryDirectory() as folder:
            name = f"{safe_name(finished.title)}{writer.suffix}"
            file = Path(folder) / f"document{writer.suffix}"
            try:
                writer.write(finished, file)
            except ExportError as error:
                raise HTTPException(409, str(error)) from None
            made = file.read_bytes()
        head = {"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"}
        return Response(made, media_type="application/octet-stream", headers=head)

    @app.get("/api/documents/{document_id}/file/{wanted}")
    def document_file(document_id: int, wanted: str) -> Response:
        """The document as a file: html, pdf, markdown, zip, or a format that a plugin added."""
        return as_file(on_shelf(lambda: shelf.finished(document_id)), wanted)

    @app.get("/api/lessons/{lesson_id}/file/{wanted}")
    def lesson_file(lesson_id: int, wanted: str) -> Response:
        """The note of a lesson as a file: html, pdf, markdown, zip, or a format that a plugin added."""
        need(lesson_id)
        return as_file(on_shelf(lambda: shelf.lesson(lesson_id)), wanted)

    @app.get("/api/library")
    def library() -> dict[str, Any]:
        """Every concept, command and file from every lesson, each with the places it comes from."""
        return build_library(store.notes())

    @app.get("/api/knowledge")
    def knowledge() -> dict[str, Any]:
        """The terms of all courses, who explained them, and what each one rests on."""
        return build_knowledge(store.notes())

    @app.get("/api/frames/{frame_id}")
    def frame(frame_id: int) -> FileResponse:
        """A screenshot, as JPEG."""
        try:
            file = store.media / store.frame(frame_id)[1]
        except KeyError:
            raise HTTPException(404, "no such screenshot") from None
        if not file.is_file():
            raise HTTPException(404, "no such screenshot")
        return FileResponse(file, media_type="image/jpeg")

    @app.delete("/api/frames/{frame_id}")
    def delete_frame(frame_id: int) -> dict[str, str]:
        """Delete a screenshot and take it out of its note."""
        try:
            return {"message": pipeline.delete_frame(frame_id)}
        except KeyError:
            raise HTTPException(404, "no such screenshot") from None
        except NoteError as error:
            raise HTTPException(409, str(error)) from None

    @app.get("/api/search")
    def search(q: Annotated[str, Query(max_length=200)]) -> list[dict[str, Any]]:
        """Find words in notes, transcripts, code and the text of screenshots."""
        return store.find(q)

    @app.get("/api/openapi.json", include_in_schema=False)
    def described() -> dict[str, Any]:
        """This list of calls as an OpenAPI description."""
        return app.openapi()

    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
    return app
