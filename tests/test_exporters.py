import http.server
import json
import re
import threading
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
from jotalong_core.exporters.base import ExportError, _generated, digest, fill_template, safe_name, split_note
from jotalong_core.exporters.logseq import outline
from jotalong_core.exporters.obsidian import ObsidianExporter
from jotalong_core.models import Lesson, Note, Question
from jotalong_core.render import anki, esc
from PIL import Image

NOTE = """# IAM

[Watch the lesson](https://learn.test/2)

> [!abstract] About this note
> Built by rules.

## Key concepts

- **Role**: A role grants temporary access. ([00:10](https://learn.test/2?start=10))
    - *In simpler words (added by AI):* A visitor badge.

### Commands

```bash
aws iam list-roles

aws sts get-caller-identity
```

![Screenshot at 00:12](frame:1)

- **Role** was introduced in [Introduction](lesson:1)

> [!question]- What is a role?
> A role grants temporary access.
"""


@pytest.fixture
def ready(app):
    """Two lessons with notes, the second with a screenshot and a link to the first."""
    first = app.lesson(key="a:1", title="Introduction", course="AWS Solutions Architect", number=1)
    app.store.save_note(first, "rules", {"memory": {}}, "# Introduction\n\nWelcome.\n")
    second = app.lesson(key="a:2", title="IAM: users/roles?", course="AWS Solutions Architect", number=2)
    path = app.store.lesson_dir(second) / "x.jpg"
    Image.new("RGB", (64, 36), "navy").save(path)
    assert app.store.add_frame(second, 12, f"{second}/x.jpg", "00", "scene") == 1
    app.store.save_note(second, "rules", {"memory": {}, "keywords": ["IAM role"]}, NOTE)
    return app, second


def test_markdown_folder_structure(ready):
    app, lesson = ready
    app.pipeline.export(1)
    result = app.pipeline.export(lesson)
    course = app.home / "notes" / "Courses" / "AWS Solutions Architect"
    assert sorted(p.name for p in course.iterdir()) == [
        "Attachments",
        "Lesson 01 - Introduction.md",
        "Lesson 02 - IAM users roles.md",
    ]
    text = Path(result.target).read_text("utf-8")
    image = re.search(r"!\[Screenshot at 00:12\]\((Attachments/[\w.-]+)\)", text)
    assert (course / image[1]).is_file()
    assert 'title: "IAM: users/roles?"' in text and "  - iam-role" in text
    assert "[!" not in text and "frame:" not in text and "lesson:1" not in text
    assert text.endswith("## My notes\n\n")


def test_exporting_again_never_makes_a_second_note(ready):
    app, lesson = ready
    app.pipeline.export(lesson)
    assert app.pipeline.export(lesson).status == "unchanged"
    app.store.run("DELETE FROM exports")  # even without a record of the first export
    app.pipeline.export(lesson)
    assert len(app.notes()) == 1


def test_own_notes_and_properties_survive_a_rewrite(ready):
    app, lesson = ready
    path = Path(app.pipeline.export(lesson).target)
    text = path.read_text("utf-8").replace(
        "platform: generic", "platform: generic\nstatus: reviewed\naliases:\n  - Access"
    )
    path.write_text(text + "Ask about SCPs.\n", "utf-8")
    app.store.save_note(lesson, "rules", {"memory": {}}, NOTE.replace("temporary", "short-lived"))
    assert app.pipeline.export(lesson).status == "written"
    after = path.read_text("utf-8")
    assert "short-lived" in after and after.endswith("Ask about SCPs.\n")
    assert "status: reviewed\naliases:\n  - Access" in after


def test_edits_inside_the_note_are_never_overwritten(ready):
    app, lesson = ready
    path = Path(app.pipeline.export(lesson).target)
    path.write_text(path.read_text("utf-8").replace("A role grants", "I think a role grants"), "utf-8")
    app.store.save_note(lesson, "rules", {"memory": {}}, NOTE.replace("temporary", "short-lived"))
    for _ in range(2):
        result = app.pipeline.export(lesson)
        assert result.status == "kept" and "I think a role" in path.read_text("utf-8")
    assert app.pipeline.export(lesson, force=True).status == "written"
    assert "short-lived" in path.read_text("utf-8")
    assert "I think a role" in next((app.home / "backups").iterdir()).read_text("utf-8")


def test_renaming_and_moving(ready):
    app, lesson = ready
    old = Path(app.pipeline.export(lesson).target)
    app.store.rename_lesson(lesson, "Identity", "AWS Solutions Architect", 3)
    new = Path(app.pipeline.export(lesson).target)
    assert new.name == "Lesson 03 - Identity.md" and not old.exists()
    elsewhere = app.home / "notes" / "Archive" / "my iam.md"
    elsewhere.parent.mkdir()
    new.rename(elsewhere)
    assert app.pipeline.export(lesson).target == str(elsewhere)
    assert app.notes() == [elsewhere]


def test_a_file_of_someone_else_is_left_alone(ready):
    app, lesson = ready
    taken = app.home / "notes/Courses/AWS Solutions Architect/Lesson 02 - IAM users roles.md"
    taken.parent.mkdir(parents=True)
    taken.write_text("mine")
    assert Path(app.pipeline.export(lesson).target).name == "Lesson 02 - IAM users roles (2).md"
    assert taken.read_text("utf-8") == "mine"


def test_obsidian(ready):
    app, lesson = ready
    vault = app.home / "My Vault"
    app.config.update({"destination": "obsidian", "obsidian_vault": str(vault)})
    with pytest.raises(ExportError, match="not an Obsidian vault"):
        app.pipeline.export(lesson)
    (vault / ".obsidian").mkdir(parents=True)
    app.pipeline.export(1)
    result = app.pipeline.export(lesson)
    text = Path(result.target).read_text("utf-8")
    assert "> [!question]- What is a role?" in text
    assert "[[Courses/AWS Solutions Architect/Lesson 01 - Introduction|Introduction]]" in text
    embed = re.search(r"!\[\[(.+?)\|", text)[1]
    assert (vault / embed).is_file()
    assert result.open_url.startswith("obsidian://open?vault=My%20Vault&file=Courses%2FAWS")


def test_obsidian_notes_hold_only_the_note(ready, monkeypatch):
    from jotalong_core.exporters.obsidian import ObsidianExporter

    app, lesson = ready
    vault = app.home / "Vault"
    (vault / ".obsidian").mkdir(parents=True)
    app.config.update({"destination": "obsidian", "obsidian_vault": str(vault)})
    # A note as versions up to 0.2.0 wrote it, with a property, a tag and a line of the person's own.
    monkeypatch.setattr(ObsidianExporter, "bare", False)
    path = Path(app.pipeline.export(lesson).target)
    old = path.read_text("utf-8")
    assert old.startswith("---\njotalong_id") and "About this note" in old
    old = old.replace("  - iam-role\n", "  - iam-role\n  - b\n  - c\n  - d\n  - e\n  - my-exam\nstatus: reviewed\n")
    path.write_text(old + "Ask about SCPs.\n", "utf-8")

    monkeypatch.undo()
    assert app.pipeline.export(lesson).status == "written"
    text = path.read_text("utf-8")
    assert text.startswith("---\nstatus: reviewed\ntags:\n  - my-exam\n---\n\n# IAM") and "About this" not in text
    assert text.endswith("Ask about SCPs.\n") and "## Key concepts" in text
    assert app.pipeline.export(lesson).status == "unchanged"
    assert len(list((app.home / "backups").iterdir())) == 1  # b to e could have been the person's own tags

    # Without properties of the person's own there is no such block, and a moved note is still found.
    assert "jotalong" not in text.replace("jotalong_", "")
    path.write_text(text.split("---\n\n", 1)[1], "utf-8")
    moved = vault / "Archive" / "roles.md"
    moved.parent.mkdir()
    path.rename(moved)
    app.store.save_note(lesson, "rules", {"memory": {}}, NOTE.replace("temporary", "short-lived"))
    assert app.pipeline.export(lesson).target == str(moved)
    text = moved.read_text("utf-8")
    assert text.startswith("# IAM") and "short-lived" in text and text.endswith("Ask about SCPs.\n")
    assert len(list(vault.rglob("*.md"))) == 1


def test_without_a_line_the_edits_in_obsidian_are_still_safe(ready):
    app, lesson = ready
    vault = app.home / "Vault"
    (vault / ".obsidian").mkdir(parents=True)
    app.config.update({"destination": "obsidian", "obsidian_vault": str(vault)})
    path = Path(app.pipeline.export(lesson).target)
    first = path.read_text("utf-8")
    assert first.endswith("\n## My notes\n\n") and "%%" not in first
    assert app.pipeline.export(lesson).status == "unchanged"

    def write(word):
        app.store.save_note(lesson, "rules", {"memory": {}}, NOTE.replace("temporary", word))

    # Somebody deleted the last line of a note that 0.2.1 wrote.
    assert path.read_text("utf-8").count("\n") > 20 and _generated(
        split_note(first)[1], digest(first.split("\n## My")[0])
    )

    # The app stopped after writing the file and before it could remember that.
    app.store.run("UPDATE exports SET hash = 'older'")
    assert app.pipeline.export(lesson).status == "unchanged"

    # Own text at the end stays, also when its heading was removed.
    path.write_text(first.replace("## My notes\n", "Mine, without a heading.\n"), "utf-8")
    write("short-lived")
    assert app.pipeline.export(lesson).status == "written"
    text = path.read_text("utf-8")
    assert "short-lived" in text and "temporary" not in text and text.count("Mine, without a heading.") == 1

    # A change in the generated part: kept, twice, and replaced only when asked, with a backup.
    path.write_text(first.replace("grants", "GIVES") + "Under my notes.\n", "utf-8")
    write("brief")
    for _ in range(2):
        assert app.pipeline.export(lesson).status == "kept" and "GIVES" in path.read_text("utf-8")
    assert app.pipeline.export(lesson, force=True).status == "written"
    text = path.read_text("utf-8")
    assert "brief" in text and "GIVES" not in text and text.count("Under my notes.") == text.count("## My notes") == 1
    assert "GIVES" in next((app.home / "backups").iterdir()).read_text("utf-8")

    # Renamed in JotAlong. Then another file of the person's takes its place, which is never overwritten.
    app.store.rename_lesson(lesson, "Identity", "AWS Solutions Architect", 3)
    renamed = Path(app.pipeline.export(lesson).target)
    assert renamed.stem == "Lesson 03 - Identity" and not path.exists()
    renamed.write_text("my own file")
    write("fleeting")
    assert app.pipeline.export(lesson).status == "kept" and renamed.read_text() == "my own file"


def test_new_notes_link_to_the_notes_a_person_already_has(ready):
    app, lesson = ready
    vault = app.home / "vault"
    own = {"Security/IAM roles.md": "Mine.", "IAM role.md": "", ".trash/IAM role.md": "", "Templates/IAM role.md": ""}
    for name, text in own.items():
        (vault / name).parent.mkdir(parents=True, exist_ok=True)
        (vault / name).write_text(text, "utf-8")
    (vault / ".obsidian").mkdir()
    app.config.update({"destination": "obsidian", "obsidian_vault": str(vault)})
    path = Path(app.pipeline.export(lesson).target)
    text = path.read_text("utf-8")
    links = "## Your own notes on this\n\n- [[IAM role|IAM role]]\n- [[Security/IAM roles|IAM roles]]\n\n## My notes\n"
    assert links in text and {n: (vault / n).read_text("utf-8") for n in own} == own, "those notes stay as they are"
    assert app.pipeline.export(lesson).status == "unchanged"
    path.write_text(text + "My words.\n", "utf-8")
    (vault / "Security/IAM roles.md").unlink()
    assert app.pipeline.export(lesson).status == "written"
    assert "IAM roles]]" not in path.read_text("utf-8") and "My words." in path.read_text("utf-8")

    # A note that JotAlong wrote itself is not one of the person's own.
    app.store.rename_lesson(1, "IAM role", "", None)
    other = Path(app.pipeline.export(1).target)
    app.pipeline.export(lesson)
    assert (
        f"[[{other.relative_to(vault).with_suffix('').as_posix()}|" not in path.read_text("utf-8").split("own notes")[1]
    )
    app.config.update({"link_own_notes": False})
    app.pipeline.export(lesson)
    assert "own notes" not in path.read_text("utf-8") and "My words." in path.read_text("utf-8")


def test_an_existing_obsidian_folder_keeps_its_name_and_its_notes(ready):
    app, lesson = ready
    vault, folder = app.home / "Vault", "Study/#Security+ [2026]"
    (vault / ".obsidian").mkdir(parents=True)
    (vault / folder).mkdir(parents=True)
    mine = vault / folder / "IAM users roles.md"
    mine.write_text("mine")
    app.config.update({"destination": "obsidian", "obsidian_vault": str(vault)})
    app.config.update({"path_template": folder, "attachments_template": f"{folder}/Pictures"})
    note = Path(app.pipeline.export(lesson).target)
    assert note == vault / folder / "IAM users roles (2).md", "a folder alone is enough, and the title is added"
    assert mine.read_text() == "mine"
    embed = re.search(r"!\[\[(.+?)\|", note.read_text("utf-8"))[1]
    assert (vault / folder / "Pictures" / embed).is_file(), "no path, because # and [ would end the link"
    app.config.update({"obsidian_vault": str(vault / folder)})
    with pytest.raises(ExportError, match="inside your vault"):
        app.pipeline.export(lesson)


def test_a_wrong_folder_comes_with_the_right_settings(ready):
    app, lesson = ready
    vault = app.home / "Hacking"
    folder = vault / "KodeKloud" / "AWS EKS"
    folder.mkdir(parents=True)
    (vault / ".obsidian").mkdir()
    check = lambda: ObsidianExporter(app.config.all(), app.home)  # noqa: E731
    app.config.update({"destination": "obsidian", "obsidian_vault": f'"{folder}"'})  # "Copy as path" adds quotes
    assert not check().check()[0]
    better = check().instead()
    assert better == {
        "obsidian_vault": str(vault),
        "path_template": "KodeKloud/AWS EKS/{title}",
        "attachments_template": "KodeKloud/AWS EKS/Attachments",
    }
    app.config.update(better)
    assert check().check() == (True, "")
    assert lesson in (waiting := app.pipeline.not_saved())
    assert app.pipeline.save_missing() == (len(waiting), "") and app.pipeline.not_saved() == []
    assert {p.parent for p in vault.rglob("*.md")} == {folder}

    # The whole path in the wrong field.
    app.config.update({"path_template": str(folder).replace("/", "\\")})
    ok, message = check().check()
    assert not ok and "Name of each note" in message
    assert check().instead() == {"path_template": "KodeKloud/AWS EKS/{title}"}
    app.config.update({"path_template": r"C:\Users\me\Notes\{title}"})
    assert not check().check()[0], "it would make a folder called C"


def test_logseq(ready):
    app, lesson = ready
    graph = app.home / "graph"
    (graph / "logseq").mkdir(parents=True)
    (graph / "logseq" / "config.edn").write_text("{}")
    app.config.update({"destination": "logseq", "logseq_graph": str(graph)})
    path = Path(app.pipeline.export(lesson).target)
    assert path.name == "Courses___AWS Solutions Architect___Lesson 02 - IAM users roles.md"
    text = path.read_text("utf-8")
    assert "\n- # IAM\n" in text and "\n\t- ## Key concepts\n\t\t- **Role**" in text
    assert "\n\t\t\t- ```bash\n\t\t\t  aws iam list-roles\n\t\t\t  \n\t\t\t  aws sts" in text
    assert "../assets/" in text
    assert app.pipeline.export(lesson).status == "unchanged"


def test_logseq_nesting():
    assert outline("## A\n\n- x\n    - y\n\n### B\n\ntext") == "\t- ## A\n\t\t- x\n\t\t\t- y\n\t\t- ### B\n\t\t\t- text"


@pytest.fixture
def joplin():
    """Stands in for Joplin's local API, as described in its reference."""
    state = {"folders": [], "notes": {}, "resources": {}, "calls": []}

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *_): ...

        def answer(self, data, code=200):
            body = json.dumps(data).encode()
            self.send_response(code)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def handle_any(self):
            url = urlsplit(self.path)
            kind, _, key = url.path.strip("/").partition("/")
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            state["calls"].append((self.command, kind))
            if parse_qs(url.query).get("token") != ["secret"]:
                return self.answer({"error": "Forbidden"}, 403)
            if kind == "folders" and self.command == "GET":
                return self.answer({"items": state["folders"], "has_more": False})
            if kind == "folders":
                state["folders"].append({**json.loads(body), "id": f"f{len(state['folders'])}"})
                return self.answer(state["folders"][-1])
            if kind == "resources" and self.command == "POST":
                props = json.loads(re.search(rb'name="props"\r\n\r\n(.+?)\r\n', body)[1])
                state["resources"][props["id"]] = body
                return self.answer({"id": props["id"]})
            if self.command == "POST":
                note = json.loads(body)
                assert note["id"] not in state["notes"]
                state["notes"][note["id"]] = note
                return self.answer(note)
            if key not in state[kind]:
                return self.answer({"error": "Not Found"}, 404)
            if self.command == "PUT":
                state[kind][key].update(json.loads(body))
            return self.answer(state[kind][key] if kind == "notes" else {"id": key})

        do_GET = do_POST = do_PUT = handle_any

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}", state
    server.shutdown()


def test_joplin(ready, joplin):
    app, lesson = ready
    url, state = joplin
    app.config.update({"destination": "joplin", "joplin_url": url, "joplin_token": "wrong"})
    with pytest.raises(ExportError, match="refused the token"):
        app.pipeline.export(lesson)
    app.config.update({"joplin_token": "secret"})
    app.pipeline.export(lesson)
    app.pipeline.export(lesson)
    [note] = state["notes"].values()
    assert note["title"] == "Lesson 02 - IAM users roles"
    assert [f["title"] for f in state["folders"]] == ["Courses", "AWS Solutions Architect"]
    assert re.search(r"!\[Screenshot at 00:12\]\(:/([0-9a-f]{32})\)", note["body"])[1] in state["resources"]
    note["body"] += "Mine."
    app.store.save_note(lesson, "rules", {"memory": {}}, NOTE.replace("temporary", "short-lived"))
    assert app.pipeline.export(lesson).status == "written"
    assert "short-lived" in note["body"] and note["body"].endswith("Mine.")
    note["body"] = note["body"].replace("A role", "My role")
    assert app.pipeline.export(lesson).status == "kept"


def test_joplin_token_never_leaves_this_computer(app):
    from jotalong_core.exporters.joplin import JoplinExporter

    app.config.update({"joplin_url": "http://evil.example:41184", "joplin_token": "secret"})
    assert JoplinExporter(app.config.all(), app.home).check()[0] is False


@pytest.mark.parametrize("name", ["../../etc/passwd", "CON", "a/b\\c", "...", "x" * 400, "tab\tnew\nline", ""])
def test_names_are_safe_everywhere(name):
    result = safe_name(name)
    assert result and not re.search(r'[<>:"/\\|?*\x00-\x1f]', result)
    assert result.strip(". ") == result and len(result) <= 101 and result.lower() != "con"


def test_a_title_cannot_leave_the_folder():
    lesson = Lesson(1, "k", "", "../../x", "..", 1)
    assert fill_template("../{course}/{lesson} - {title}", lesson) == ["Untitled", "Lesson 01 - x"]
    assert fill_template("{course}/{lesson} - {title}", Lesson(1, "k", "", "Pods", "K8s")) == ["K8s", "Pods"]


def test_splitting_a_note_without_marks():
    assert split_note("just text") == ({}, "just text", "")


def test_captured_text_cannot_inject_markup():
    assert esc("<img src=x> [[Link]] *x*") == "\\<img src=x> \\[\\[Link\\]\\] \\*x\\*"
    assert esc("# not a heading") == "\\# not a heading"
    assert esc("Use `a[0]` here") == "Use `a[0]` here"


def test_anki_cards():
    note = Note("t", "rules", flashcards=[Question("What is\ta Pod?", "A unit\nof work"), Question("No answer")])
    assert anki(note, "K8s & co").splitlines()[-1] == "What is a Pod?\tA unit of work"


def test_logseq_inline_code_does_not_glue_the_note_together():
    assert (
        outline("## A\n\nUse `ls`.\n\n- x\n\nMore `ps` here")
        == "\t- ## A\n\t\t- Use `ls`.\n\t\t- x\n\t\t- More `ps` here"
    )


def test_a_picture_of_a_deleted_lesson_is_not_shown_in_a_new_one(ready):
    """Lesson and screenshot numbers are used again after a delete, but the exported files are still there."""
    app, lesson = ready
    text = Path(app.pipeline.export(lesson).target).read_text("utf-8")
    old = next((app.home / "notes").rglob("*.jpg"))
    before = old.read_bytes()
    Image.new("RGB", (64, 36), "red").save(app.store.lesson_dir(lesson) / "x.jpg")
    after = Path(app.pipeline.export(lesson).target).read_text("utf-8")
    pictures = {p.name for p in (app.home / "notes").rglob("*.jpg")}
    assert old.read_bytes() == before and len(pictures) == 2
    assert old.name in text and old.name not in after and any(p in after for p in pictures - {old.name})
    app.pipeline.export(lesson)
    assert len(list((app.home / "notes").rglob("*.jpg"))) == 2


def test_brackets_in_an_address_do_not_break_its_link():
    from jotalong_core.render import stamp_link

    lesson = Lesson(1, "k", "https://x.test/a(1)", "T", time_link="https://x.test/a(1)#jotalong-t={t}")
    assert stamp_link(lesson, 5) == "[00:05](https://x.test/a%281%29#jotalong-t=5)"


@pytest.mark.parametrize("destination", ["obsidian", "markdown"])
def test_a_moved_note_stays_where_the_person_put_it(ready, destination):
    app, lesson = ready
    vault = app.home / "Vault"
    (vault / ".obsidian").mkdir(parents=True)
    app.config.update({"destination": destination, "obsidian_vault": str(vault), "notes_dir": str(vault)})
    path = Path(app.pipeline.export(lesson).target)
    moved = vault / "Exam" / "IAM.md"
    moved.parent.mkdir()
    path.rename(moved)
    for word in ("short-lived", "brief", "fleeting"):
        app.store.save_note(lesson, "rules", {"memory": {}}, NOTE.replace("temporary", word))
        result = app.pipeline.export(lesson)
        assert (result.status, result.target) == ("written", str(moved)) and word in moved.read_text("utf-8")
    assert app.pipeline.export(lesson).status == "unchanged" and not path.exists()

    # Put back by hand, it follows a new name again.
    moved.rename(path)
    assert app.pipeline.export(lesson).target == str(path)
    app.store.rename_lesson(lesson, "Identity", "AWS Solutions Architect", 3)
    assert Path(app.pipeline.export(lesson).target).stem == "Lesson 03 - Identity" and not path.exists()
