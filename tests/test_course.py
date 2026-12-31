"""What ties lessons together: links, guides and the library. Everything here runs without AI."""

import sqlite3
from pathlib import Path

import pytest
from jotalong_basic.engine import RulesEngine
from jotalong_basic.extract import find_commands, find_snippets
from jotalong_basic.visual import look_at
from jotalong_core.course import build_guide, program, term_key
from jotalong_core.models import Cue, Frame, Lesson, Note, OcrLine
from jotalong_core.storage import SCHEMA, SCHEMA_VERSION, Store
from test_rules_engine import frame, in_order

PODS = [
    "In this lesson we're going to learn about Pods in Kubernetes.",
    "A Pod is the smallest unit that you can deploy in Kubernetes.",
    "Containers in the same Pod share a network namespace.",
    "You should never create Pods directly in production.",
]
DEPLOYMENTS = [
    "In this lesson we're going to learn about Deployments in Kubernetes.",
    "A Deployment is a controller that keeps the number of Pods you asked for running.",
    "When a Pod crashes, the Deployment replaces that Pod with a new Pod.",
    "Remember that a Deployment creates its Pods from a template.",
]
AWS = [
    "In this lesson we're going to learn about containers on AWS.",
    "A Pod is the smallest unit that you can schedule on an EKS cluster.",
    "Every Pod on EKS uses the network of your VPC.",
    "Always check the price before you start an EKS cluster.",
]
APPLY = ["$ kubectl apply -f web.yaml", "deployment.apps/web created", "$ kubectl get pods", "web-1  1/1  Running"]
SMALL = ["web.yaml", "apiVersion: apps/v1", "kind: Deployment", "metadata:", "  name: web"]


def add(app, course, number, title, lines, screens=(), link=""):
    lesson = app.lesson(key=f"{course}:{number}", title=title, course=course, number=number, time_link=link)
    app.store.add_cues(lesson, [Cue(i * 6, i * 6 + 5, x) for i, x in enumerate(lines)])
    app.store.add_watched(lesson, [(0, len(lines) * 6)])
    import json
    from dataclasses import asdict

    for i, screen in enumerate(screens):
        folder = app.store.lesson_dir(lesson)
        (folder / f"{i}.jpg").write_bytes(b"picture")
        found = app.store.add_frame(lesson, i * 6 + 2, f"{lesson}/{i}.jpg", f"{i:02}", "scene")
        lines = [asdict(x) for x in (screen if isinstance(screen[0], OcrLine) else frame(0, screen).lines)]
        app.store.run("UPDATE frames SET ocr_done = 1, lines = ? WHERE id = ?", json.dumps(lines), found)
    app.pipeline.request_note(lesson)
    app.pipeline.drain()
    return lesson


def boxes(*items) -> list[OcrLine]:
    return [OcrLine(text, x, y, len(text) * 12, 24) for text, x, y in items]


DIAGRAM = boxes(
    ("Users", 40, 200), ("Load balancer", 260, 200), ("Web server 1", 560, 90), ("Web server 2", 560, 310),
    ("Database", 860, 200),
)  # fmt: skip


@pytest.fixture
def two(app):
    app.config.update({"timestamps": True, "course_guides": True})
    first = add(app, "Kubernetes", 1, "Pods", PODS, [APPLY], "https://learn.test/1?t={t}")
    grown = [*SMALL, "spec:", "  replicas: 3"]
    second = add(app, "Kubernetes", 2, "Deployments", DEPLOYMENTS, [APPLY, SMALL, grown, DIAGRAM])
    return app, first, second


def guide(app, name="Kubernetes") -> str:
    course = next(c for c in app.store.courses() if c["name"] == name)
    return app.store.guide(course["id"])["markdown"]


# One screenshot


@pytest.mark.parametrize(
    ("lines", "kind"),
    [
        (frame(0, APPLY).lines, "terminal"),
        (frame(0, SMALL).lines, "code"),
        (DIAGRAM, "diagram"),
        (
            frame(0, ["What is a Pod?", "Smallest deployable unit", "One or more containers", "Ephemeral"]).lines,
            "slide",
        ),
        (
            boxes(*[(f"{a}{b}", a * 300, b * 60) for a in range(3) for b in range(4)]),
            "slide",  # a table lines up its columns
        ),
        ([], "picture"),
    ],
)
def test_what_a_screenshot_shows(lines, kind):
    seen = look_at(Frame(1, 0, "", lines=lines))
    assert seen.kind == kind
    assert seen.labels == (
        ["Web server 1", "Users", "Load balancer", "Database", "Web server 2"] if kind == "diagram" else []
    )


def test_command_output_is_kept_with_its_command():
    apply, get = find_commands([], [frame(3, APPLY)])
    assert (apply.code, apply.output) == ("kubectl apply -f web.yaml", "deployment.apps/web created")
    assert get.output.split() == ["web-1", "1/1", "Running"]


def test_long_output_says_what_is_missing():
    [command] = find_commands([], [frame(1, ["$ ls -la", *[f"file-{i}" for i in range(40)]])])
    assert command.output.count("\n") == 15 and command.output.endswith("... 25 more lines in the screenshot")


def test_files_get_their_name_and_scripts_are_whole():
    [yaml] = find_snippets([frame(1, SMALL)])
    assert (yaml.name, yaml.lang) == ("web.yaml", "yaml")
    script = ["backup.sh", "#!/bin/bash", "set -e", "tar -czf backup.tgz /data", 'echo "Done"']
    [found] = find_snippets([frame(1, script)])
    assert (found.name, found.lang, found.code) == ("backup.sh", "bash", "\n".join(script[1:]))


def test_code_that_does_not_parse_is_pointed_out():
    [good] = find_snippets([frame(1, ["{", '"name": "web",', '"port": 80', "}"])])
    [cut] = find_snippets([frame(1, ["{", '"name": "web",', '"port": 80,'])])
    assert good.problem == "" and "not complete, valid JSON" in cut.problem


# Between lessons


def test_terms_find_each_other():
    assert term_key("Security Groups") == term_key("security-group") == "security group"
    assert term_key("IAM policies") == term_key("IAM Policy")
    assert term_key("Kubernetes") == "kubernetes" or term_key("Kubernetes") == term_key("kubernetes")


def test_a_lesson_names_what_it_builds_on(two):
    app, first, second = two
    note = app.store.note(second)["markdown"]
    assert f"**Pod** is used here and was introduced in [Pods](lesson:{first})" in note
    assert "introduced in" not in app.store.note(first)["markdown"]


def test_courses_are_linked_without_claiming_too_much(two):
    app, first, _ = two
    aws = add(app, "AWS", 1, "EKS", AWS)
    note = app.store.note(aws)["markdown"]
    assert f"**Pod** is also explained in [Kubernetes: Pods](lesson:{first})" in note
    assert "introduced" not in note


# The guide


def test_guide_joins_the_course(two):
    app, first, second = two
    text = guide(app)
    assert "2 lessons with notes" in text and "Nothing in it was written by AI" in text
    pod = next(x for x in text.splitlines() if x.startswith("- A **Pod**"))
    assert f"([1. Pods](lesson:{first}) at [00:06](https://learn.test/1?t=6))" in pod
    assert "- Builds on **Pod**" in text
    assert text.count("kubectl apply -f web.yaml") == 1
    assert f"Shown in [1. Pods](lesson:{first}) at [00:02](https://learn.test/1?t=2). Also in [2. Dep" in text
    assert text.count("kind: Deployment") == 1 and "  replicas: 3" in text and "**web.yaml** · Shown in" in text
    assert "Text in this diagram" not in text


def test_every_line_of_a_guide_comes_from_a_note(two):
    app, *_ = two
    said = " ".join(PODS + DEPLOYMENTS)
    course = app.store.courses()[0]["id"]
    built = build_guide("Kubernetes", app.store.notes(course))
    assert built.concepts and all(c.definition.text in said for c in built.concepts)
    assert all(in_order(i.text, said) for items in built.takeaways.values() for i in items)


def test_one_lesson_makes_no_guide_until_asked(app):
    add(app, "Kubernetes", 1, "Pods", PODS)
    course = app.store.courses()[0]["id"]
    assert app.store.guide(course) is None
    app.pipeline.request_guide(course)
    app.pipeline.drain()
    assert "1 lesson with notes" in guide(app)


def test_guide_file_links_to_the_lesson_files(two):
    app, *_ = two
    folder = app.home / "notes" / "Courses" / "Kubernetes"
    text = (folder / "Course guide.md").read_text("utf-8")
    assert "[1. Pods](Lesson%2001%20-%20Pods.md)" in text and "lesson:" not in text.split("---", 2)[2]
    assert len(list((folder / "Attachments").iterdir())) == len({p.name for p in (folder / "Attachments").iterdir()})
    vault = app.home / "vault"
    (vault / ".obsidian").mkdir(parents=True)
    app.config.update({"destination": "obsidian", "obsidian_vault": str(vault)})
    app.pipeline.export(1)
    text = Path(app.pipeline.export_guide(app.store.courses()[0]["id"]).target).read_text("utf-8")
    assert "[[Courses/Kubernetes/Lesson 01 - Pods|1. Pods]]" in text


def test_an_edited_guide_is_left_alone(two):
    app, *_ = two
    course = app.store.courses()[0]["id"]
    app.store.edit_guide(course, "# Mine\n")
    add(app, "Kubernetes", 3, "Services", AWS)
    row = app.store.guide(course)
    assert row["markdown"] == "# Mine\n" and "since you edited" in row["message"]
    app.pipeline.request_guide(course)
    app.pipeline.drain()
    assert "3 lessons" in guide(app)


def test_guide_follows_deleted_and_renamed_lessons(two):
    app, first, second = two
    course = app.store.courses()[0]["id"]
    app.store.delete_lesson(first)
    app.pipeline.course_changed(course)
    app.pipeline.drain()
    assert "1 lesson with notes" in guide(app) and "Pods](lesson:1)" not in guide(app)
    app.store.delete_lesson(second)
    assert app.store.courses() == [] and app.store.guide(course) is None


def test_a_spelling_seen_on_screen_beats_one_that_was_heard():
    heard, seen = Note("a", "rules"), Note("b", "rules")
    from jotalong_core.models import Code

    heard.commands = [Code("kubectl get pods", "bash", 5, "said")]
    seen.commands = [Code("kubectl get pods", "bash", 9, "screen")]
    lessons = [Lesson(i, str(i), "", f"L{i}") for i in (1, 2)]
    [entry] = build_guide("c", list(zip(lessons, (heard, seen), strict=True))).commands["kubectl"]
    assert entry.code.origin == "screen" and entry.place.lesson == 2


def test_program_names():
    assert [program(x) for x in ("sudo apt install x", "FOO=1 ./run.sh", "/usr/bin/env")] == ["apt", "run.sh", "env"]


# Library, search and old databases


def test_library_and_search(two):
    from jotalong_core.course import build_library

    app, first, second = two
    library = build_library(app.store.notes())
    pod = next(x for x in library["concepts"] if x["term"] == "Pod")
    assert pod["explained"][0]["link"] == "https://learn.test/1?t=6"
    apply = next(x for x in library["commands"] if "apply" in x["code"])
    assert [p["lesson"] for p in apply["shown"]] == [first, second]
    assert {"code", "screen"} <= {r["kind"] for r in app.store.find("replicas")}


def test_a_note_survives_storage(two):
    app, _, second = two
    data = app.store.lesson_data(second)
    note = RulesEngine(app.config.all()).generate(data)
    assert Note.from_dict(note.to_dict()) == note
    assert Note.from_dict({"concepts": [], "frame_notes": {"1": "old"}}).visuals == []


def test_guides_that_share_a_folder_have_their_own_names(two):
    app, *_ = two
    app.pipeline.drain()
    app.config.update({"path_template": "Study/{title}"})
    course = app.store.courses()[0]
    old = app.pipeline.export_guide(course["id"]).target
    assert old.endswith(f"{course['name']} - Course guide.md")
    app.config.update({"path_template": "Study/{course}/{title}"})
    new = app.pipeline.export_guide(course["id"]).target
    assert new.endswith("Course guide.md") and course["name"] in new.replace("\\", "/").split("/")
    assert not Path(old).exists()


def test_a_database_of_version_one_is_upgraded(tmp_path):
    import re

    old = re.sub(
        r"CREATE TABLE (?:guide\w*|reviews|exams|corrections|consents|vectors|practised|scores|documents|chapters|chapter_versions|document_exports|timings|numbers|pages) .*?\n\);\n",
        "",
        SCHEMA,
        flags=re.S,
    )
    old = old.replace(", teacher TEXT NOT NULL DEFAULT ''", "")
    db = sqlite3.connect(tmp_path / "jotalong.db")
    db.executescript(
        old
        + "PRAGMA user_version = 1;"
        + "INSERT INTO lessons (id, key, title, url, platform, language, created, updated) VALUES"
        " (1, 'k', 'Old', '', 'x', 'en', '', '');"
        """INSERT INTO notes VALUES (1, 'rules', '{"commands": [{"code": "docker ps -a", "t": 3}]}', '# Old', 0, '');"""
    )
    db.close()
    store = Store(tmp_path)
    assert [r["kind"] for r in store.find("docker")] == ["code"]
    store.queue_guide(store._course_id("New"))
    assert store.rows("PRAGMA user_version")[0]["user_version"] == SCHEMA_VERSION
    assert store.rows("SELECT * FROM reviews") == store.rows("SELECT * FROM exams") == []
