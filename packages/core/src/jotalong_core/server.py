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

from fastapi import Body, FastAPI, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__, ask, backup, exams, lab, mock, progress, review, scenarios
from .config import Config, access_token
from .consent import Consent
from .course import build_library
from .exporters.base import ExportError
from .exporters.obsidian import find_vaults
from .knowledge import build_knowledge
from .models import Cue, Lesson, Note, Question
from .pipeline import NoteError, Pipeline
from .render import anki, practice_text
from .risk import warning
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


class LookIn(BaseModel):
    length: Literal["short", "full"]
    timestamps: bool


def _older(made_with: str) -> bool:
    """Was this note made by rules that have become better since? The last number of a version is for repairs."""
    return made_with.split(".")[:2] != __version__.split(".")[:2]


def create_app(
    home: Path, edition: str, port: int, overrides: dict[str, Any] | None = None, allow_ai: bool = True
) -> FastAPI:
    backup.restore_waiting(home)
    config = Config(home, overrides)
    store = Store(home)
    pipeline = Pipeline(store, config, allow_ai)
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
        capturing()
        need(lesson_id)
        cues = [Cue(c.start, c.end, clean_text(c.text), body.source) for c in body.cues]
        store.touch(lesson_id)
        return {"added": store.add_cues(lesson_id, [c for c in cues if c.text])}

    @app.post("/api/capture/{lesson_id}/progress")
    def add_progress(lesson_id: int, body: ProgressIn) -> dict[str, bool]:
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
        need(lesson_id)
        return {"id": store.add_mark(lesson_id, body.t, body.kind, body.text.strip())}

    @app.post("/api/capture/{lesson_id}/finish")
    def finish(lesson_id: int) -> dict[str, bool]:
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
        waiting = review.due(store)["due"]
        return {"version": __version__, "edition": edition, "review": waiting, **pipeline.status()}

    @app.get("/api/report")
    def report() -> PlainTextResponse:
        return PlainTextResponse(pipeline.report(edition))

    @app.post("/api/pause")
    def pause(paused: Annotated[bool, Body(embed=True)]) -> dict[str, bool]:
        pipeline.paused = paused
        return {"paused": paused}

    @app.get("/api/settings")
    def settings() -> dict[str, Any]:
        return {
            "values": config.public(),
            "notes_dir": str(config.notes_dir),
            "vaults": find_vaults(),
            "data_dir": str(home),
        }

    @app.put("/api/settings")
    def change_settings(changes: dict[str, Any]) -> dict[str, Any]:
        try:
            config.update(changes)
        except ValueError as error:
            raise HTTPException(422, str(error)) from None
        return settings()

    @app.post("/api/backup")
    def make_backup() -> dict[str, str]:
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

    @app.post("/api/check/{group}")
    def check(group: Literal["destination", "provider"]) -> dict[str, Any]:
        """Try the current settings, so a mistake shows up here and not after an hour of video."""
        from . import plugins

        name = config[group]
        cls = plugins.load("exporters" if group == "destination" else "providers").get(name)
        if cls is None:
            return {"ok": False, "message": f"{name} is not installed."}
        if group == "provider":
            ok, message = cls(config.all()).check()
            return {"ok": ok, "message": message}
        target = cls(config.all(), home)
        ok, message = target.check()
        if not ok:
            return {"ok": ok, "message": message, "instead": getattr(target, "instead", dict)()}
        newest = store.lessons()[:1]
        example = target.example(store.lesson(newest[0]["id"])) if newest and hasattr(target, "example") else ""
        return {"ok": ok, "message": message, "example": example, "missing": len(pipeline.not_saved())}

    @app.get("/api/lessons")
    def lessons() -> list[dict[str, Any]]:
        waiting = pipeline.waiting()
        return [{**x, "phase": pipeline.phase(x["id"], x["state"], waiting)} for x in store.lessons()]

    @app.get("/api/lessons/{lesson_id}")
    def lesson_detail(lesson_id: int) -> dict[str, Any]:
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

    @app.get("/video/{name}")
    def video(name: str) -> FileResponse:
        if name not in videos or not videos[name].is_file():
            raise HTTPException(404, "no such video")
        return FileResponse(videos[name])

    @app.patch("/api/lessons/{lesson_id}")
    def rename(lesson_id: int, body: RenameIn) -> dict[str, bool]:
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
        need(lesson_id)
        course = store.course_of(lesson_id)
        store.delete_lesson(lesson_id)
        pipeline.course_changed(course)
        return {"ok": True}

    @app.put("/api/lessons/{lesson_id}/note")
    def edit_note(lesson_id: int, markdown: Annotated[str, Body(embed=True, max_length=2_000_000)]) -> Any:
        need(lesson_id)
        if not store.note(lesson_id):
            raise HTTPException(409, "this lesson has no note yet")
        store.edit_note(lesson_id, markdown)
        return {"ok": True}

    @app.post("/api/lessons/{lesson_id}/write")
    def write(lesson_id: int) -> dict[str, bool]:
        need(lesson_id)
        pipeline.request_note(lesson_id)
        return {"ok": True}

    @app.post("/api/lessons/{lesson_id}/look")
    def look(lesson_id: int, body: LookIn) -> dict[str, str]:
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
        need(lesson_id)
        store.delete_mark(lesson_id, mark_id)
        return {"ok": True}

    @app.post("/api/lessons/{lesson_id}/practice")
    def practice(lesson_id: int) -> dict[str, str]:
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
        need(lesson_id)
        progress.tick(store, lesson_id, body.key, body.done)
        return {"ok": True}

    @app.get("/api/lessons/{lesson_id}/lab.zip")
    def lab_folder(lesson_id: int) -> Response:
        lesson, note, made = need_lab(lesson_id)
        if not made:
            raise HTTPException(409, "This lesson showed no commands and no files.")
        name = lab.folder_name(lesson)
        packed = lab.as_zip(lab.folder(made, lesson, note, config["timestamps"]), name)
        return Response(packed, media_type="application/zip")

    @app.post("/api/lessons/{lesson_id}/scenarios")
    def write_scenarios(lesson_id: int) -> dict[str, int]:
        need(lesson_id)
        try:
            return {"made": pipeline.scenarios(lesson_id)}
        except NoteError as error:
            raise HTTPException(409, str(error)) from None

    @app.get("/api/{kind}/{number}/scenarios")
    def scenario_questions(kind: Literal["lessons", "courses"], number: int) -> dict[str, Any]:
        library = store.notes()
        if kind == "lessons":
            title, mine = need(number).title, [x for x in library if x[0].id == number]
        else:
            title = need_course(number)["name"]
            mine = [x for x in library if x[0].course == title]
        return {"title": title, "questions": scenarios.build(mine, library)}

    @app.post("/api/scenarios")
    def scenario_answered(body: ScenarioIn) -> dict[str, bool]:
        need(body.lesson)
        progress.answered(store, body.lesson, body.key, body.right)
        return {"ok": True}

    @app.get("/api/progress")
    def how_far() -> dict[str, Any]:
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
        return review.weak(store)

    @app.get("/api/corrections")
    def corrections() -> list[dict[str, Any]]:
        return store.corrections()

    def correcting(change: Any) -> dict[str, int]:
        before = {lesson["id"]: pipeline.said(lesson["id"]) for lesson in store.lessons()}
        change()
        found = sum(a != b for n, old in before.items() for a, b in [(old, pipeline.said(n))])
        return {"found": found, **pipeline.corrected(before)}

    @app.post("/api/corrections")
    def add_correction(body: CorrectionIn) -> dict[str, int]:
        wrong, right = (" ".join(x.split()) for x in (body.wrong, body.right))
        if len(wrong) < 2 or wrong == right:
            raise HTTPException(422, "Enter what it says now, and what it should say.")
        return correcting(lambda: store.add_correction(wrong, right))

    @app.delete("/api/corrections/{number}")
    def delete_correction(number: int) -> dict[str, int]:
        return correcting(lambda: store.delete_correction(number))

    @app.post("/api/review")
    def reviewed(body: AnswerIn) -> dict[str, str]:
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
        return exam_detail(need_exam(exam_id), store.notes())

    @app.get("/api/exams/{exam_id}/mock")
    def mock_exam(exam_id: int, count: Annotated[int, Query(ge=5, le=90)] = 20) -> dict[str, Any]:
        exam = need_exam(exam_id)
        return {"name": exam["name"], "questions": mock.questions(exam, store.notes(), count)}

    @app.post("/api/exams/{exam_id}/score")
    def keep_score(exam_id: int, body: ScoreIn) -> dict[str, bool]:
        need_exam(exam_id)
        if body.right > body.asked:
            raise HTTPException(422, "More right answers than questions.")
        values = (exam_id, now(), body.right, body.asked)
        store.run('INSERT INTO scores (exam_id, taken, "right", asked) VALUES (?,?,?,?)', *values)
        return {"ok": True}

    @app.put("/api/exams/{exam_id}/done")
    def tick(exam_id: int, body: DoneIn) -> dict[str, bool]:
        with store.together():
            done = set(json.loads(need_exam(exam_id)["done"])) - {body.objective}
            if body.done:
                done.add(body.objective)
            store.run("UPDATE exams SET done = ? WHERE id = ?", json.dumps(sorted(done)), exam_id)
        return {"ok": True}

    @app.delete("/api/exams/{exam_id}")
    def delete_exam(exam_id: int) -> dict[str, bool]:
        need_exam(exam_id)
        store.run("DELETE FROM exams WHERE id = ?", exam_id)
        return {"ok": True}

    @app.post("/api/lessons/{lesson_id}/export")
    def export(lesson_id: int, destination: str = "", force: bool = False) -> dict[str, Any]:
        need(lesson_id)
        return exported(lambda: pipeline.export(lesson_id, destination, force))

    @app.get("/api/lessons/{lesson_id}/anki")
    def anki_cards(lesson_id: int) -> PlainTextResponse:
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
        return store.courses()

    @app.get("/api/courses/{course_id}")
    def course_detail(course_id: int) -> dict[str, Any]:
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
        """The same for the course of a lesson, or for the lesson alone when it is in no course."""
        need(lesson_id)
        return allowed(allow, lesson_id=lesson_id)

    @app.post("/api/courses/{course_id}/guide")
    def write_guide(course_id: int) -> dict[str, bool]:
        if not need_course(course_id)["notes"]:
            raise HTTPException(409, "No lesson of this course has a note yet.")
        pipeline.request_guide(course_id)
        return {"ok": True}

    @app.put("/api/courses/{course_id}/guide")
    def edit_guide(course_id: int, markdown: Annotated[str, Body(embed=True, max_length=5_000_000)]) -> dict[str, bool]:
        need_course(course_id)
        if not store.guide(course_id):
            raise HTTPException(409, "this course has no guide yet")
        store.edit_guide(course_id, markdown)
        return {"ok": True}

    @app.post("/api/courses/{course_id}/export")
    def export_guide(course_id: int, destination: str = "", force: bool = False) -> dict[str, Any]:
        need_course(course_id)
        return exported(lambda: pipeline.export_guide(course_id, destination, force))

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
        try:
            file = store.media / store.frame(frame_id)[1]
        except KeyError:
            raise HTTPException(404, "no such screenshot") from None
        if not file.is_file():
            raise HTTPException(404, "no such screenshot")
        return FileResponse(file, media_type="image/jpeg")

    @app.delete("/api/frames/{frame_id}")
    def delete_frame(frame_id: int) -> dict[str, str]:
        try:
            return {"message": pipeline.delete_frame(frame_id)}
        except KeyError:
            raise HTTPException(404, "no such screenshot") from None
        except NoteError as error:
            raise HTTPException(409, str(error)) from None

    @app.get("/api/search")
    def search(q: Annotated[str, Query(max_length=200)]) -> list[dict[str, Any]]:
        return store.find(q)

    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
    return app
