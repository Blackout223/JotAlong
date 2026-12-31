"""Notes of a web page that somebody reads, such as the tasks of a room. All text here is made up."""

import re
import time

import pytest
from jotalong_ai.engine import AiEngine
from jotalong_basic.page import page_code, page_terms
from jotalong_core.config import DEFAULTS
from jotalong_core.models import Block, LessonData
from jotalong_core.timeline import page_cues, to_sentences
from test_ai_engine import FakeProvider, fake  # noqa: F401
from test_server import client, cues  # noqa: F401

RAW = [
    ("text", "Before anyone tests a network, they need to know what is on it. This is called enumeration."),
    ("heading", "What a port is"),
    ("text", "A port is a numbered door on a machine, and each network service listens behind one of them."),
    ("text", "A port can be in one of these states:"),
    ("item", "Open: a program accepts connections on this port."),
    ("item", "Filtered: a firewall drops the packets, so the scanner cannot tell"),
    ("heading", "Scanning with Nmap"),
    ("text", "Nmap is a scanner that sends packets to a range of ports and reports which ones answer."),
    ("text", "You should always have written permission before you scan a machine that is not yours."),
    ("code", "student@lab:~$ nmap -sV 10.0.0.5\n22/tcp open  ssh\n80/tcp open  http\nstudent@lab:~$ nmap -p- 10.0.0.5"),
    ("text", "Payloads such as <script>alert(1)</script> are text here, and they must stay text in a note."),
    ("heading", "Automating it"),
    ("text", "A short script can check one port, which is useful where you cannot install anything at all."),
    ("code", "import socket\n\ns = socket.socket()\nprint(s.connect_ex(('10.0.0.5', 80)))"),
]
TASK = {"key": "x/room#task=2", "url": "https://room.test/x", "title": "Open Doors", "course": "Scanning", "number": 2}


def blocks(raw=RAW) -> list[Block]:
    out, t = [], 0.0
    for kind, text in raw:
        out.append(Block(kind, text, round(t, 1)))
        t += len(text.split()) * 0.4
    return out


def sent(raw=RAW) -> dict:
    return {"blocks": [{"kind": b.kind, "text": b.text, "t": b.t} for b in blocks(raw)]}


def read(app, raw=RAW, **info) -> int:
    lesson = app.lesson(**{**TASK, "reading": True, **info})
    app.store.set_page(lesson, blocks(raw))
    app.pipeline.write_note(lesson)
    return lesson


def test_a_page_becomes_a_note_like_that_of_a_video(make_app):
    app = make_app(timestamps=True)
    note = app.store.note(read(app))["markdown"]
    assert note.startswith("# Open Doors\n\nScanning\n\n## Summary\n\nBefore anyone tests a network")
    titles = re.findall(r"^## (.+)$", note, re.M)
    assert titles.index("What a port is") < titles.index("Scanning with Nmap") < titles.index("Automating it")
    assert "- **Filtered**: A firewall drops the packets" in note
    assert "```bash\nnmap -sV 10.0.0.5\nnmap -p- 10.0.0.5\n```" in note and "> 22/tcp open  ssh\n" in note
    assert note.index("nmap -sV") < note.index("nmap -p-") < note.index("```python\nimport socket\n\ns = ")
    assert "\\<script>alert(1)\\</script>" in note
    assert "## Test yourself" in note
    assert not re.search(r"\d\d:\d\d|video|instructor|audio|captions|No screenshots", note), note
    assert app.notes()[0].name == "Lesson 02 - Open Doors.md"


def test_the_guide_and_the_answers_have_no_times_either(make_app):
    from jotalong_core.ask import find, to_dicts

    app = make_app(timestamps=True)
    lesson = read(app)
    course = app.store.course_of(lesson)
    app.store.queue_guide(course)
    app.pipeline._next_guide()
    guide = app.store.guide(course)["markdown"]
    assert "nmap -sV 10.0.0.5" in guide and not re.search(r"\d\d:\d\d", guide)
    found = to_dicts(find(app.store, "What is a port?"))
    assert found and all(x["t"] is None and not x["link"] for x in found)
    assert {x["t"] for x in app.store.find("scanner")} == {None}


def test_a_very_short_task_says_why_there_is_no_note(app):
    from jotalong_core.pipeline import NoteError

    with pytest.raises(NoteError, match="too little text"):
        read(app, [("text", "Press the green button to start.")])


@pytest.mark.parametrize(
    ("line", "command"),
    [
        ("$ ls -la", "ls -la"),
        ("root@box:/tmp# whoami", "whoami"),
        ("[me@box ~]$ id", "id"),
        ("└─$ gobuster dir -u http://x", "gobuster dir -u http://x"),
        (r"C:\Users\me> dir", "dir"),
        (r"PS C:\Users\me> Get-Process", "Get-Process"),
        ("msf6 exploit(multi/handler) > run", "run"),
        ("curl http://10.0.0.5/robots.txt", "curl http://10.0.0.5/robots.txt"),
    ],
)
def test_commands_are_known_by_their_prompt(line, command):
    commands, snippets = page_code([Block("code", line, 0)])
    assert [c.code for c in commands] == [command] and not snippets


def test_code_that_is_no_command_stays_whole():
    text = "# a comment\n<form>\n    <input name='q'>\n</form>"
    commands, [snippet] = page_code([Block("code", text, 0, lang="html")])
    assert (commands, snippet.code, snippet.lang) == ([], text, "html")
    [command], _ = page_code([Block("code", "$ nmap -sV \\\n  10.0.0.5\nPORT", 0)])
    assert (command.code, command.output) == ("nmap -sV \\\n  10.0.0.5", "PORT")


def test_a_note_or_a_step_is_no_term():
    page = blocks([("item", "Note: this machine takes a minute to start"), ("item", "Step 1: start the machine first")])
    assert page_terms(page)[0] == []


def test_sentences_end_with_their_paragraph():
    texts = [
        s.text for s in to_sentences(page_cues(blocks([("text", "It has three parts:"), ("item", "a first part")])))
    ]
    assert texts == ["It has three parts:", "A first part."]


def test_the_model_reads_the_page_and_the_headings_stay(app, fake):  # noqa: F811
    lesson = app.store.lesson(app.lesson(**TASK, reading=True))
    long = [(kind, text if kind != "text" else f"{text} " * 7) for kind, text in RAW]
    page = blocks(long)
    note = AiEngine(dict(DEFAULTS)).generate(LessonData(lesson, page_cues(page), page=page))
    assert [t.title for t in note.topics] == ["Introduction", "What a port is", "Scanning with Nmap", "Automating it"]
    assert "What the web page says:" in FakeProvider.prompts[0] and "What was said" not in FakeProvider.prompts[0]
    assert "nmap -sV 10.0.0.5" in FakeProvider.prompts[2] and "nmap" not in FakeProvider.prompts[1]
    assert [c.code for c in note.commands][:2] == ["nmap -sV 10.0.0.5", "nmap -p- 10.0.0.5"]


def test_capturing_a_page(client):  # noqa: F811
    lesson = client.post("/api/capture/lesson", json={**TASK, "reading": True}).json()["id"]
    at = f"/api/capture/{lesson}"
    assert client.post(f"{at}/page", json=sent()).json() == {"changed": True}
    state = lambda: client.get(f"/api/lessons/{lesson}").json()["lesson"]["state"]  # noqa: E731

    def finish():
        client.post(f"{at}/finish")
        end = time.monotonic() + 20
        while state() != "done" and time.monotonic() < end:
            time.sleep(0.05)
        assert state() == "done"

    finish()
    # Opening the page again is no reason to write the note again. New text is, and so is a note of your own.
    client.post("/api/capture/lesson", json={**TASK, "reading": True})
    assert client.post(f"{at}/page", json=sent()).json() == {"changed": False}
    assert state() == "done"
    assert client.post(f"{at}/page", json=sent([*RAW, ("text", "One more line.")])).json() == {"changed": True}
    assert state() == "watching"
    finish()
    client.post(f"{at}/mark", json={"t": 1, "kind": "note", "text": "Try it"})
    assert state() == "watching"
    assert client.get(f"/api/lessons/{lesson}/lab").json()["lesson"]["reading"] is True
    client.post("/api/pause", json={"paused": True})
    assert client.post(f"{at}/page", json=sent()).status_code == 409


def test_a_video_takes_no_page(client):  # noqa: F811
    video = client.post("/api/capture/lesson", json={**TASK, "key": "video"}).json()["id"]
    assert client.post(f"/api/capture/{video}/page", json=sent()).status_code == 422
    assert client.post(f"/api/capture/{video}/cues", json=cues()).json()["added"]
    assert client.get("/api/lessons").json()[0]["reading"] == 0


def test_a_room_is_one_note_with_its_tasks_in_order(client):  # noqa: F811
    lesson = client.post(
        "/api/capture/lesson", json={**TASK, "key": "x/r#read", "title": "Doors", "reading": True}
    ).json()
    at = f"/api/capture/{lesson['id']}/page"

    def task(number, name, raw):
        body = sent(raw)
        for block in body["blocks"]:
            block["t"] += number * 5000
        return client.post(at, json={**body, "number": number, "task": name}).json()["changed"]

    second = [("text", "A firewall decides which packets may pass, and it drops the others without an answer.")]
    assert task(2, "Walls", second) and task(1, "Open doors", RAW)
    assert not task(2, "Walls", second), "nothing new"
    store = client.app.state.pipeline.store
    assert [b.number for b in store.page(lesson["id"])] == [1] * len(RAW) + [2]
    client.app.state.pipeline.write_note(lesson["id"])
    note = store.note(lesson["id"])["markdown"]
    heads = [x for x in re.findall(r"^#+ .+$", note, re.M) if x not in ("## Summary", "## Must remember")]
    assert heads[:6] == [
        "# Doors",
        "## Open doors",
        "### What a port is",
        "### Scanning with Nmap",
        "### Automating it",
        "## Walls",
    ]
    assert note.index("nmap -sV") < note.index("## Walls")


def test_the_model_never_joins_two_tasks(app, fake):  # noqa: F811
    from dataclasses import replace

    lesson = app.store.lesson(app.lesson(**TASK, reading=True))
    page = [replace(b, number=1, task="Doors") for b in blocks(RAW[:3])]
    page += [replace(b, t=b.t + 5000, number=2, task="Tools") for b in blocks(RAW[6:9])]
    note = AiEngine(dict(DEFAULTS)).generate(LessonData(lesson, page_cues(page), page=page))
    assert [t.task for t in note.topics] == ["Doors", "Tools"]
