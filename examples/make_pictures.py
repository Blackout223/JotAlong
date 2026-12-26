"""Photograph the dashboard for the documentation.

First keep the app's data:  uv run python examples/make_examples.py model-free --home /tmp/examples
Then take the pictures:     uv run python examples/make_pictures.py /tmp/examples
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
from datetime import date, timedelta
from pathlib import Path

import uvicorn
from jotalong_core import lab, plugins, progress, review, scenarios
from jotalong_core.config import Config, access_token
from jotalong_core.documents.shelf import Shelf
from jotalong_core.exams import BUILT_IN
from jotalong_core.models import Item
from jotalong_core.server import create_app
from jotalong_core.storage import Store
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "tests" / "fixtures"))

import make_video  # noqa: E402

OUT = ROOT / "docs" / "images"
FILES = ROOT / "examples" / "documents"
# File name, page, heading to scroll to, height
PICTURES = [
    ("lesson-note", "#/lesson/1", "", 810),
    ("lesson-commands", "#/lesson/2", "Commands", 700),
    ("lesson-links", "#/lesson/3", "How the ideas connect", 420),
    ("lesson-code", "#/lesson/3", "Code and configuration", 520),
    ("test-yourself", "#/test/course/1", "", 420),
    ("diagram", "#/course/2", "Diagrams", 660),
    ("course-guide", "#/course/1", "", 760),
    ("library-concepts", "#/library/concepts", "", 760),
    ("library-commands", "#/library/commands", "", 700),
    ("search", "#/search/firewall", "", 560),
    ("ask", "#/ask/What is a Pod%3F", "", 780),
    ("map", "#/map/pod", "", 700),
    ("lab", "#/lab/6", "", 1000),
    ("scenario", "#/scenarios/lesson/6", "", 640),
    ("progress", "#/progress", "", 760),
    ("learn", "#/learn/6/108", "", 820),
    ("exam", "#/exam/1", "Services and networking", 560),
    ("mock-exam", "#/mock/1", "", 460),
    ("documents", "#/documents/3", "", 900),
    ("document", "#/document/1", "", 1000),
]

TEACHERS = {"Kubernetes for Developers": "Ana Ruiz", "AWS for Beginners": "Tom Becker"}  # both made up


def practise(store: Store) -> None:
    """Somebody who has begun to practise."""
    for lesson, note in store.notes():
        cards = [q.question for q in note.questions if q.answer]
        for n, question in enumerate(cards[: len(cards) * 2 // 3]):
            for day in (4, 2)[: 1 + (n % 3 > 0)]:
                review.answer(store, lesson.id, question, n % 4 != 3, date.today() - timedelta(days=day))
        found = scenarios.build([(lesson, note)], store.notes(), seed=1)
        for n, q in enumerate(found[: len(found) * 3 // 4]):
            progress.answered(store, lesson.id, q["key"], n % 5 != 4)
        if lesson.id == 6 and (made := lab.build_lab(lesson, note)):
            for step in made.steps[:2]:
                progress.tick(store, lesson.id, step.key, True)


def documents(store: Store, home: Path) -> None:
    """The files in examples/documents, and a handbook in the middle of somebody's work on it."""
    config = Config(home)
    shelf = Shelf(store, config)
    course = {c["name"]: c["id"] for c in store.courses()}
    FILES.mkdir(exist_ok=True)

    def save(document: int, kind: str, name: str) -> Path:
        target = FILES / f"{name}.{kind.replace('markdown', 'md')}"
        plugins.create("formats", kind, config.all()).write(shelf.finished(document), target)
        return target

    book = shelf.make(course["Kubernetes for Developers"], "handbook")
    save(book, "html", "Kubernetes handbook")
    pdf = save(book, "pdf", "Kubernetes handbook")
    save(shelf.make(course["Cyber Security Essentials"], "cheatsheet"), "markdown", "Cyber security cheat sheet")
    if shutil.which("pdftoppm"):
        one_page = ["pdftoppm", "-png", "-r", "80", "-f", "3", "-l", "3", "-singlefile"]
        subprocess.run([*one_page, str(pdf), str(OUT / "document-pdf")], check=True)
    chapters = shelf.view(book)["chapters"]
    shelf.edit(
        chapters[0]["id"],
        "Notes for our team. **Start with Deployments,** and come back to Pods when something breaks.",
    )
    lesson, note = store.notes(course["Kubernetes for Developers"])[-1]
    note.takeaways.append(Item("Keep a rollback command at hand before every rollout.", origin="user"))
    store.run("UPDATE notes SET data = ? WHERE lesson_id = ?", json.dumps(note.to_dict()), lesson.id)


def main(home: Path) -> None:
    store = Store(home)
    for course, teacher in TEACHERS.items():
        store.run(
            "UPDATE lessons SET teacher = ? WHERE course_id = (SELECT id FROM courses WHERE name = ?)", teacher, course
        )
    # The learning page plays the lesson that the tests use too. It is the same script as this example.
    video, _ = make_video.build(Path(os.environ.get("JOTALONG_TEST_MEDIA", ROOT / "tests" / ".media")))
    file = (f"file:{video}", video.as_uri())
    store.run("UPDATE lessons SET key = ?, url = ?, platform = 'file' WHERE title = 'Deployments and Services'", *file)
    if not store.rows("SELECT id FROM exams"):
        cka = BUILT_IN["cka"]
        store.run("INSERT INTO exams (name, source, text) VALUES (?,?,?)", cka["name"], cka["source"], cka["text"])
    practise(store)
    documents(store, home)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(create_app(home, "Without AI", port), port=port, log_level="error"))
    threading.Thread(target=server.run, daemon=True).start()
    while not server.started:
        time.sleep(0.05)
    own = os.environ.get("JOTALONG_TEST_CHROMIUM")
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=own) if own else p.chromium.launch()
        page = browser.new_page(viewport={"width": 1100, "height": 760})
        page.goto(f"http://127.0.0.1:{port}/#token={access_token(home)}")
        page.wait_for_selector(".lessons")
        for name, place, heading, height in PICTURES:
            page.set_viewport_size({"width": 1440 if name == "learn" else 1100, "height": height})
            page.goto(f"http://127.0.0.1:{port}/{place}")
            page.wait_for_timeout(600)
            if heading:
                page.locator("h2, h3", has_text=heading).first.evaluate("e => e.scrollIntoView()")
                page.wait_for_timeout(300)
            else:
                page.evaluate("scrollTo(0, 0)")
            if name == "library-concepts":
                page.get_by_label("Which terms").select_option("several")
            if name == "learn":
                page.wait_for_selector(".stage video")
                page.wait_for_timeout(2500)
            if name == "mock-exam":
                page.get_by_role("button", name="Start").click()
                page.wait_for_selector(".quiz")
            if name == "scenario":
                page.get_by_text("Which command did you run?").or_(page.locator(".quiz")).first.wait_for()
            page.screenshot(path=OUT / f"{name}.png")
            print("wrote", name)
        browser.close()
    server.should_exit = True


if __name__ == "__main__":
    main(Path(sys.argv[1]))
