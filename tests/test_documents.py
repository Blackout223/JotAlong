"""Documents about a course: made on request, renewed chapter by chapter, and never over the person's own words."""

from __future__ import annotations

import re
import zipfile

import pytest
from jotalong_core import plugins
from jotalong_core.documents import Chapter, Finished
from jotalong_core.documents.formats import browser, markdown
from jotalong_core.documents.html import page
from jotalong_core.documents.shelf import VERSIONS, DocumentError, Shelf
from jotalong_core.models import Code, Concept, Item, Lesson, Note, Question, Topic
from test_server import LESSON, client, cues, picture, until  # noqa: F401

KINDS = {"handbook", "cheatsheet", "configuration", "troubleshooting", "architecture", "labs", "revision"}


def note(title: str, *points: str, term: str = "") -> dict:
    return Note(
        title,
        "rules",
        concepts=[Concept(term, Item(f"{term} is what {title} is about.", 3))] if term else [],
        topics=[Topic(title, 0, 60, points=[Item(p, 5) for p in points])],
        commands=[Code("kubectl get pods", "bash", 8, output="web-1   Running")],
        snippets=[Code("kind: Pod\nmetadata:\n  name: web", "yaml", 20, name="pod.yaml")],
        takeaways=[Item(points[0], 5)] if points else [],
        questions=[Question(f"What is {term or title}?", "The answer.", 3)],
    ).to_dict()


def write(app, number: int, title: str, *points: str, term: str = "") -> int:
    lesson = app.lesson(key=f"demo:{number}", number=number, title=title)
    app.store.save_note(lesson, "rules", note(title, *points, term=term), f"# {title}\n\n" + "\n".join(points))
    return lesson


@pytest.fixture
def course(app):
    write(app, 1, "Pods", "A Pod holds containers.", term="Pod")
    write(app, 2, "Services", "A Service gives Pods one address.", term="Service")
    app.shelf = Shelf(app.store, app.config)
    app.course = app.store.courses()[0]["id"]
    return app


def by_key(shelf, number) -> dict[str, dict]:
    return {c["key"]: c for c in shelf.view(number)["chapters"]}


def lesson_key(app, title: str) -> str:
    return next(f"lesson:{x['id']}" for x in app.store.lessons() if x["title"] == title)


def test_every_kind_is_made_from_the_same_notes_and_says_the_same_twice(course):
    assert set(course.shelf.kinds()) == KINDS
    for kind in KINDS:
        try:
            number = course.shelf.make(course.course, kind)
        except DocumentError as error:
            assert "hold nothing" in str(error), kind  # better than an empty document
            continue
        seen = course.shelf.view(number)
        assert seen["chapters"], kind
        assert not seen["new"] and {c["state"] for c in seen["chapters"]} == {"fresh"}, kind
        assert course.shelf.make(course.course, kind) == number, "a second time only finds it"
    assert {d["kind"] for d in course.shelf.all()} >= {"handbook", "cheatsheet", "configuration", "revision"}


def test_one_chapter_is_renewed_while_the_edits_in_the_others_stay(course):
    shelf = course.shelf
    number = shelf.make(course.course, "handbook")
    pods, services = lesson_key(course, "Pods"), lesson_key(course, "Services")
    shelf.edit(by_key(shelf, number)[pods]["id"], "My own words about Pods.")
    write(course, 1, "Pods", "A Pod is the smallest unit.", term="Pod")
    write(course, 2, "Services", "A Service finds Pods by their labels.", term="Service")
    now = by_key(shelf, number)
    assert (now[pods]["state"], now[pods]["edited"]) == ("changed", True)
    assert (now[services]["state"], now[services]["edited"]) == ("changed", False)

    shelf.renew(now[services]["id"])
    after = by_key(shelf, number)
    assert "by their labels" in after[services]["text"] and after[services]["state"] == "fresh"
    assert after[pods]["text"] == "My own words about Pods."
    with pytest.raises(DocumentError, match="You changed this chapter"):
        shelf.renew(after[pods]["id"])
    assert by_key(shelf, number)[pods]["text"] == "My own words about Pods."

    shelf.renew(after[pods]["id"], replace=True)
    assert "smallest unit" in by_key(shelf, number)[pods]["text"]
    earlier = shelf.versions(after[pods]["id"])
    assert earlier[0]["text"] == "My own words about Pods." and earlier[0]["edited"]
    shelf.go_back(after[pods]["id"], earlier[0]["id"])
    assert by_key(shelf, number)[pods]["text"] == "My own words about Pods."
    assert "smallest unit" in shelf.versions(after[pods]["id"])[0]["text"], "going back loses nothing either"


def test_bringing_a_document_up_to_date_adds_drops_and_keeps(course):
    shelf = course.shelf
    number = shelf.make(course.course, "handbook")
    pods, services = lesson_key(course, "Pods"), lesson_key(course, "Services")
    shelf.edit(by_key(shelf, number)[pods]["id"], "Mine.")
    for title in ("Pods", "Services"):
        course.store.delete_lesson(int(lesson_key(course, title).split(":")[1]))
    write(course, 3, "Volumes", "A volume keeps files.", term="Volume")
    seen = shelf.view(number)
    assert {c["state"] for c in seen["chapters"] if c["key"] in (pods, services)} == {"gone"}
    volumes = lesson_key(course, "Volumes")
    assert volumes in {c["key"] for c in seen["new"]}
    done = shelf.catch_up(number)
    after = by_key(shelf, number)
    assert after[pods]["text"] == "Mine." and services not in after and volumes in after
    assert done["kept"] >= 1 and done["added"] >= 1 and done["removed"] >= 1
    assert list(after)[-1] == pods, "what no lesson has any more stands last"


def test_times_can_be_switched_for_a_whole_document(course):
    number = course.shelf.make(course.course, "handbook")
    text = "".join(c["text"] for c in course.shelf.view(number)["chapters"])
    assert "00:05" not in text
    course.shelf.catch_up(number, times=True)
    assert "00:0" in "".join(c["text"] for c in course.shelf.view(number)["chapters"])
    assert course.shelf.view(number)["timestamps"]


def test_only_so_many_versions_are_kept(course):
    chapter = course.shelf.view(course.shelf.make(course.course, "handbook"))["chapters"][0]["id"]
    for n in range(VERSIONS + 5):
        course.shelf.edit(chapter, f"Text {n}")
    kept = course.shelf.versions(chapter)
    assert len(kept) == VERSIONS and kept[0]["text"] == f"Text {VERSIONS + 3}"


def test_a_course_without_lessons_stays_while_the_person_changed_its_document(course):
    number = course.shelf.make(course.course, "handbook")
    course.shelf.edit(course.shelf.view(number)["chapters"][0]["id"], "Mine.")
    for x in course.store.lessons():
        course.store.delete_lesson(x["id"])
    assert course.shelf.view(number)["chapters"]
    course.shelf.delete(number)
    assert course.store.courses() == []


def test_a_document_whose_plugin_is_gone_can_still_be_read(course, monkeypatch):
    number = course.shelf.make(course.course, "handbook")
    real = plugins.load
    monkeypatch.setattr(plugins, "load", lambda group: {} if group == "documents" else real(group))
    seen = course.shelf.view(number)
    assert seen["chapters"] and "no kind of document called handbook" in seen["problem"]
    assert course.shelf.finished(number).chapters


def test_text_of_a_lesson_cannot_become_part_of_the_web_page():
    bad = "<script>alert(1)</script> <img src=x onerror=alert(1)> [here](javascript:alert(1)) `<b>`"
    text = f"{bad}\n\n```html\n</code></pre><script>alert(2)</script>\n```\n\n> [!note] <i>x</i>\n> <u>y</u>\n\n| <s>a</s> |\n| --- |\n| <s>b</s> |"
    made = page(Finished("</title><script>alert(3)</script>", [Chapter("a", "<svg onload=alert(4)>", text)], {}, {}))
    body = made[made.index("<body") :]
    for tag in ("<script", "<img", "<svg", "<b>", "<i>", "<u>", "<s>", 'href="javascript'):
        assert tag not in body.lower(), tag
    assert "<script" not in made.lower()
    assert "Content-Security-Policy" in made and "default-src 'none'" in made


def test_markdown_for_other_programs_has_working_links():
    lesson = Lesson(1, "k", "https://learn.test/a (1)", "Pods")
    local = Lesson(2, "f", "file:///C:/secret/video.mp4", "Mine")
    made = Finished(
        "Kubernetes",
        [Chapter("a", "One", "See [Pods](lesson:1), [Mine](lesson:2).\n\n![x](frame:9)")],
        {},
        {1: lesson, 2: local},
    )
    text = markdown(made)
    assert "[Pods](https://learn.test/a%20%281%29)" in text
    assert "secret" not in text and "frame:" not in text and "lesson:" not in text


def test_a_zip_file_stays_in_its_folder(tmp_path):
    names = ["../../evil.sh", "/etc/passwd", "C:\\Windows\\x.bat", "a/../../b.txt", "ok/main.tf"]
    made = Finished("Course: ../x", [Chapter("a", "A", "Text")], {}, {}, {n: "x" for n in names})
    plugins.create("formats", "zip", {}).write(made, tmp_path / "x.zip")
    with zipfile.ZipFile(tmp_path / "x.zip") as data:
        inside = data.namelist()
    root = inside[0].split("/")[0]
    assert all(n.startswith(f"{root}/") and ".." not in n.split("/") and "\\" not in n and ":" not in n for n in inside)
    assert any(n.endswith("files/ok/main.tf") for n in inside)


@pytest.mark.skipif(not browser(), reason="needs a browser")
def test_a_pdf_is_printed_by_the_browser_that_is_there(tmp_path):
    made = Finished("Kubernetes", [Chapter("a", "Pods", "A **Pod** holds containers.")], {}, {})
    plugins.create("formats", "pdf", {}).write(made, tmp_path / "x.pdf")
    data = (tmp_path / "x.pdf").read_bytes()
    assert data.startswith(b"%PDF") and len(data) > 3000


def test_without_a_browser_it_says_what_to_do(monkeypatch):
    monkeypatch.setenv("JOTALONG_BROWSER", "/nowhere")
    ok, message = plugins.load("formats")["pdf"].available()
    assert not ok and "Print the HTML file instead" in message


def lesson_with_note(client):  # noqa: F811
    lesson = client.post("/api/capture/lesson", json=LESSON).json()["id"]
    client.post(f"/api/capture/{lesson}/cues", json=cues())
    client.post(f"/api/capture/{lesson}/progress", json={"ranges": [[0, 60]]})
    client.post(f"/api/capture/{lesson}/frame?t=5", content=picture())
    client.post(f"/api/capture/{lesson}/finish")
    assert until(client, lesson, "done", "failed") == "done"
    return lesson


def test_documents_over_the_api_and_into_the_notes_folder_only_on_request(client, tmp_path):  # noqa: F811
    lesson = lesson_with_note(client)
    course_id = client.get("/api/courses").json()[0]["id"]
    before = {p for p in (tmp_path / "notes").rglob("*") if p.is_file()}
    known = client.get("/api/documents").json()
    assert {k["name"] for k in known["kinds"]} == KINDS
    made = client.post("/api/documents", json={"course": course_id, "kind": "handbook"})
    assert made.status_code == 200
    number = made.json()["id"]
    seen = client.get(f"/api/documents/{number}").json()
    client.put(f"/api/chapters/{seen['chapters'][0]['id']}", json={"markdown": "Changed by me."})
    client.post(f"/api/documents/{number}/update")
    assert client.get(f"/api/documents/{number}").json()["chapters"][0]["text"] == "Changed by me."
    assert {p for p in (tmp_path / "notes").rglob("*") if p.is_file()} == before, "nothing is saved by itself"

    page_file = client.get(f"/api/documents/{number}/file/html")
    assert "attachment" in page_file.headers["content-disposition"] and "Changed by me." in page_file.text
    assert "Pods" in client.get(f"/api/lessons/{lesson}/file/markdown").text
    assert client.get(f"/api/documents/{number}/file/nothing").status_code == 404
    assert client.get("/api/documents/999").status_code == 404
    assert client.post("/api/documents", json={"course": course_id, "kind": "poem"}).status_code in (404, 409, 422)

    assert client.post(f"/api/documents/{number}/export").json()["status"] == "written"
    new = {p for p in (tmp_path / "notes").rglob("*.md")} - before
    assert len(new) == 1 and "Changed by me." in new.pop().read_text("utf-8")
    assert client.delete(f"/api/documents/{number}").status_code == 200
    assert client.get("/api/documents").json()["documents"] == []


def test_the_look_of_a_page_needs_nothing_from_the_internet():
    made = page(Finished("K", [Chapter("a", "A", "[x](https://example.com)")], {}, {}))
    without_links = re.sub(r'<a [^>]*href="[^"]*"', "", made)
    assert "http" not in without_links.replace("http-equiv", "")


def test_a_number_is_never_given_to_a_second_lesson(app):
    first = app.lesson(key="a")
    app.store.delete_lesson(first)
    assert app.lesson(key="b") > first
