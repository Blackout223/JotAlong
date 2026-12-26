"""Nothing that was captured gets lost: states, crashes, backups, and what is sent twice."""

from __future__ import annotations

import io
import json
import os
import signal
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request
import wave
import zipfile

import pytest
from conftest import free_port
from jotalong_core import backup
from jotalong_core.backup import BackupError
from jotalong_core.config import Config, access_token
from jotalong_core.models import Cue, Note
from jotalong_core.storage import SCHEMA_VERSION, Store
from test_server import LESSON, TALK, client, cues, until  # noqa: F401


def sound(seconds: float = 1) -> bytes:
    data = io.BytesIO()
    with wave.open(data, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(16000)
        out.writeframes(b"\1\0" * int(16000 * seconds))
    return data.getvalue()


def test_a_lesson_goes_from_live_to_review_to_complete(client):  # noqa: F811
    lesson = client.post("/api/capture/lesson", json=LESSON).json()["id"]
    phase = lambda: client.get(f"/api/lessons/{lesson}").json()["lesson"]["phase"]  # noqa: E731
    client.post(f"/api/capture/{lesson}/cues", json=cues(TALK))
    assert phase() == "live" == client.get("/api/lessons").json()[0]["phase"]
    client.post(f"/api/capture/{lesson}/finish")
    until(client, lesson, "done")
    assert phase() == "complete"


def test_review_lasts_until_everything_was_read(app):
    lesson = app.lesson()
    pipeline, store = app.pipeline, app.store
    phase = lambda: pipeline.phase(lesson, store.lesson(lesson).state, pipeline.waiting())  # noqa: E731
    store.add_cues(lesson, [Cue(n * 5, n * 5 + 5, x) for n, x in enumerate(TALK)])
    pipeline.finish(lesson)
    assert phase() == "review"
    pipeline.write_note(lesson)
    store.set_state(lesson, "done")
    store.add_frame(lesson, 1, f"{lesson}/x.jpg", "00", "scene")
    assert phase() == "review" and pipeline.waiting()[lesson] == {"sound": 0, "pictures": 1}
    pipeline.drain()
    assert phase() == "complete"
    store.set_state(lesson, "failed", "x")
    assert phase() == "problem"


def test_sound_that_is_sent_twice_is_kept_once(app):
    lesson = app.lesson()
    for t in (0.5, 0.5, 13.25):
        app.pipeline.add_audio(lesson, t, 1.0, sound())
    assert app.pipeline.waiting()[lesson]["sound"] == 2


def test_live_notes_are_only_made_again_when_something_changed(app, monkeypatch):
    lesson = app.lesson()
    app.store.add_cues(lesson, [Cue(n * 5, n * 5 + 5, x) for n, x in enumerate(TALK)])
    app.store.add_watched(lesson, [(0, 20)])
    first = app.pipeline.draft(lesson)
    engines = app.pipeline._engine
    monkeypatch.setattr(app.pipeline, "_engine", lambda _: pytest.fail("nothing changed"))
    assert app.pipeline.draft(lesson) == first
    asked = []
    monkeypatch.setattr(app.pipeline, "_engine", lambda name: asked.append(name) or engines(name))
    app.store.add_watched(lesson, [(20, 200)])
    assert app.pipeline.draft(lesson) and asked


def test_a_killed_app_goes_on_where_it_was(tmp_path):
    """The real program, stopped the way a crash or a power cut stops it."""
    home, port = tmp_path / "home", free_port()
    home.mkdir()
    Config(home).update({"notes_dir": str(tmp_path / "notes"), "speech": "off"})
    code = f"import sys; from jotalong_core.cli import run; sys.argv = ['x', '--home', {str(home)!r}, 'start', '--port', '{port}', '--no-browser']; sys.exit(run('x', 'Test', {{}}, False))"

    def call(path, body=None):
        headers = {"Authorization": f"Bearer {access_token(home)}", "Content-Type": "application/json"}
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(f"http://127.0.0.1:{port}/api/{path}", data, headers)
        with urllib.request.urlopen(request, timeout=5) as response:
            return json.load(response)

    def start():
        process = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.DEVNULL)
        for _ in range(150):
            try:
                call("status")
                return process
            except (urllib.error.URLError, OSError):
                time.sleep(0.2)
        process.kill()
        raise AssertionError("JotAlong did not start")

    process = start()
    try:
        lesson = call("capture/lesson", LESSON)["id"]
        call(f"capture/{lesson}/cues", cues(TALK))
        call(f"capture/{lesson}/progress", {"ranges": [[0, 60]]})
        call(f"capture/{lesson}/finish", {})
        process.kill() if sys.platform == "win32" else os.kill(process.pid, signal.SIGKILL)
        process.wait()
        # As if it stopped in the middle of writing, whatever it managed to do.
        for last in [False] * 20 + [True]:
            db = sqlite3.connect(home / "jotalong.db")
            try:
                db.execute("UPDATE lessons SET state = 'processing'")
                db.commit()
                break
            except sqlite3.OperationalError:  # Windows can need a moment to let go of the files of a killed program
                if last:
                    raise
                time.sleep(0.25)
            finally:
                db.close()
        process = start()
        for _ in range(100):
            now = call(f"lessons/{lesson}")
            if now["lesson"]["phase"] == "complete":
                break
            time.sleep(0.2)
        assert now["lesson"]["phase"] == "complete" and "**Pod**" in now["note"]["markdown"]
        assert len(now["transcript"]) >= 3
    finally:
        process.kill()
        process.wait()


def filled(home):
    home.mkdir()
    store = Store(home)
    Config(home).update({"provider_key": "secret-key", "note_length": "full"})
    lesson = store.open_lesson(LESSON)
    store.save_note(lesson, "rules", Note("x", "rules").to_dict(), "# My note\n")
    (store.lesson_dir(lesson) / "1.jpg").write_bytes(b"picture")
    (store.lesson_dir(lesson) / "audio-1.wav").write_bytes(b"sound")
    return store, lesson


def test_a_backup_brings_everything_back(tmp_path):
    store, lesson = filled(tmp_path / "old")
    file = backup.create(tmp_path / "old")
    with zipfile.ZipFile(file) as data:
        assert sorted(data.namelist()) == ["jotalong.db", f"media/{lesson}/1.jpg", "settings.json"]
        assert b"secret-key" not in data.read("settings.json")

    home = tmp_path / "new"
    other, _ = filled(home)
    other.db.execute("UPDATE notes SET markdown = '# Another'")
    other.db.close()
    backup.accept(home, file)
    assert Store(home).note(1)["markdown"] == "# Another", "nothing changes before the next start"
    del other
    import gc

    gc.collect()  # Windows only moves a database that nobody has open
    assert backup.restore_waiting(home) and not backup.restore_waiting(home)
    assert Store(home).note(1)["markdown"] == "# My note\n"
    assert (home / "media" / str(lesson) / "1.jpg").read_bytes() == b"picture"
    assert Config(home)["provider_key"] == "secret-key" and Config(home)["note_length"] == "full"
    [before] = (home / "backups").glob("before-restore-*")
    assert (before / "jotalong.db").exists()


def test_only_a_whole_backup_is_accepted(tmp_path, client):  # noqa: F811
    filled(tmp_path / "old")
    good = backup.create(tmp_path / "old")
    bad = tmp_path / "bad.zip"

    def refused(words):
        with pytest.raises(BackupError, match=words):
            backup.check(bad)

    bad.write_bytes(good.read_bytes()[:-200])
    refused("not a backup")
    for name in ("../evil", "/evil", "C:/evil", "media/../../evil"):
        with zipfile.ZipFile(good) as source, zipfile.ZipFile(bad, "w") as out:
            out.writestr("jotalong.db", source.read("jotalong.db"))
            out.writestr(name, "x")
        refused("name|not a backup")
    with zipfile.ZipFile(bad, "w") as out:
        out.writestr("jotalong.db", "no database")
    refused("not a backup")
    assert client.post("/api/restore", content=bad.read_bytes()).status_code == 422
    assert client.post("/api/restore", content=good.read_bytes()).json() == {"ok": True}


def test_backups_know_the_newest_database():
    assert backup.NEWEST == SCHEMA_VERSION


def test_a_backup_from_the_settings_page(client):  # noqa: F811
    file = client.post("/api/backup").json()["file"]
    backup.check(file)
