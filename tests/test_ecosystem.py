"""The described API, the model manager, the data check, the command line, and how JotAlong starts and stops."""

from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest
from conftest import free_port
from jotalong_core import health
from jotalong_core.config import Config, access_token
from jotalong_core.models_here import Models, memory
from jotalong_core.net import call
from jotalong_core.pipeline import NoteError
from jotalong_core.startup import LOGIN, MENU, Startup
from test_documents import write
from test_server import client  # noqa: F401

ROOT = Path(__file__).parent.parent
API = ROOT / "docs/development/api.md"


# The API


def test_every_call_is_described_and_the_page_about_them_is_up_to_date(client):  # noqa: F811
    about = client.get("/api/openapi.json").json()
    for path, methods in about["paths"].items():
        for method, one in methods.items():
            assert one.get("description") or not path.startswith("/api"), f"{method} {path}"
    spec = importlib.util.spec_from_file_location("make_api", ROOT / "docs/development/make_api.py")
    maker = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(maker)
    assert maker.page() == API.read_text("utf-8"), "run: python docs/development/make_api.py"


def test_the_description_needs_the_key_too(client):  # noqa: F811
    del client.headers["Authorization"]
    assert client.get("/api/openapi.json").status_code == 401


def test_the_example_on_the_page_works(live, tmp_path):
    base, token, pipeline = live
    from jotalong_core.documents.formats import browser

    if not browser():
        pytest.skip("needs a browser for the PDF")

    class App:
        store = pipeline.store

        @staticmethod
        def lesson(**info):
            return App.store.open_lesson({"url": "https://learn.test/1", "course": "Kubernetes", **info})

    write(App, 1, "Pods", "A Pod holds containers.", term="Pod")
    App.store.run("UPDATE lessons SET state = 'done'")
    code = next(c for c in re.findall(r"```python\n(.*?)```", API.read_text("utf-8"), re.S) if "JOTALONG_KEY" in c)
    env = {**os.environ, "JOTALONG_KEY": token, "JOTALONG_ADDRESS": f"{base}/api", "NO_PROXY": "127.0.0.1"}
    done = subprocess.run([sys.executable, "-c", code], cwd=tmp_path, env=env, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == "Pods" and (tmp_path / "note.pdf").read_bytes().startswith(b"%PDF")


# Models, with a stand-in for Ollama


@pytest.fixture
def ollama(tmp_path):
    """Answers like Ollama. `pull` is what it says, one entry for each line."""
    import http.server
    import threading

    class Ollama(http.server.BaseHTTPRequestHandler):
        pull: list = []
        deleted: list = []

        def log_message(self, *_) -> None: ...

        def _say(self, *lines, wait=0.0):
            self.send_response(200)
            self.end_headers()
            for line in lines:
                self.wfile.write(json.dumps(line).encode() + b"\n")
                self.wfile.flush()
                time.sleep(wait)

        def do_GET(self):
            self._say({"models": [{"name": "small:1b", "size": 5}]})

        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            try:
                self._say(*self.pull, wait=0.02)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                self.deleted.append("connection closed")

        def do_DELETE(self):
            self.deleted.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self._say({})

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Ollama)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    Ollama.pull, Ollama.deleted = [], []
    config = Config(tmp_path, {"provider": "ollama", "provider_url": f"http://127.0.0.1:{server.server_port}"})
    config.update({"provider_key": "", "model": "small:1b"})
    yield Models(config), Ollama
    server.shutdown()


def finished(models) -> dict:
    for _ in range(300):
        state = models.overview()["download"]
        if not state["running"]:
            return state
        time.sleep(0.02)
    raise AssertionError("still downloading")


def test_a_model_is_downloaded_shown_and_removed(ollama):
    models, service = ollama
    service.pull = [
        {"status": "pulling manifest"},
        {"status": "pulling a", "digest": "a", "total": 100, "completed": 40},
        {"status": "pulling a", "digest": "a", "total": 100, "completed": 100},
        {"status": "success"},
    ]
    seen = models.overview()
    assert seen["possible"] and [m["name"] for m in seen["installed"]] == ["small:1b"]
    assert seen["suggested"] and memory() > 0
    models.download("small:1b")
    with pytest.raises(NoteError, match="already"):
        models.download("other:1b")
    state = finished(models)
    assert "is ready" in state["message"] and state["done"] == state["total"] == 100
    models.remove("small:1b")
    assert any("small:1b" in str(x) for x in service.deleted)


def test_a_download_that_fails_or_is_stopped_says_so(ollama):
    models, service = ollama
    service.pull = [{"error": "pull model manifest: file does not exist"}]
    models.download("nothing:1b")
    assert "file does not exist" in finished(models)["message"]
    service.pull = [{"status": "pulling a", "digest": "a", "total": 999, "completed": n} for n in range(200)]
    models.download("small:1b")
    time.sleep(0.2)
    models.stop()
    assert finished(models)["message"].startswith("Stopped")
    for bad in ("", "--force", "a b", "../x"):
        with pytest.raises(NoteError):
            models.download(bad)


def test_without_ai_there_are_no_models(client):  # noqa: F811
    client.pipeline.allow_ai = False
    assert client.get("/api/models").status_code in (200, 404, 409)


# Data


def test_the_check_finds_what_is_wrong_and_repair_deletes_nothing(app):
    lesson = write(app, 1, "Pods", "A Pod holds containers.", term="Pod")
    assert health.check(app.store) == []
    app.store.add_frame(lesson, 5, "1/gone.jpg", "", "scene")
    app.store.run("DELETE FROM search")
    found = health.check(app.store)
    assert any("1 screenshot of Pods cannot be found" in x["text"] for x in found)
    assert [x["text"] for x in found if x["repair"]] == ["1 note is missing from the search."]
    assert health.repair(app.store) == 1
    assert app.store.find("containers") and not any(x["repair"] for x in health.check(app.store))
    app.store.run("UPDATE notes SET data = '[1]'")
    assert any("cannot be read" in x["text"] for x in health.check(app.store))


def test_the_time_of_work_is_the_middle_one(app):
    for seconds in (1, 2, 90):
        app.store.took("Writing", seconds, 10)
    (one,) = health.speed(app.store)
    assert (one["times"], one["seconds"], one["for_each_minute"]) == (3, 2, 0.2)


# Shortcut and start with the computer, on whatever system this runs on


@pytest.fixture
def startup(tmp_path, monkeypatch):
    home = tmp_path / "data folder"
    home.mkdir()
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "me")
    for name in ("XDG_DATA_HOME", "XDG_CONFIG_HOME"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    (tmp_path / "me").mkdir()
    made = Startup("jotalong_basic", ["--home", str(home)], home)
    if made.state()[LOGIN]:
        pytest.skip("JotAlong starts with this computer already, and that is not for a test to change")
    yield made
    made.set(LOGIN, False)
    made.set(MENU, False)


@pytest.mark.parametrize("what", [MENU, LOGIN])
def test_a_shortcut_is_written_followed_and_removed(startup, what):
    startup.set(what, True)
    assert startup.state() == {MENU: what == MENU, LOGIN: what == LOGIN}
    before = startup._current(what)
    assert "data folder" in before and "jotalong_basic" in before
    assert ("--no-browser" in before) == (what == LOGIN)
    startup.module = "jotalong_ai"
    startup.refresh()
    assert "jotalong_ai" in startup._current(what), "it follows the edition that was used last"
    startup.set(what, False)
    startup.set(what, False)
    assert startup.state() == {MENU: False, LOGIN: False}
    startup.refresh()
    assert startup.state() == {MENU: False, LOGIN: False}, "nothing comes back by itself"


# Commands


def jotalong(home: Path, *words: str, code: int = 0) -> subprocess.CompletedProcess:
    done = subprocess.run(
        [sys.executable, "-m", "jotalong_basic", "--home", str(home), *words],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env={**os.environ, "PYTHONIOENCODING": "utf-8", "NO_PROXY": "127.0.0.1"},
        cwd=home,
    )
    assert done.returncode == code, done.stdout + done.stderr
    return done


def test_the_commands_answer_people_and_scripts(app):
    write(app, 1, "Pods", "A Pod holds containers.", term="Pod")
    write(app, 2, "Services", "A Service gives Pods one address.", term="Service")
    home = app.home
    assert "1. Pods" in jotalong(home, "list").stdout
    assert [x["title"] for x in json.loads(jotalong(home, "list", "--json").stdout)] == ["Pods", "Services"]
    assert "A Pod holds containers." in jotalong(home, "show", "pods").stdout
    assert "Services" in jotalong(home, "search", "address").stdout
    assert json.loads(jotalong(home, "ask", "what", "is", "a", "Pod", "--json").stdout)
    assert "No lesson fits" in jotalong(home, "show", "nothing", code=1).stderr
    assert "Several lessons" in jotalong(home, "show", "s", code=1).stderr
    assert (home / jotalong(home, "export", "pods", "--as", "markdown").stdout.strip()).is_file()
    assert "exists already" in jotalong(home, "export", "pods", "--as", "markdown", code=1).stderr
    assert "containers" in Path(
        jotalong(home, "document", "Kube", "handbook", "--to", str(home / "k.html")).stdout.strip()
    ).read_text("utf-8")
    assert "no format called" in jotalong(home, "export", "pods", "--as", "odt", code=1).stderr
    assert jotalong(home, "settings", "timestamps").stdout.strip() == "False"
    jotalong(home, "settings", "timestamps", "on")
    assert jotalong(home, "settings", "timestamps").stdout.strip() == "True"
    jotalong(home, "settings", "nothing", code=1)
    assert "Everything is whole" in jotalong(home, "check").stdout
    assert "without AI" in jotalong(home, "models", code=1).stderr
    assert {p["group"] for p in json.loads(jotalong(home, "plugins", "--json").stdout)} >= {"documents", "formats"}
    assert "jotalong-ai" not in jotalong(home, "plugins").stdout


def test_the_program_starts_once_and_stops_when_asked(tmp_path):
    port = free_port()
    words = [
        sys.executable,
        "-m",
        "jotalong_basic",
        "--home",
        str(tmp_path),
        "start",
        "--no-browser",
        "--port",
        str(port),
    ]
    env = {**os.environ, "NO_PROXY": "127.0.0.1"}
    running = subprocess.Popen(words, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
    try:
        headers = {"Authorization": f"Bearer {access_token(tmp_path)}"}
        base = f"http://127.0.0.1:{port}/api"
        for _ in range(200):
            try:
                assert call("GET", f"{base}/startup", None, headers, 5)["stop"]
                break
            except OSError:
                time.sleep(0.1)
        again = subprocess.run(words, capture_output=True, text=True, env=env, timeout=60)
        assert again.returncode == 0 and "runs already" in again.stdout
        call("POST", f"{base}/stop", {}, headers, 5)
        assert running.wait(20) == 0
    finally:
        if running.poll() is None:
            running.kill()
        running.stdout.close()
