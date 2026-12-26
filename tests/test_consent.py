"""No lesson goes to an AI service outside this computer before the person said yes to its course."""

import pytest
from fastapi.testclient import TestClient
from jotalong_core import plugins
from jotalong_core.config import access_token
from jotalong_core.consent import WAITS, Consent, service
from jotalong_core.models import Cue
from jotalong_core.pipeline import NoteError
from jotalong_core.server import create_app
from test_ai_engine import FINAL, PART, FakeProvider
from test_study_more import TALK, TASK

OUTSIDE = {"engine": "ai", "provider_url": "https://ai.example.com/v1", "allow_external": True}


@pytest.fixture
def outside(make_app, monkeypatch):
    """With AI, on a machine outside this computer. `asked` gets every text that would leave."""
    app = make_app(**OUTSIDE)
    asked: list[str] = []
    real = plugins.load

    class Provider(FakeProvider):
        def ask(self, system, prompt, schema=None, image=None, model=""):
            asked.append(prompt)
            if "taken_from" in str(schema):
                return {"covered": True, "reply": "A Pod is the smallest unit.", "taken_from": [1]}
            if "will_cost_money" in str(schema):
                return TASK
            return FINAL if "what_is_taught" in str(schema) else PART

    monkeypatch.setattr(plugins, "load", lambda g: {"ollama": Provider} if g == "providers" else real(g))
    monkeypatch.setattr(FakeProvider, "ready", (True, ""))
    return app, asked


def lesson(app, n: int, course: str) -> int:
    new = app.lesson(key=f"demo:{n}", title=f"Lesson {n}", course=course)
    app.store.add_cues(new, [Cue(i * 6, i * 6 + 5, t) for i, t in enumerate(TALK)])
    app.pipeline.request_note(new)
    app.pipeline.drain()
    return new


def state(app, lesson_id: int) -> tuple[str, str, str]:
    row = app.store.rows("SELECT state, message FROM lessons WHERE id = ?", lesson_id)[0]
    return row["state"], row["message"], app.store.note(lesson_id)["engine"]


def test_only_another_machine_needs_permission():
    here = {"provider_url": "http://127.0.0.1:11434", "allow_external": True}
    assert service(here) == ""
    assert service({**here, "provider_url": "http://localhost:1234"}) == ""
    assert service({**here, "provider_url": "http://192.168.1.5:11434"}) == "192.168.1.5:11434"
    assert service({**here, "provider_url": "https://me:secret@AI.example.com/v1"}) == "ai.example.com"
    assert service({**here, "provider_url": "https://ai.example.com", "allow_external": False}) == ""


def test_a_course_is_not_sent_before_the_answer(outside):
    app, asked = outside
    first = lesson(app, 1, "Work")
    done, message, engine = state(app, first)
    assert (done, engine) == ("done", "rules") and message.startswith(WAITS) and "ai.example.com" in message
    assert asked == [] and len(app.notes()) == 1, "the note is there, only without AI"
    with pytest.raises(NoteError, match="asks before"):
        app.pipeline.practice(first)
    app.pipeline.request_guide(app.store.course_of(first))
    app.pipeline.drain()
    assert "written without AI" in app.store.guide(app.store.course_of(first))["markdown"]
    assert asked == []


def test_yes_counts_for_one_course_and_writes_its_notes_again(outside):
    app, asked = outside
    one, two, other = lesson(app, 1, "Public"), lesson(app, 2, "Public"), lesson(app, 3, "Work")
    assert app.pipeline.allow(True, lesson_id=one) == 2
    app.pipeline.drain()
    assert asked and state(app, one)[2].startswith("ai:") and state(app, two)[2].startswith("ai:")
    assert state(app, other)[2] == "rules"
    third = lesson(app, 4, "Public")
    assert state(app, third)[2].startswith("ai:"), "a new lesson of that course is not asked about again"
    seen = len(asked)
    app.config.update({"provider_url": "https://other.example.com"})
    app.pipeline.request_note(one)
    app.pipeline.drain()
    assert len(asked) == seen and state(app, one)[2] == "rules", "another service is another question"


def test_no_is_kept_and_can_be_changed(outside):
    app, asked = outside
    one = lesson(app, 1, "Work")
    course = app.store.course_of(one)
    assert app.pipeline.allow(False, course_id=course) == 0
    assert state(app, one)[1] == ""
    app.pipeline.request_note(one)
    app.pipeline.drain()
    assert asked == [] and "You chose to keep this course on this computer" in state(app, one)[1]
    app.pipeline.allow(True, course_id=course)
    app.pipeline.request_note(one)
    app.pipeline.drain()
    assert asked


def test_a_lesson_without_a_course_is_asked_about_alone(outside):
    app, asked = outside
    one, two = lesson(app, 1, ""), lesson(app, 2, "")
    app.pipeline.allow(True, lesson_id=one)
    app.pipeline.drain()
    assert state(app, one)[2].startswith("ai:") and state(app, two)[2] == "rules"
    app.store.delete_lesson(one)
    assert app.store.rows("SELECT * FROM consents") == [], "a new lesson never inherits an old answer"


def test_a_note_you_edited_stays_after_a_yes(outside):
    app, _ = outside
    one = lesson(app, 1, "Work")
    app.store.edit_note(one, "# Mine")
    assert app.pipeline.allow(True, lesson_id=one) == 0
    app.pipeline.drain()
    assert app.store.note(one)["markdown"] == "# Mine"


def test_an_answer_only_reads_the_courses_you_allowed(outside):
    app, asked = outside
    one, two = lesson(app, 1, "Public"), lesson(app, 2, "Work")
    app.store.run("UPDATE cues SET text = replace(text, 'smallest', 'secret smallest') WHERE lesson_id = ?", two)
    app.pipeline.request_note(two)
    app.pipeline.drain()
    app.pipeline.allow(True, lesson_id=one)
    app.pipeline.drain()
    asked.clear()
    server = create_app(app.home, "With AI", 47600)
    client = TestClient(server, base_url="http://127.0.0.1:47600")
    client.headers["Authorization"] = f"Bearer {access_token(app.home)}"
    reply = client.post("/api/ask", json={"question": "What is a Pod?", "answer": True}).json()
    assert {p["course"] for p in reply["found"]} == {"Public", "Work"}
    assert [k["name"] for k in reply["kept"]] == ["Work"] and reply["answer"]
    assert all(reply["found"][n - 1]["course"] == "Public" for n in reply["used"])
    assert len(asked) == 1 and "secret" not in asked[0]
    detail = client.get(f"/api/lessons/{two}").json()
    assert detail["consent"] == {"service": "ai.example.com", "allowed": None}
    assert client.put(f"/api/lessons/{two}/consent", json={"allow": False}).json() == {"again": 0}
    course = client.get(f"/api/courses/{app.store.course_of(two)}").json()
    assert course["consent"]["allowed"] is False


def test_a_model_on_this_computer_is_never_asked_about(make_app):
    app = make_app(engine="ai")
    one = app.lesson()
    consent = Consent(app.store, app.config.all())
    assert consent.answer(one) is True and consent.to_dict(one) is None
    with pytest.raises(NoteError, match="nothing to ask"):
        app.pipeline.allow(True, lesson_id=one)
