"""The plugin guide is followed to the letter here: its code is taken from the page and used."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from jotalong_core import backup, plugins
from jotalong_core.config import Config
from jotalong_core.documents.shelf import Shelf
from jotalong_core.models import Cue, OcrLine
from jotalong_core.plugins import HIDDEN, Setting
from test_documents import write
from test_server import TALK, client  # noqa: F401

ROOT = Path(__file__).parent.parent
EXAMPLE = ROOT / "examples/plugin"
GUIDE = (ROOT / "docs/development/plugins.md").read_text("utf-8")
CODE = re.findall(r"```(python|toml)\n(.*?)```", GUIDE, re.S)


def from_guide(word: str) -> dict:
    """What a piece of code in the guide defines."""
    space: dict = {}
    exec(next(code for kind, code in CODE if kind == "python" and word in code), space)
    return space


@pytest.fixture
def installed(monkeypatch):
    """Adds classes to a group, as if a package with them was installed."""
    real = plugins.load

    def add(group: str, **classes):
        before = plugins.load
        monkeypatch.setattr(plugins, "load", lambda g: {**before(g), **classes} if g == group else before(g))
        for module in ("jotalong_core.config", "jotalong_core.pipeline"):
            if hasattr(sys.modules[module], "load"):
                monkeypatch.setattr(sys.modules[module], "load", plugins.load)

    yield add
    assert real


def test_the_guide_shows_the_example_that_is_in_the_folder():
    code = [text for _, text in CODE]
    assert (EXAMPLE / "pyproject.toml").read_text("utf-8") in code
    assert (EXAMPLE / "jotalong_wordlist.py").read_text("utf-8") in code


@pytest.mark.skipif(not shutil.which("uv"), reason="needs uv, as the start files do")
def test_the_example_is_added_used_and_removed_as_the_guide_says(app, tmp_path):
    write(app, 1, "Pods", "A Pod holds containers.", term="Pod")
    write(app, 2, "Services", "A Service gives Pods one address.", term="Service")

    def jotalong(*words: str, ok: bool = True) -> str:
        done = subprocess.run(
            [sys.executable, "-m", "jotalong_basic", "--home", str(app.home), *words],
            capture_output=True,
            text=True,
            encoding="utf-8",
            cwd=tmp_path,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        )
        assert (done.returncode == 0) == ok, done.stderr
        return done.stdout + done.stderr

    said = jotalong("plugins", "add", str(EXAMPLE))
    assert "Word list (documents.wordlist)" in said and "Plain text (formats.text)" in said
    assert "documents.wordlist" in jotalong("plugins")
    jotalong("settings", "formats.text.width", "30")
    jotalong("settings", "documents.wordlist.lessons", "off")
    jotalong("document", "Kubernetes", "wordlist", "--as", "text", "--to", "words.txt")
    text = (tmp_path / "words.txt").read_text("utf-8")
    assert "- Pod: Pod is what Pods is" in text and "Service" in text
    assert all(len(line) <= 30 for line in text.splitlines()) and "1. Pods" not in text
    jotalong("plugins", "remove", "jotalong-wordlist")
    assert "wordlist" not in jotalong("plugins")
    assert "no plugin called" in jotalong("plugins", "remove", "jotalong-wordlist", ok=False)
    jotalong("plugins", "add", str(tmp_path / "nothing-here"), ok=False)


def test_a_document_kind_from_the_guide_renews_like_the_others(app, installed):
    installed("documents", wordlist=from_guide("class WordList")["WordList"])
    write(app, 1, "Pods", "A Pod holds containers.", term="Pod")
    shelf = Shelf(app.store, app.config)
    number = shelf.make(app.store.courses()[0]["id"], "wordlist")
    assert [c["title"] for c in shelf.view(number)["chapters"]] == ["P"]
    write(app, 2, "Services", "A Service gives Pods one address.", term="Service")
    assert [c["title"] for c in shelf.view(number)["new"]] == ["S"]


def test_a_notes_app_from_the_guide_saves_notes(app, installed, monkeypatch, tmp_path):
    installed("exporters", zettlr=from_guide("class ZettlrExporter")["ZettlrExporter"])
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "me")
    (tmp_path / "me").mkdir()
    app.config.update({"destination": "zettlr"})
    lesson = app.lesson()
    app.store.add_cues(lesson, [Cue(i * 6, i * 6 + 5, x) for i, x in enumerate(TALK)])
    app.store.add_watched(lesson, [(0, 60)])
    app.pipeline.request_note(lesson)
    app.pipeline.drain()
    assert list((tmp_path / "me/Zettlr").rglob("*.md"))


def test_an_engine_from_the_guide_writes_notes(app, installed):
    installed("engines", **{"three-points": from_guide("class ShortEngine")["ShortEngine"]})
    app.config.update({"engine": "three-points"})
    lesson = app.lesson()
    app.store.add_cues(
        lesson, [Cue(i * 6, i * 6 + 5, f"You should never use port {i} in production.") for i in range(8)]
    )
    app.store.add_watched(lesson, [(0, 60)])
    app.pipeline.request_note(lesson)
    app.pipeline.drain()
    note = app.store.note(lesson)
    assert note and note["data"] and len(app.store.notes()[0][1].takeaways) <= 3


def test_settings_from_the_guide_are_shown_checked_and_kept_apart(client, installed, tmp_path):  # noqa: F811
    seen = {}

    class Reader:
        name = "reader"
        settings_fields = from_guide('settings_fields = [\n    Setting("folder"')["settings_fields"]

        def __init__(self, settings):
            seen.update(settings["own"])

        @staticmethod
        def available():
            return True, ""

        def read(self, image_path):
            return [OcrLine("hello", 0, 0, 10, 10)]

    installed("ocr", reader=Reader)

    class Point:
        name, group, dist = "reader", "jotalong.ocr", None

    real = plugins.entry_points
    plugins_seen = lambda group: [*real(group=group), *([Point] if group == "jotalong.ocr" else [])]  # noqa: E731
    before, plugins.entry_points = plugins.entry_points, plugins_seen
    try:
        change = lambda **x: client.put("/api/plugins/ocr/reader", json=x)  # noqa: E731
        assert change(width="wide").status_code == 422
        assert change(size="A3").status_code == 422
        assert change(colour="red").status_code == 422
        assert change(width=60, size="Letter", pictures=False, key="top-secret").status_code == 200
        fields = {f["key"]: f for p in client.get("/api/plugins").json() if p["name"] == "reader" for f in p["fields"]}
        assert fields["width"]["value"] == 60 and fields["key"]["value"] == HIDDEN
        assert change(key=HIDDEN, folder="x").status_code == 200, "a hidden value that comes back changes nothing"
        plugins.create("ocr", "reader", client.pipeline.config.all())
        assert seen == {"folder": "x", "width": 60, "pictures": False, "size": "Letter", "key": "top-secret"}
        assert "top-secret" not in client.get("/api/settings").text + client.get("/api/report").text
        saved = backup.create(tmp_path)
        import zipfile

        with zipfile.ZipFile(saved) as data:
            assert not any(b"top-secret" in data.read(n) for n in data.namelist())
    finally:
        plugins.entry_points = before


def test_a_stored_value_that_no_longer_fits_gives_the_default(tmp_path, installed):
    class Kind:
        name = label = "kind"
        settings_fields = [Setting("many", "How many", 3)]

    installed("documents", kind=Kind)
    config = Config(tmp_path)
    config.update_plugin("documents", "kind", {"many": 5})
    assert plugins.settings_for("documents", "kind", config.all())["own"] == {"many": 5}
    Kind.settings_fields = [Setting("many", "How many", "three")]
    assert plugins.settings_for("documents", "kind", config.all())["own"] == {"many": "three"}


def test_a_broken_plugin_is_named_and_stops_nothing(monkeypatch):
    class Point:
        name, group, dist = "bad", "jotalong.formats", None

        @staticmethod
        def load():
            raise ImportError("no module named nothing")

    real = plugins.entry_points
    monkeypatch.setattr(plugins, "entry_points", lambda group: [*real(group=group), Point])
    plugins.load.cache_clear()
    try:
        assert "html" in plugins.load("formats")
        bad = next(p for p in plugins.overview({}) if p["name"] == "bad" and p["group"] == "formats")
        assert not bad["ready"] and "no module named nothing" in bad["message"]
    finally:
        plugins.load.cache_clear()
