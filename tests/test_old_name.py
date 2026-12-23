"""Lessons and notes made under the app's earlier names carry over."""

import pytest
from jotalong_core import config
from jotalong_core.exporters.base import split_note
from jotalong_core.storage import Store

names = pytest.mark.parametrize("name", ["LessonCairn", "AutoNotes"])


@pytest.fixture
def places(tmp_path, monkeypatch):
    monkeypatch.delenv("JOTALONG_HOME", raising=False)
    monkeypatch.setattr(config, "user_data_dir", lambda name, appauthor: str(tmp_path / "data" / name))
    monkeypatch.setattr(config, "user_documents_dir", lambda: str(tmp_path / "docs"))
    return tmp_path


@names
def test_lessons_move_to_the_new_folder(places, name):
    old = places / "data" / name
    old.mkdir(parents=True)
    store = Store(old)
    lesson = store.open_lesson({"key": "k", "url": "https://learn.test/1", "title": "Kept"})
    store.db.close()
    for file in old.glob("jotalong.db*"):
        file.rename(old / file.name.replace("jotalong", name.lower()))
    home = config.data_dir()
    assert home == places / "data" / "JotAlong" and not old.exists()
    assert Store(home).lesson(lesson).title == "Kept"


@names
def test_a_folder_of_notes_stays_where_it_is(places, name):
    assert config.default_notes_dir().name == "JotAlong"
    (places / "docs" / name).mkdir(parents=True)
    assert config.default_notes_dir().name == name


@names
def test_text_below_the_old_last_line_is_kept(name):
    old = (
        f"---\n{name.lower()}_id: abc\nmine: 1\n---\n\nBody\n\n"
        f"<!-- {name.lower()}:end Write below this line. {name} never changes it. -->\n\n## My notes\nPrecious\n"
    )
    fields, body, own = split_note(old)
    assert fields == {"mine": "mine: 1"} and body.strip() == "Body" and "Precious" in own
