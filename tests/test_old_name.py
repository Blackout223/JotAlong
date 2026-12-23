"""Lessons and notes made while the app was called AutoNotes carry over."""

import sqlite3

import pytest
from lessoncairn_core import config
from lessoncairn_core.exporters.base import split_note
from lessoncairn_core.storage import Store


@pytest.fixture
def places(tmp_path, monkeypatch):
    monkeypatch.delenv("LESSONCAIRN_HOME", raising=False)
    monkeypatch.setattr(config, "user_data_dir", lambda name, appauthor: str(tmp_path / "data" / name))
    monkeypatch.setattr(config, "user_documents_dir", lambda: str(tmp_path / "docs"))
    return tmp_path


def test_lessons_move_to_the_new_folder(places):
    old = places / "data" / "AutoNotes"
    old.mkdir(parents=True)
    store = Store(old)
    lesson = store.open_lesson({"key": "k", "url": "https://learn.test/1", "title": "Kept"})
    store.db.close()
    (old / "lessoncairn.db").rename(old / "autonotes.db")
    for rest in old.glob("lessoncairn.db-*"):
        rest.unlink()
    home = config.data_dir()
    assert home == places / "data" / "LessonCairn" and not old.exists()
    assert Store(home).lesson(lesson).title == "Kept"
    assert sqlite3.connect(home / "lessoncairn.db").execute("SELECT count(*) FROM lessons").fetchone() == (1,)


def test_a_folder_of_notes_stays_where_it_is(places):
    assert config.default_notes_dir().name == "LessonCairn"
    (places / "docs" / "AutoNotes").mkdir(parents=True)
    assert config.default_notes_dir().name == "AutoNotes"


def test_text_below_the_old_last_line_is_kept():
    old = (
        "---\nautonotes_id: abc\nmine: 1\n---\n\nBody\n\n"
        "<!-- autonotes:end Write below this line. AutoNotes never changes it. -->\n\n## My notes\nPrecious\n"
    )
    fields, body, own = split_note(old)
    assert fields == {"mine": "mine: 1"} and body.strip() == "Body" and "Precious" in own
