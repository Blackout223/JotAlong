"""Local web server: the capture API used by the extension, and the dashboard.

It listens on 127.0.0.1 only. Any website can send requests to that address, so every API call needs
the access token, and the Host header is checked to stop DNS rebinding.
"""

from __future__ import annotations

import hmac
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import Body, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__
from .config import Config, access_token
from .course import build_library
from .exporters.base import ExportError
from .exporters.obsidian import find_vaults
from .models import Cue, Note, Question
from .pipeline import NoteError, Pipeline
from .render import anki
from .storage import Store
from .timeline import clean_text

WEB = Path(__file__).parent / "web"
MAX_BODY = 12 * 1024 * 1024
Seconds = Annotated[float, Field(ge=0, le=7 * 86400, allow_inf_nan=False)]


class LessonIn(BaseModel):
    key: str = Field(min_length=1, max_length=600)
    url: str = Field(max_length=3000, pattern=r"^https?://")
    title: str = Field(min_length=1, max_length=400)
    course: str = Field("", max_length=300)
    number: int | None = Field(None, ge=0, le=9999)
    platform: str = Field("generic", max_length=40)
    duration: Seconds | None = None
    language: str = Field("", max_length=20)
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


class LookIn(BaseModel):
    length: Literal["short", "full"]
    timestamps: bool


def create_app(
    home: Path, edition: str, port: int, overrides: dict[str, Any] | None = None, allow_ai: bool = True
) -> FastAPI:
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
            if int(request.headers.get("content-length") or 0) > MAX_BODY:
                return JSONResponse({"detail": "too large"}, 413)
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' blob:; frame-ancestors 'none'; base-uri 'none'"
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
    def progress(lesson_id: int, body: ProgressIn) -> dict[str, bool]:
        capturing()
        # Playback went on after a note was written. A note that is still waiting to be written must not be forgotten.
        if need(lesson_id).state not in ("watching", "queued"):
            store.set_state(lesson_id, "watching")
        store.add_watched(lesson_id, body.ranges)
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
        return {"version": __version__, "edition": edition, **pipeline.status()}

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

    @app.post("/api/check/{group}")
    def check(group: Literal["destination", "provider"]) -> dict[str, Any]:
        """Try the current settings, so a mistake shows up here and not after an hour of video."""
        from . import plugins

        name = config[group]
        cls = plugins.load("exporters" if group == "destination" else "providers").get(name)
        if cls is None:
            return {"ok": False, "message": f"{name} is not installed."}
        target = cls(config.all(), home) if group == "destination" else cls(config.all())
        ok, message = target.check()
        return {"ok": ok, "message": message}

    @app.get("/api/lessons")
    def lessons() -> list[dict[str, Any]]:
        return store.lessons()

    @app.get("/api/lessons/{lesson_id}")
    def lesson_detail(lesson_id: int) -> dict[str, Any]:
        lesson = need(lesson_id)
        data = store.lesson_data(lesson_id, "full")
        note = store.note(lesson_id)
        row = store.rows("SELECT state, message FROM lessons WHERE id = ?", lesson_id)[0]
        last = data.watched[-1][1] if data.watched else 0
        return {
            "lesson": {**vars(lesson), **row},
            "note": {
                **{k: note[k] for k in ("markdown", "engine", "edited", "updated")},
                "look": note["data"].get("look") or {"length": "full", "timestamps": True},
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

    @app.patch("/api/lessons/{lesson_id}")
    def rename(lesson_id: int, body: RenameIn) -> dict[str, bool]:
        need(lesson_id)
        before = store.course_of(lesson_id)
        store.rename_lesson(lesson_id, body.title, body.course, body.number)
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
        return {**course, "guide": {k: guide[k] for k in keys} if guide else None}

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

    @app.get("/api/frames/{frame_id}")
    def frame(frame_id: int) -> FileResponse:
        rows = store.rows("SELECT path FROM frames WHERE id = ?", frame_id)
        if not rows or not (store.media / rows[0]["path"]).is_file():
            raise HTTPException(404, "no such screenshot")
        return FileResponse(store.media / rows[0]["path"], media_type="image/jpeg")

    @app.get("/api/search")
    def search(q: Annotated[str, Query(max_length=200)]) -> list[dict[str, Any]]:
        return store.find(q)

    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
    return app
