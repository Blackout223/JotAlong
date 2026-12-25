"""Photograph the dashboard for the documentation.

First keep the app's data:  uv run python examples/make_examples.py model-free --home /tmp/examples
Then take the pictures:     uv run python examples/make_pictures.py /tmp/examples
"""

from __future__ import annotations

import os
import socket
import sys
import threading
import time
from pathlib import Path

import uvicorn
from jotalong_core.config import access_token
from jotalong_core.exams import BUILT_IN
from jotalong_core.server import create_app
from jotalong_core.storage import Store
from playwright.sync_api import sync_playwright

OUT = Path(__file__).parent.parent / "docs" / "images"
# File name, page, heading to scroll to, height
PICTURES = [
    ("lesson-note", "#/lesson/1", "", 810),
    ("lesson-commands", "#/lesson/2", "Commands", 700),
    ("lesson-links", "#/lesson/3", "How the ideas connect", 420),
    ("lesson-code", "#/lesson/3", "Code and configuration", 520),
    ("test-yourself", "#/test/course/1", "", 420),
    ("diagram", "#/course/2", "Diagrams", 660),
    ("course-guide", "#/course/1", "", 760),
    ("library-concepts", "#/library/concepts", "", 700),
    ("library-commands", "#/library/commands", "", 700),
    ("search", "#/search/firewall", "", 560),
    ("ask", "#/ask/What is the difference between a threat and a vulnerability?", "", 600),
    ("exam", "#/exam/1", "Services and networking", 560),
    ("mock-exam", "#/mock/1", "", 460),
]


def main(home: Path) -> None:
    store = Store(home)
    if not store.rows("SELECT id FROM exams"):
        cka = BUILT_IN["cka"]
        store.run("INSERT INTO exams (name, source, text) VALUES (?,?,?)", cka["name"], cka["source"], cka["text"])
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
            page.set_viewport_size({"width": 1100, "height": height})
            page.goto(f"http://127.0.0.1:{port}/{place}")
            page.wait_for_timeout(600)
            if heading:
                page.locator("h2, h3", has_text=heading).first.evaluate("e => e.scrollIntoView()")
                page.wait_for_timeout(300)
            else:
                page.evaluate("scrollTo(0, 0)")
            if name == "mock-exam":
                page.get_by_role("button", name="Start").click()
                page.wait_for_selector(".quiz")
            page.screenshot(path=OUT / f"{name}.png")
            print("wrote", name)
        browser.close()
    server.should_exit = True


if __name__ == "__main__":
    main(Path(sys.argv[1]))
