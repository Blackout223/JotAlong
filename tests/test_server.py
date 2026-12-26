import io
import json
import re
import time
import wave

import pytest
from fastapi.testclient import TestClient
from jotalong_core.server import create_app
from PIL import Image, ImageDraw

LESSON = {"key": "x:1", "url": "https://learn.test/1", "title": "Pods", "course": "K8s", "number": 1, "duration": 60}
TALK = [
    "In this lesson we're going to look at Pods and why Kubernetes needs them.",
    "A Pod is the smallest unit you can deploy in Kubernetes.",
    "You should never create Pods directly in production.",
    "For example, imagine a web shop whose checkout Pod crashes at night.",
    "Containers in one Pod share the same network address.",
]


@pytest.fixture
def client(tmp_path):
    (tmp_path / "settings.json").write_text(json.dumps({"notes_dir": str(tmp_path / "notes"), "speech": "off"}))
    app = create_app(tmp_path, "Test edition", 47600)
    with TestClient(app, base_url="http://127.0.0.1:47600") as c:
        c.headers["Authorization"] = f"Bearer {(tmp_path / 'token').read_text('utf-8')}"
        c.pipeline = app.state.pipeline
        yield c


def cues(lines=TALK, start=0):
    return {
        "source": "track",
        "cues": [{"start": start + i * 6, "end": start + i * 6 + 5, "text": t} for i, t in enumerate(lines)],
    }


def picture(color="navy", text="slide") -> bytes:
    image = Image.new("RGB", (640, 360), color)
    ImageDraw.Draw(image).rectangle((40, 40, 300, 60 + len(text) * 9), fill="white")
    buffer = io.BytesIO()
    image.save(buffer, "JPEG")
    return buffer.getvalue()


def until(client, lesson, *states):
    for _ in range(100):
        state = client.get(f"/api/lessons/{lesson}").json()["lesson"]["state"]
        if state in states:
            return state
        time.sleep(0.05)
    raise AssertionError(f"stuck in {state}")


def test_nothing_works_without_the_token(client):
    del client.headers["Authorization"]
    for method, path in [
        ("GET", "status"),
        ("GET", "settings"),
        ("GET", "lessons"),
        ("POST", "capture/lesson"),
        ("GET", "frames/1"),
    ]:
        assert client.request(method, f"/api/{path}").status_code == 401, path
    client.headers["Authorization"] = "Bearer wrong"
    assert client.get("/api/lessons").status_code == 401


def test_other_host_names_are_refused(client):
    """DNS rebinding: a hostile site points its own name at 127.0.0.1."""
    assert client.get("/api/status", headers={"Host": "evil.example:47600"}).status_code == 403
    assert client.get("/", headers={"Host": "evil.example"}).status_code == 403


def test_websites_get_no_cross_origin_permission(client):
    answer = client.options(
        "/api/lessons", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"}
    )
    assert "access-control-allow-origin" not in answer.headers


def test_a_lesson_from_start_to_finish(client):
    lesson = client.post("/api/capture/lesson", json=LESSON).json()["id"]
    assert client.post("/api/capture/lesson", json=LESSON).json()["id"] == lesson
    assert client.post(f"/api/capture/{lesson}/cues", json=cues()).json() == {"added": 5}
    assert client.post(f"/api/capture/{lesson}/cues", json=cues()).json() == {"added": 0}
    client.post(f"/api/capture/{lesson}/progress", json={"ranges": [[0, 30]]})
    client.post(f"/api/capture/{lesson}/mark", json={"t": 14, "kind": "important"})
    client.post(f"/api/capture/{lesson}/mark", json={"t": 20, "kind": "note", "text": "Ask Sam <b>why</b>"})
    client.post(f"/api/capture/{lesson}/finish")
    assert until(client, lesson, "done", "failed") == "done"
    note = client.get(f"/api/lessons/{lesson}").json()["note"]["markdown"]
    assert "A **Pod** is the smallest unit" in note
    assert "**Marked important:** A Pod is the smallest unit you can deploy in Kubernetes. You should never" in note
    assert "**Your note:** Ask Sam \\<b>why\\</b>" in note
    assert "you watched 50%" in note
    assert client.get("/api/search", params={"q": "checkout cra"}).json()[0]["lesson_id"] == lesson
    assert client.get("/api/search", params={"q": '" OR * ('}).status_code == 200


def test_edits_survive_watching_again(client):
    lesson = client.post("/api/capture/lesson", json=LESSON).json()["id"]
    client.post(f"/api/capture/{lesson}/cues", json=cues())
    client.post(f"/api/capture/{lesson}/finish")
    until(client, lesson, "done")
    client.put(f"/api/lessons/{lesson}/note", json={"markdown": "# My version"})
    client.patch(f"/api/lessons/{lesson}", json={"title": "My title", "course": "Mine", "number": None})
    client.post("/api/capture/lesson", json=LESSON)
    client.post(f"/api/capture/{lesson}/finish")
    detail = client.get(f"/api/lessons/{lesson}").json()
    assert detail["note"]["markdown"] == "# My version" and detail["note"]["edited"]
    assert (detail["lesson"]["title"], detail["lesson"]["course"]) == ("My title", "Mine")


def test_screenshots(client):
    lesson = client.post("/api/capture/lesson", json=LESSON).json()["id"]
    url = f"/api/capture/{lesson}/frame"
    send = lambda data, **q: client.post(url, params={"t": 5, **q}, content=data)  # noqa: E731
    assert send(picture()).json()["result"] == "saved"
    assert send(picture(), t=9).json()["result"] == "duplicate"
    assert send(picture(), t=9, reason="manual").json()["result"] == "saved"
    assert send(picture("black", "")[:0] or b"nonsense").status_code == 422
    buffer = io.BytesIO()
    Image.new("RGB", (640, 360)).save(buffer, "JPEG")
    assert send(buffer.getvalue()).json()["result"] == "blank"
    assert client.get("/api/frames/1").headers["content-type"] == "image/jpeg"


def test_pausing_stores_nothing(client):
    lesson = client.post("/api/capture/lesson", json=LESSON).json()["id"]
    client.post("/api/pause", json={"paused": True})
    assert client.post(f"/api/capture/{lesson}/cues", json=cues()).status_code == 409
    assert client.post("/api/capture/lesson", json={**LESSON, "key": "x:2"}).status_code == 409
    client.post("/api/pause", json={"paused": False})
    assert client.get(f"/api/lessons/{lesson}").json()["transcript"] == []


def test_deleting_removes_everything(client, tmp_path):
    lesson = client.post("/api/capture/lesson", json=LESSON).json()["id"]
    client.post(f"/api/capture/{lesson}/cues", json=cues())
    client.post(f"/api/capture/{lesson}/frame", params={"t": 1}, content=picture())
    client.post(f"/api/capture/{lesson}/finish")
    until(client, lesson, "done")
    client.delete(f"/api/lessons/{lesson}")
    store = client.pipeline.store
    tables = [
        "lessons",
        "courses",
        "cues",
        "watched",
        "frames",
        "marks",
        "audio",
        "notes",
        "course_memory",
        "exports",
        "search",
    ]
    assert {t: store.rows(f"SELECT COUNT(*) AS n FROM {t}")[0]["n"] for t in tables} == dict.fromkeys(tables, 0)
    assert not (tmp_path / "media" / str(lesson)).exists()


def test_too_little_to_write_about(client):
    lesson = client.post("/api/capture/lesson", json=LESSON).json()["id"]
    client.post(f"/api/capture/{lesson}/finish")
    assert until(client, lesson, "done", "failed") == "failed"
    assert "Turn on captions" in client.get(f"/api/lessons/{lesson}").json()["lesson"]["message"]


@pytest.mark.parametrize(
    "change",
    [
        {"url": "javascript:alert(1)"},
        {"url": "file:///etc/passwd"},
        {"time_link": "javascript:{t}"},
        {"title": ""},
        {"duration": -1},
    ],
)
def test_bad_lessons_are_refused(client, change):
    assert client.post("/api/capture/lesson", json={**LESSON, **change}).status_code == 422


def test_settings(client, tmp_path):
    assert client.put("/api/settings", json={"nonsense": 1}).status_code == 422
    assert client.put("/api/settings", json={"idle_minutes": "5"}).status_code == 422
    client.put("/api/settings", json={"joplin_token": "secret", "template": "concise"})
    shown = client.get("/api/settings").json()["values"]
    assert shown["template"] == "concise" and "secret" not in json.dumps(shown)
    client.put("/api/settings", json=shown)  # sending the hidden value back must not store the dots
    assert client.pipeline.config["joplin_token"] == "secret"


def test_audio_becomes_text_with_video_times(client, monkeypatch):
    from jotalong_core.models import Cue

    class Fake:
        def transcribe(self, path, language):
            return [Cue(1.0, 3.0, "a stable network address", "speech")]

    monkeypatch.setattr(client.pipeline, "transcriber", lambda: Fake())
    lesson = client.post("/api/capture/lesson", json=LESSON).json()["id"]
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(b"\1\0" * 16000)
    url = f"/api/capture/{lesson}/audio?t=100&rate=2"
    assert client.post(url, content=b"RIFFnope").status_code == 422
    assert client.post(url, content=buffer.getvalue()).status_code == 200
    for _ in range(50):
        if transcript := client.get(f"/api/lessons/{lesson}").json()["transcript"]:
            break
        time.sleep(0.05)
    assert transcript == [{"t": 102.0, "text": "a stable network address"}]
    folder = client.pipeline.store.lesson_dir(lesson)
    for _ in range(50):  # the text is stored a moment before the sound is deleted
        if not (left := list(folder.glob("*.wav"))):
            break
        time.sleep(0.05)
    assert left == [], "sound is deleted once it is text"


def test_work_interrupted_by_a_crash_is_finished(make_app):
    app = make_app()
    lesson = app.lesson()
    from jotalong_core.models import Cue

    app.store.add_cues(lesson, [Cue(i * 6, i * 6 + 5, t) for i, t in enumerate(TALK)])
    app.store.set_state(lesson, "processing")
    app.pipeline.start()
    for _ in range(100):
        if app.store.note(lesson):
            break
        time.sleep(0.05)
    app.pipeline.stop()
    assert app.store.note(lesson)


def test_a_lesson_left_open_gets_its_note(app):
    from jotalong_core.models import Cue

    lesson = app.lesson()
    app.store.add_cues(lesson, [Cue(i * 6, i * 6 + 5, t) for i, t in enumerate(TALK)])
    app.pipeline.drain()
    assert app.store.note(lesson) is None
    app.store.run("UPDATE lessons SET updated = '2020-01-01T00:00:00+00:00'")
    app.pipeline.drain()
    assert app.store.note(lesson)


def test_a_note_says_when_captions_stopped(app):
    from jotalong_core.models import Cue

    lesson = app.lesson(duration=391)
    app.store.add_cues(lesson, [Cue(i * 6, i * 6 + 5, t) for i, t in enumerate(TALK)])
    app.store.add_watched(lesson, [(0, 391)])
    app.pipeline.request_note(lesson)
    app.pipeline.drain()
    assert "No captions or speech arrived for" in app.store.note(lesson)["markdown"]


def test_own_template(app):
    from jotalong_core.models import Cue

    (app.home / "templates").mkdir()
    (app.home / "templates" / "exam.toml").write_text(
        'sections = ["takeaways", "nonsense"]\n[headings]\ntakeaways = "Exam points"\n'
    )
    (app.home / "templates" / "broken.toml").write_text("sections = [")
    app.config.update({"template": "exam"})
    lesson = app.lesson()
    app.store.add_cues(lesson, [Cue(i * 6, i * 6 + 5, t) for i, t in enumerate(TALK)])
    app.pipeline.request_note(lesson)
    app.pipeline.drain()
    text = app.store.note(lesson)["markdown"]
    assert "## Exam points" in text and text.count("\n## ") == 1


def test_a_note_can_be_shorter_and_without_times(client):
    lesson = client.post("/api/capture/lesson", json=LESSON).json()["id"]
    client.post(f"/api/capture/{lesson}/cues", json=cues())
    client.post(f"/api/lessons/{lesson}/write")
    until(client, lesson, "done")
    path = f"/api/lessons/{lesson}"
    note = client.get(path).json()["note"]
    assert note["look"] == {"length": "short", "timestamps": False}, "no times, unless somebody turns them on"
    client.post(f"{path}/look", json={"length": "short", "timestamps": True})
    assert "00:0" in client.get(path).json()["note"]["markdown"]

    assert client.post(f"{path}/look", json={"length": "short", "timestamps": False}).status_code == 200
    plain = client.get(path).json()["note"]["markdown"]
    assert not re.search(r"\d\d:\d\d", plain.split("## ", 1)[1]) and "smallest unit" in plain
    client.post(f"{path}/look", json={"length": "full", "timestamps": True})
    full = client.get(path).json()["note"]["markdown"]
    assert "00:0" in full and len(full) > len(plain)
    assert client.post(f"{path}/look", json={"length": "huge", "timestamps": True}).status_code == 422

    # For all notes at once, except those the person edited.
    client.put("/api/settings", json={"timestamps": False})
    assert client.post("/api/look").json() == {"changed": 1, "kept": 0}
    assert client.get(path).json()["note"]["markdown"] == plain
    client.put(f"{path}/note", json={"markdown": "# Mine"})
    assert client.post("/api/look").json() == {"changed": 0, "kept": 1}
    assert client.get(path).json()["note"]["markdown"] == "# Mine"

    asked = client.get(f"{path}/questions").json()
    assert asked["title"] == "Pods" and all(q["answer"] and q["lesson"] == lesson for q in asked["questions"])
    assert asked["questions"]


def test_watching_on_while_the_note_is_written_is_not_lost(app, monkeypatch):
    """A model can take many minutes, long enough to watch the rest of the video."""
    from jotalong_core.models import Cue

    lesson = app.lesson()
    app.store.add_cues(lesson, [Cue(i * 6, i * 6 + 5, t) for i, t in enumerate(TALK)])
    app.pipeline.request_note(lesson)
    export, late = app.pipeline.export, "A bastion host is the only server that accepts connections from the internet."

    def watched_on(*args, **kwargs):
        monkeypatch.setattr(app.pipeline, "export", export)
        app.store.set_state(lesson, "watching")
        app.store.add_cues(lesson, [Cue(300, 306, late)])
        app.pipeline.finish(lesson)
        return export(*args, **kwargs)

    monkeypatch.setattr(app.pipeline, "export", watched_on)
    app.pipeline.step()
    assert app.store.lesson(lesson).state == "queued"
    app.pipeline.drain()
    assert app.store.lesson(lesson).state == "done"
    assert "bastion host" in app.store.note(lesson)["markdown"].lower()


def test_a_requested_note_is_not_forgotten_when_the_video_plays_on(client):
    lesson = client.post("/api/capture/lesson", json=LESSON).json()["id"]
    client.post(f"/api/capture/{lesson}/cues", json=cues())
    client.pipeline.stop()  # as if it were busy with something else
    client.post(f"/api/lessons/{lesson}/write")
    client.post("/api/capture/lesson", json=LESSON)
    client.post(f"/api/capture/{lesson}/progress", json={"ranges": [[0, 60]]})
    assert client.get("/api/lessons").json()[0]["state"] == "queued"


def test_a_change_that_fails_does_not_block_the_others(app):
    """Deleting a lesson while its sound is turned into text used to stop all writing until a restart."""
    import sqlite3
    import threading

    from jotalong_core.models import Cue

    with pytest.raises(sqlite3.IntegrityError):
        app.store.add_cues(99, [Cue(0, 1, "This lesson was deleted")])
    done = []
    other = threading.Thread(target=lambda: done.append(app.lesson()))
    other.start()
    other.join(timeout=5)
    assert done, "another part of the app can still write"


def test_an_edit_made_while_the_note_is_written_again_is_kept(app, monkeypatch):
    from jotalong_basic.engine import RulesEngine
    from jotalong_core.models import Cue

    lesson = app.lesson()
    app.store.add_cues(lesson, [Cue(i * 6, i * 6 + 5, t) for i, t in enumerate(TALK)])
    app.pipeline.request_note(lesson)
    app.pipeline.drain()
    generate = RulesEngine.generate

    def slow(self, data, progress=None):
        app.store.edit_note(lesson, "# My own words")
        return generate(self, data, progress)

    monkeypatch.setattr(RulesEngine, "generate", slow)
    app.pipeline.request_note(lesson)
    app.pipeline.drain()
    assert app.store.note(lesson)["markdown"] == "# My own words"
    row = app.store.lessons()[0]
    assert (row["state"], row["message"][:20]) == ("done", "You edited this note")


def test_sound_that_arrives_after_the_note_is_still_used(client):
    lesson = client.post("/api/capture/lesson", json=LESSON).json()["id"]
    client.post(f"/api/capture/{lesson}/cues", json=cues())
    client.post(f"/api/capture/{lesson}/finish")
    until(client, lesson, "done")
    client.pipeline.stop()
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", ""))
        wav.writeframes(b"\0\0" * 16000)
    client.post(f"/api/capture/{lesson}/audio?t=100", content=buffer.getvalue())
    assert client.get("/api/lessons").json()[0]["state"] == "watching"


def test_a_note_is_not_lost_when_saving_it_elsewhere_breaks(app, monkeypatch):
    from jotalong_core.models import Cue

    lesson = app.lesson()
    app.store.add_cues(lesson, [Cue(i * 6, i * 6 + 5, t) for i, t in enumerate(TALK)])

    def broken(*_args, **_kwargs):
        raise UnicodeDecodeError("utf-8", b"\xff", 0, 1, "not text")

    monkeypatch.setattr(app.pipeline, "export", broken)
    app.pipeline.request_note(lesson)
    app.pipeline.drain()
    row = app.store.lessons()[0]
    assert row["state"] == "done" and row["message"].startswith("Not exported")


def talk(app):
    from jotalong_core.models import Cue

    lesson = app.lesson()
    app.store.add_cues(lesson, [Cue(i * 6, i * 6 + 5, t) for i, t in enumerate(TALK)])
    return lesson


def test_a_screenshot_that_never_gets_read_does_not_hold_back_the_note(app, monkeypatch):
    import threading

    from jotalong_core import pipeline as module

    stuck = threading.Event()

    class Ocr:
        def read(self, _path):
            stuck.wait(20)
            return []

    pick = module.plugins.pick
    monkeypatch.setattr(module.plugins, "pick", lambda group, name: Ocr if group == "ocr" else pick(group, name))
    monkeypatch.setitem(module.PATIENCE, False, 1)
    lesson = talk(app)
    app.pipeline.add_frame(lesson, 5, picture(), "manual")
    app.pipeline.start()
    app.pipeline.request_note(lesson)
    for _ in range(100):
        if app.store.note(lesson) and app.store.lesson(lesson).state == "done":
            break
        time.sleep(0.1)
    row = app.store.lessons()[0]
    assert row["state"] == "done" and "completes itself" in row["message"]
    first = app.store.note(lesson)
    app.store.run("UPDATE notes SET engine = 'early'")
    stuck.set()
    for _ in range(100):
        if app.store.note(lesson)["engine"] != "early" and app.store.lesson(lesson).state == "done":
            break
        time.sleep(0.1)
    app.pipeline.stop()
    assert app.store.note(lesson)["engine"] == first["engine"], "written again once everything was read"
    assert app.store.lessons()[0]["message"] == ""


def test_sound_that_stops_the_app_twice_is_given_up(make_app, monkeypatch):
    """A speech engine can bring the whole program down. It must not do so at every start."""
    app = make_app()
    lesson = talk(app)
    app.store.run("INSERT INTO audio (lesson_id, t, rate, path) VALUES (?, 0, 1, 'x.wav')", lesson)
    seen = []

    class Crash(BaseException):
        pass

    class Engine:
        def transcribe(self, *_):
            seen.append(app.pipeline._careful)
            raise Crash

    for _ in range(3):
        monkeypatch.setattr(app.pipeline, "transcriber", Engine)
        monkeypatch.setattr(app.pipeline, "_loop", lambda *_: None)
        app.pipeline.start()
        try:
            app.pipeline._read_next()
        except Crash:
            app = make_app()
    assert seen == [False, True], "the second time on the processor only, and no third time"


def test_the_report_holds_nothing_from_a_lesson(client):
    lesson = client.post("/api/capture/lesson", json={**LESSON, "title": "Secret title", "course": "Secret course"})
    client.post(f"/api/capture/{lesson.json()['id']}/cues", json=cues())
    text = client.get("/api/report").text
    assert "watching for 0 min" in text and "track" in text and "jotalong-notes runs" in text
    assert "Secret" not in text and "learn.test" not in text and TALK[0][:20] not in text


def test_several_videos_at_one_address_are_told_apart_by_length(client):
    def opened(duration, **more):
        info = {**LESSON, "key": "x", "title": "Demo", "duration": duration, "several_videos": True, **more}
        return client.post("/api/capture/lesson", json=info).json()["id"]

    first = opened(600)
    assert opened(601) == opened(None) == first
    second = opened(90)
    third = opened(300)
    assert len({first, second, third}) == 3
    assert opened(91) == second and opened(300) == third and opened(600) == first
    assert [x["title"] for x in sorted(client.get("/api/lessons").json(), key=lambda x: x["id"])] == [
        "Demo",
        "Demo (2)",
        "Demo (3)",
    ]
    assert opened(90, several_videos=False) == first, "an address with a video id always means the same video"


def test_a_deleted_screenshot_leaves_the_note_and_does_not_come_back(client):
    client.put("/api/settings", json={"note_length": "full"})
    lesson = client.post("/api/capture/lesson", json=LESSON).json()["id"]
    client.post(f"/api/capture/{lesson}/cues", json=cues())
    send = lambda t, data: client.post(f"/api/capture/{lesson}/frame", params={"t": t}, content=data)  # noqa: E731
    first, second = send(5, picture()).json()["id"], send(20, picture("maroon", "another one")).json()["id"]
    client.post(f"/api/capture/{lesson}/finish")
    until(client, lesson, "done")
    note = client.get(f"/api/lessons/{lesson}").json()["note"]["markdown"]
    assert f"(frame:{first})" in note and f"(frame:{second})" in note
    file = client.pipeline.store.media / client.pipeline.store.frame(first)[1]
    assert client.delete(f"/api/frames/{first}").status_code == 200
    detail = client.get(f"/api/lessons/{lesson}").json()
    assert f"(frame:{first})" not in detail["note"]["markdown"] and f"(frame:{second})" in detail["note"]["markdown"]
    assert [f["id"] for f in detail["frames"]] == [second] and not file.exists()
    assert client.get(f"/api/frames/{first}").status_code == client.delete(f"/api/frames/{first}").status_code == 404
    assert send(6, picture()).json()["result"] == "duplicate"

    client.put(f"/api/lessons/{lesson}/note", json={"markdown": f"# Mine\n\n![Shot](frame:{second})\n\nMy words.\n"})
    client.delete(f"/api/frames/{second}")
    note = client.get(f"/api/lessons/{lesson}").json()["note"]
    assert (note["markdown"], note["edited"]) == ("# Mine\n\nMy words.\n", 1)


def test_a_screenshot_cannot_be_deleted_while_the_note_is_written(client):
    lesson = client.post("/api/capture/lesson", json=LESSON).json()["id"]
    frame = client.post(f"/api/capture/{lesson}/frame", params={"t": 1}, content=picture()).json()["id"]
    client.pipeline.stop()
    client.pipeline.store.set_state(lesson, "processing")
    assert client.delete(f"/api/frames/{frame}").status_code == 409
    assert client.get(f"/api/frames/{frame}").status_code == 200


def test_how_many_screenshots_are_wanted(client):
    save = lambda **s: client.put("/api/settings", json=s).status_code  # noqa: E731
    assert save(screenshot_changes="all") != 200 and save(screenshot_gap=-1) != 200
    assert save(screenshot_changes="few", screenshot_gap=20) == 200
    answer = client.post("/api/capture/lesson", json=LESSON).json()
    assert (answer["screenshot_changes"], answer["screenshot_gap"]) == ("few", 20)


def test_notes_from_an_earlier_version_say_so(client):
    lesson = client.post("/api/capture/lesson", json=LESSON).json()["id"]
    client.post(f"/api/capture/{lesson}/cues", json=cues())
    client.post(f"/api/capture/{lesson}/finish")
    until(client, lesson, "done")
    assert client.get(f"/api/lessons/{lesson}").json()["note"]["older"] is False
    store = client.pipeline.store
    store.save_note(lesson, "rules", {**store.note(lesson)["data"], "made_with": "0.7.0"}, "# Old")
    assert client.get(f"/api/lessons/{lesson}").json()["note"]["older"] is True


def test_a_video_is_served_only_by_its_secret_name(client, tmp_path):
    video = tmp_path / "lesson.mp4"
    video.write_bytes(bytes(range(256)) * 40)
    secret = tmp_path / "secret.txt"
    secret.write_text("x")
    store = client.app.state.pipeline.store

    def study(path, url=None):
        info = {"key": f"file:{path}", "url": url or path.as_uri(), "title": "V", "platform": "file"}
        return client.get(f"/api/lessons/{store.open_lesson(info)}/study").json()["video"]

    found = study(video)
    assert found["kind"] == "file" and study(video) == found
    part = client.get(found["url"], headers={"Range": "bytes=256-259", "Authorization": ""})
    assert part.status_code == 206 and part.content == bytes([0, 1, 2, 3])
    assert client.get("/video/lesson.mp4").status_code == client.get(f"/video/{'x' * 32}").status_code == 404
    assert study(secret) == study(tmp_path / "gone.mp4") == {"kind": "none"}
    # What a page sends to the capture API can never name a file here.
    web = {**LESSON, "key": f"file:{tmp_path / 'other.mp4'}", "platform": "file"}
    (tmp_path / "other.mp4").write_bytes(b"x")
    lesson = client.post("/api/capture/lesson", json=web).json()["id"]
    assert client.get(f"/api/lessons/{lesson}/study").json()["video"] == {"kind": "none"}


def test_what_the_learning_page_gets(client):
    lesson = client.post("/api/capture/lesson", json={**LESSON, "teacher": "Ana"}).json()["id"]
    client.post(f"/api/capture/{lesson}/cues", json=cues())
    empty = client.get(f"/api/lessons/{lesson}/study").json()
    assert empty["markdown"] == "" and empty["transcript"] and empty["lesson"]["teacher"] == "Ana"
    client.post(f"/api/lessons/{lesson}/write")
    until(client, lesson, "done")
    full = client.get(f"/api/lessons/{lesson}/study").json()
    assert full["markdown"].startswith("# ") and full["topics"][0]["t"] >= 0
    assert client.get("/api/lessons/999/study").status_code == 404
    client.patch(f"/api/lessons/{lesson}", json={"title": "T", "course": "C", "teacher": " Tom "})
    client.patch(f"/api/lessons/{lesson}", json={"title": "T2", "course": "C"})
    assert client.get(f"/api/lessons/{lesson}").json()["lesson"]["teacher"] == "Tom"
