"""Tables that compare, questions to the notes, practice tasks and the page beside the video."""

from __future__ import annotations

import json

import pytest
from jotalong_ai.engine import AiEngine, _not_shown, _read_comparison
from jotalong_ai.grounding import Source
from jotalong_ai.providers import ProviderError
from jotalong_basic.compare import find_comparisons
from jotalong_core import ask, plugins
from jotalong_core.config import DEFAULTS
from jotalong_core.models import Comparison, Concept, Cue, Item, Lesson, LessonData, Note, Practice, Topic
from jotalong_core.pipeline import NoteError
from jotalong_core.render import Renderer
from jotalong_core.templates import BUILT_IN, Template
from jotalong_core.timeline import Sentence
from test_ai_engine import FakeProvider, fake  # noqa: F401
from test_server import LESSON, TALK, client, cues, until  # noqa: F401

SERVICES = [
    "A ClusterIP service gives the application an address inside the cluster.",
    "A NodePort service opens the same port on every node of the cluster.",
    "It is reached from outside the cluster through the address of any node.",
    "A LoadBalancer service asks the cloud for a load balancer with a public address.",
]


def concepts(**named):
    return [Concept(k.replace("_", " "), Item(v, n)) for n, (k, v) in enumerate(named.items())]


KEYS = concepts(
    Symmetric_encryption="Symmetric encryption uses one key for both directions.",
    Asymmetric_encryption="Asymmetric encryption uses a public and a private key.",
    Hashing="Hashing turns data into a value of fixed length.",
)


def show(note, short=True, times=False, template=BUILT_IN["study"]):
    lesson = Lesson(1, "k", "https://learn.test/1", "Keys")
    return Renderer(LessonData(lesson, []), note, template, short=short, times=times).render()


# Tables


def test_kinds_of_one_thing_and_things_that_are_contrasted_are_compared():
    assert [c.things for c in find_comparisons("Keys", [], KEYS)] == [["Symmetric encryption", "Asymmetric encryption"]]
    ports = concepts(
        NodePort="NodePort opens a port on every node.", LoadBalancer="It gets a public address in a cloud."
    )
    assert find_comparisons("Services", ["A NodePort and a LoadBalancer both work."], ports) == []
    assert find_comparisons("NodePort vs LoadBalancer", [], ports)[0].things == ["NodePort", "LoadBalancer"]
    said = "What is the difference between a LoadBalancer and a NodePort?"
    assert find_comparisons("Services", [said], ports)[0].things == ["NodePort", "LoadBalancer"]
    kinds = find_comparisons("Services", ["There are two types of service, NodePort and LoadBalancer."], ports)
    assert kinds[0].things == ["NodePort", "LoadBalancer"]
    groups = concepts(Security_group="A list of rules for traffic.", Node_group="A set of machines of one type.")
    assert find_comparisons("EKS", [], groups) == []


def test_a_table_replaces_the_definitions_it_shows():
    note = Note("Keys", "rules", concepts=KEYS, comparisons=find_comparisons("Keys", [], KEYS))
    text = show(note)
    assert "## Side by side\n\n|  | What it is |\n| --- | --- |\n| **Symmetric encryption** |" in text
    assert text.count("uses one key") == 1 and "- **Hashing** turns data" in text
    without = show(note, template=Template("own", "", ["concepts"]))
    assert "uses one key" in without and "|" not in without.split("## ", 1)[1]


def test_a_sign_in_a_cell_does_not_break_the_table():
    note = Note("Keys", "ai", comparisons=[Comparison(["A", "B"], [["Command", "ls | wc", "one\ntwo"]])])
    assert "| **Command** | ls \\| wc | one two |" in show(note)


def test_a_model_can_only_fill_a_table_with_what_was_said_about_each_thing():
    source = Source([Sentence(s, n, n + 1) for n, s in enumerate(SERVICES)])
    note = Note("Services", "ai")
    note.concepts = concepts(ClusterIP=SERVICES[0], NodePort=SERVICES[1], LoadBalancer=SERVICES[3])
    things = ["ClusterIP", "NodePort", "LoadBalancer"]

    def row(aspect, *cells):
        return {"aspect": aspect, **{f"column_{n}": c for n, c in enumerate(cells, 1)}}

    rows = [
        row("gives", "address inside the cluster", "port on every node", "public address"),
        row("opened", "", "the same port on every node", "public address from the cloud"),
        row("Mixed up", "port on every node", "address inside the cluster", "asks for a node"),
        row("Invented", "free", "costs 5 dollars", "costs 20 dollars"),
    ]
    table = _read_comparison({"rows": rows}, things, note, source)
    assert [r[0] for r in table.rows] == ["Gives", "Opened"] and table.rows[1][1] == ""
    assert _read_comparison({"rows": rows[:1]}, things, note, source) is None, "one row says little"
    assert _read_comparison({"rows": []}, things, note, source) is None


def test_the_model_compares_what_the_lesson_contrasts(fake):  # noqa: F811
    said = [
        "Symmetric encryption uses one key and it is fast, so it is used for whole disks.",
        "Asymmetric encryption uses two keys, a public key and a private key.",
        "Asymmetric encryption is slow, so it is used for small messages.",
        "Browsers use asymmetric encryption first and symmetric encryption after that.",
    ]
    data = LessonData(
        Lesson(1, "k", "u", "Symmetric vs asymmetric encryption"), [Cue(n, n + 1, s) for n, s in enumerate(said)]
    )
    cells = [("Keys", "one key", "two keys, public and private"), ("Speed", "fast", "slow")]
    fake.answers = [{"rows": [{"aspect": a, "column_1": x, "column_2": y} for a, x, y in cells]}]
    source = Source([Sentence(s, n, n + 1) for n, s in enumerate(said)])
    note, rules = (
        Note(data.lesson.title, "ai"),
        Note("", "rules", keywords=["symmetric encryption", "asymmetric encryption"]),
    )
    engine()._compare(FakeProvider({}), data, note, source, rules)
    assert note.comparisons == [Comparison(["Symmetric encryption", "Asymmetric encryption"], [list(c) for c in cells])]


# Questions to the notes


def lesson_with_note(app, key, title, note, said=()):
    lesson = app.lesson(key=key, title=title)
    app.store.add_cues(lesson, [Cue(n * 6, n * 6 + 5, s) for n, s in enumerate(said)])
    app.store.save_note(lesson, "rules", note.to_dict(), "")
    return lesson


@pytest.fixture
def library(app):
    services = Note("Services", "rules", concepts=concepts(NodePort=SERVICES[1], LoadBalancer=SERVICES[3]))
    keys = Note("Keys", "rules", concepts=KEYS)
    keys.topics = [
        Topic("Keys", 0, 9, None, [Item("Vishing", 3, "screen"), Item("done over the phone", 3, "screen", 1)])
    ]
    return (
        app,
        lesson_with_note(app, "a", "Service types", services, SERVICES),
        lesson_with_note(
            app, "b", "Encryption", keys, ["Rotate every encryption key once a year to limit the damage."]
        ),
    )


def test_a_question_finds_the_right_part(library):
    app, services, keys = library
    first = ask.find(app.store, "What is hashing?")[0]
    assert (first.lesson, first.kind, first.t) == (keys, "concept", 2)
    both = ask.find(app.store, "What is the difference between a NodePort and a LoadBalancer?")
    assert {p.text for p in both[:2]} == {SERVICES[1], SERVICES[3]}
    assert ask.find(app.store, "How is vishing done?")[0].text == "Vishing: done over the phone"
    assert ask.find(app.store, "se")[0].text == KEYS[0].definition.text, "by its initials"
    said = ask.find(app.store, "How often should I rotate encryption keys?")
    assert "once a year" in said[0].text and said[0].kind == "said"


def test_a_question_about_something_else_finds_nothing(library):
    for question in ("How do I bake sourdough bread?", "???", "What is it?", 'a" OR b*'):
        assert ask.find(library[0].store, question) == []


def engine():
    return AiEngine({**DEFAULTS, "engine": "ai"})


def test_an_answer_is_checked_against_the_notes(fake):  # noqa: F811
    fake.answers = [
        {
            "covered": True,
            "reply": "A NodePort opens a port on every node [2]. It costs 40 dollars.",
            "taken_from": [2, 9],
        }
    ]
    answer, used = engine().answer("What is a NodePort?", SERVICES)
    assert answer == "A NodePort opens a port on every node." and used == [2]
    assert "[2] A NodePort service" in fake.prompts[-1]
    fake.answers = [{"covered": False, "reply": "I think it is a port.", "taken_from": []}]
    assert engine().answer("What is a NodePort?", SERVICES) == ("", [])
    fake.answers = [ValueError("not JSON")]
    assert engine().answer("What is a NodePort?", SERVICES) == ("", [])


def test_a_model_that_is_not_there_is_told(fake):  # noqa: F811
    fake.ready = (False, "Install Ollama and start it.")
    with pytest.raises(ProviderError, match="Install Ollama"):
        engine().answer("What?", SERVICES)


def test_asking_over_the_web_without_a_model(client):  # noqa: F811
    lesson = client.post("/api/capture/lesson", json=LESSON).json()["id"]
    client.post(f"/api/capture/{lesson}/cues", json=cues())
    client.post(f"/api/lessons/{lesson}/write")
    until(client, lesson, "done")
    reply = client.post("/api/ask", json={"question": "What is a Pod?", "answer": True}).json()
    assert "smallest unit" in reply["found"][0]["text"] and reply["found"][0]["lesson"] == lesson
    assert reply["answer"] == "" and client.get("/api/status").json()["ai"] is False
    assert client.post("/api/ask", json={"question": ""}).status_code == 422


# Practice

TASK = {
    "aim": "Create your first Pod",
    "bring": "A test cluster",
    "steps": ["1. Run `kubectl get pods`.", "Step 2: Run `kubectl delete pod web --now`.", "Look at `Pod`."],
    "success": "The Pod is gone.",
    "undo": "",
    "will_cost_money": False,
}


@pytest.fixture
def with_ai(make_app, monkeypatch):
    app = make_app(engine="ai")
    lesson = app.lesson()
    app.store.add_cues(lesson, [Cue(i * 6, i * 6 + 5, t) for i, t in enumerate([*TALK, "Type kubectl get pods here."])])
    real = plugins.load
    monkeypatch.setattr(plugins, "load", lambda g: {"ollama": FakeProvider} if g == "providers" else real(g))
    monkeypatch.setattr(FakeProvider, "answers", [])
    monkeypatch.setattr(FakeProvider, "ready", (True, ""))
    app.pipeline.request_note(lesson)
    app.pipeline.drain()
    return app, lesson


def test_a_practice_task_joins_the_note_and_stays(with_ai):
    app, lesson = with_ai
    FakeProvider.answers = [TASK]
    app.pipeline.practice(lesson)
    text = app.store.note(lesson)["markdown"]
    task = text.split("## Practice\n\n")[1]
    assert "Suggested by AI" in task and "1. Run `kubectl get pods`.\n2. Run `kubectl delete" in task
    assert "check them first:* `kubectl delete pod web --now`" in task, "the lesson never showed this command"
    assert "## Practice" in app.notes()[0].read_text("utf-8")
    app.pipeline.request_note(lesson)
    app.pipeline.drain()
    assert "Create your first Pod" in app.store.note(lesson)["markdown"], "written again, the task is still there"
    app.pipeline.restyle(lesson, "full", False)
    assert "Create your first Pod" in app.store.note(lesson)["markdown"]


def test_scenarios_of_a_model_have_to_come_from_the_lesson(with_ai):
    app, lesson = with_ai
    good = {
        "situation": "Two containers have to reach each other on one address. Where do you put them?",
        "right": "In one Pod",
        "wrong": ["In two Pods", "On two nodes", "In two clusters"],
        "fact": "Containers in one Pod share the same network address.",
    }
    FakeProvider.answers = [
        {
            "scenarios": [
                good,
                {**good, "right": "Run `kubectl heal pods`", "situation": "What helps?"},
                {**good, "fact": "Penguins migrate south during winter storms.", "situation": "And now?"},
                {**good, "wrong": ["In one pod", "x"], "situation": "Which one?"},
                {**good, "situation": "Where do two containers have the same address?"},
            ]
        },
        {"answers": [1, 3]},  # In one Pod, In two clusters, In two Pods, On two nodes
    ]
    app.store.edit_note(lesson, "# Mine")
    assert app.pipeline.scenarios(lesson) == 1, (
        "what the lesson does not support, or the model cannot answer itself, is left out"
    )
    note = app.store.note(lesson)
    assert note["markdown"] == "# Mine" and note["edited"], "they are kept beside the note"
    assert note["data"]["scenarios"][0]["options"][0] == "In one Pod"
    FakeProvider.answers = [{"scenarios": [{**good, "fact": "Penguins."}]}]
    with pytest.raises(NoteError, match="Try again"):
        app.pipeline.scenarios(lesson)
    assert len(app.store.note(lesson)["data"]["scenarios"]) == 1
    app.pipeline.request_note(lesson)
    app.pipeline.drain()
    assert len(app.store.note(lesson)["data"]["scenarios"]) == 1, "written again, they are still there"


def test_a_practice_task_never_replaces_your_changes(with_ai):
    app, lesson = with_ai
    app.store.edit_note(lesson, "# Mine")
    FakeProvider.answers = [TASK]
    with pytest.raises(NoteError, match="You edited"):
        app.pipeline.practice(lesson)
    assert app.store.note(lesson)["markdown"] == "# Mine"


def test_a_task_that_cannot_be_used_leaves_the_note_alone(with_ai):
    app, lesson = with_ai
    before = app.store.note(lesson)["markdown"]
    FakeProvider.answers = [{**TASK, "steps": ["Only one"]}]
    with pytest.raises(NoteError, match="Try again"):
        app.pipeline.practice(lesson)
    app.config.update({"engine": "rules"})
    with pytest.raises(NoteError, match="needs an AI model"):
        app.pipeline.practice(lesson)
    assert app.store.note(lesson)["markdown"] == before


def test_a_template_of_your_own_still_shows_the_task():
    note = Note("Keys", "ai", practice=Practice("Try it", ["One.", "Two."]))
    assert "## Practice" in show(note, template=Template("own", "", ["overview"]))
    assert Note.from_dict(json.loads(json.dumps(note.to_dict()))) == note
    made = Practice("x", ["Run `ls -la` and `Pod`."])
    assert _not_shown(made, LessonData(Lesson(1, "k", "u", "t"), []), note) == ["`ls -la`"]


# Beside the video


def test_live_notes_grow_with_the_video(client):  # noqa: F811
    lesson = client.post("/api/capture/lesson", json=LESSON).json()["id"]
    path = f"/api/lessons/{lesson}"
    assert client.get(f"{path}/draft").json() == {"markdown": ""}
    client.post(f"/api/capture/{lesson}/cues", json=cues())
    client.post(f"/api/capture/{lesson}/progress", json={"ranges": [[0, 30]]})
    client.post(f"/api/capture/{lesson}/progress", json={"ranges": [[2, 13]]})
    assert client.get(path).json()["position"] == 13, "where the video is, also after going back"
    draft = client.get(f"{path}/draft").json()["markdown"]
    assert "smallest unit" in draft and "About this note" not in draft
    assert client.get(path).json()["note"] is None, "nothing is stored yet"
    mark = client.post(f"/api/capture/{lesson}/mark", json={"t": 6, "kind": "important"}).json()["id"]
    assert "Marked important" in client.get(f"{path}/draft").json()["markdown"]
    client.delete(f"/api/lessons/999/marks/{mark}")
    client.delete(f"{path}/marks/{mark}")
    assert "Marked important" not in client.get(f"{path}/draft").json()["markdown"]
