"""Misheard words, weak spots, mock exams, and how large pictures are in a note."""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import pytest
from jotalong_core import mock, review
from jotalong_core.config import Config
from jotalong_core.corrections import correct, correct_note
from jotalong_core.exams import BUILT_IN
from jotalong_core.media import shown_size
from jotalong_core.models import Concept, Cue, Item, Note, Question, Topic
from PIL import Image
from test_course import DEPLOYMENTS, PODS, add
from test_server import LESSON, TALK, client, cues, until  # noqa: F401

FIX = [{"wrong": "cube control", "right": "kubectl"}]


def test_a_word_split_over_two_captions_is_corrected():
    lines = [
        Cue(0, 1, "now type cube"),
        Cue(1, 2, "control get pods"),
        Cue(2, 3, "Cube Control, again"),
        Cue(3, 4, "cube controls"),
    ]
    assert [c.text for c in correct(lines, FIX)] == ["now type kubectl", "get pods", "kubectl, again", "cube controls"]
    assert [(c.start, c.text) for c in correct([Cue(0, 1, "cube"), Cue(1, 2, "control")], FIX)] == [(0, "kubectl")]
    odd = [{"wrong": "c plus plus", "right": r"C++ \1"}]
    assert correct([Cue(0, 1, "in c plus plus.")], odd)[0].text == r"in C++ \1."


def test_code_from_the_screen_is_never_corrected():
    note = {"commands": [{"code": "cube control", "origin": "screen", "said": "cube control"}], "t": 3, "x": None}
    fixed = correct_note(note, FIX)
    assert fixed["commands"][0] == {"code": "cube control", "origin": "screen", "said": "kubectl"} and fixed["t"] == 3


def test_a_correction_reaches_every_note(client):  # noqa: F811
    ids = []
    for n in (1, 2, 3):
        lesson = client.post("/api/capture/lesson", json={**LESSON, "key": f"x:{n}", "title": f"Lesson {n}"}).json()[
            "id"
        ]
        client.post(
            f"/api/capture/{lesson}/cues", json=cues([x.replace("Pod", "Pott") for x in TALK] if n < 3 else TALK)
        )
        client.post(f"/api/lessons/{lesson}/write")
        until(client, lesson, "done")
        ids.append(lesson)
    client.put(f"/api/lessons/{ids[1]}/note", json={"markdown": "# My Pott"})
    assert client.post("/api/corrections", json={"wrong": " pott ", "right": "Pod"}).json() == {
        "found": 2,
        "lessons": 1,
        "kept": 1,
    }
    until(client, ids[0], "done")
    note = client.get(f"/api/lessons/{ids[0]}").json()
    assert "Pott " not in note["note"]["markdown"] and "**Pod**" in note["note"]["markdown"]
    assert client.get(f"/api/lessons/{ids[1]}").json()["note"]["markdown"] == "# My Pott"
    known = client.get("/api/corrections").json()
    assert [(c["wrong"], c["right"]) for c in known] == [("pott", "Pod")]
    assert client.delete(f"/api/corrections/{known[0]['id']}").json()["found"] == 2
    assert "Pott" in json.dumps(client.get(f"/api/lessons/{ids[0]}").json()["transcript"]), "what was captured is kept"
    for bad in ({"wrong": "a", "right": "b"}, {"wrong": "same", "right": "same"}, {"wrong": "..", "right": "x"}):
        assert client.post("/api/corrections", json=bad).status_code == 422


def test_a_note_by_a_model_is_corrected_without_the_model(app):
    lesson = app.lesson()
    app.store.add_cues(lesson, [Cue(0, 5, "Type cube control get pods.")])
    note = Note("Services", "ai:x", takeaways=[Item("Use cube control for this", 0, "ai")])
    app.store.save_note(lesson, "ai:x", {**note.to_dict(), "look": {"length": "short", "timestamps": False}}, "")
    app.store.set_state(lesson, "done")
    before = {lesson: app.pipeline.said(lesson)}
    app.store.add_correction("cube control", "kubectl")
    assert app.pipeline.corrected(before) == {"lessons": 1, "kept": 0}
    stored = app.store.note(lesson)
    assert "- Use kubectl for this" in stored["markdown"] and stored["engine"] == "ai:x"
    assert stored["data"]["look"] == {"length": "short", "timestamps": False}


def test_weak_spots_name_the_topic_and_go_away(app):
    lesson = app.lesson(time_link="https://learn.test/1?t={t}")
    note = Note("Services", "rules", topics=[Topic("Pods", 0, 50), Topic("Ports", 50, 90)])
    note.questions = [Question("What is a port?", "A door.", 60), Question("What is a Pod?", "A unit.", 5)]
    app.store.save_note(lesson, "rules", note.to_dict(), "")
    day = date(2026, 12, 25)
    assert review.weak(app.store) == []
    review.answer(app.store, lesson, "What is a Pod?", True, day)
    review.answer(app.store, lesson, "What is a port?", False, day)
    review.answer(app.store, lesson, "What is a port?", False, day)
    [spot] = review.weak(app.store)
    assert (spot["topic"], spot["missed"]) == ("Ports", 2)
    assert spot["questions"][0]["link"] == "https://learn.test/1?t=60"
    for n in (1, 2):
        assert len(review.weak(app.store)) == 1
        review.answer(app.store, lesson, "What is a port?", True, day + timedelta(n))
    assert review.weak(app.store) == []


def study(app):
    terms = {
        "Pod": "A Pod is the smallest unit that you can deploy in Kubernetes.",
        "Service": "A Service is a stable address in front of a group of Pods.",
        "Ingress": "An Ingress is a set of rules for web traffic from outside.",
        "NodePort": "NodePort opens the same port on every node of the cluster.",
        "CoreDNS": "CoreDNS turns the names of services into addresses for the cluster.",
        "Pods": "The plural.",
    }
    lesson = app.lesson(title="Services and networking: Ingress, CoreDNS and connectivity between Pods")
    note = Note("x", "rules", concepts=[Concept(t, Item(d, n)) for n, (t, d) in enumerate(terms.items())])
    note.questions = [Question("What is CoreDNS?", terms["CoreDNS"], 4)]
    app.store.save_note(lesson, "rules", note.to_dict(), "")
    return BUILT_IN["cka"]


def test_a_mock_exam_hides_the_term_and_offers_fair_choices(app):
    exam = study(app)
    for seed in range(20):
        asked = mock.questions(exam, app.store.notes(), 20, seed)
        assert len(asked) == 5
        for q in asked:
            right = q["options"][q["answer"]]
            assert (
                len(set(q["options"])) == 4 and "_____" in q["question"] and right.lower() not in q["question"].lower()
            )
            assert not any(o != right and o.lower() in q["question"].lower() for o in q["options"])
            assert q["section"].startswith("Services") and q["card"] == (
                "What is CoreDNS?" if right == "CoreDNS" else ""
            )
    assert len(mock.questions(exam, app.store.notes(), 3, 1)) == 3
    assert mock.questions(exam, [], 20) == []


@pytest.mark.parametrize(
    ("size", "choice", "shown"),
    [
        ((1920, 1080), "small", (420, 236)),
        ((1920, 1080), "medium", (640, 360)),
        ((1080, 1920), "small", (135, 240)),
        ((1920, 1080), "original", None),
        ((300, 200), "small", None),
    ],
)
def test_a_picture_never_takes_the_whole_page(tmp_path, size, choice, shown):
    Image.new("RGB", size).save(tmp_path / "x.jpg")
    assert shown_size(tmp_path / "x.jpg", choice) == shown


def test_pictures_in_obsidian_have_a_width(app):
    vault = app.home / "vault"
    (vault / ".obsidian").mkdir(parents=True)
    app.config.update({"destination": "obsidian", "obsidian_vault": str(vault)})
    lesson = app.lesson()
    Image.new("RGB", (1280, 720)).save(app.store.lesson_dir(lesson) / "x.jpg")
    frame = app.store.add_frame(lesson, 1, f"{lesson}/x.jpg", "00", "scene")
    app.store.save_note(lesson, "rules", {}, f"# Services\n\n![Screenshot](frame:{frame})\n")
    path = Path(app.pipeline.export(lesson).target)
    assert ".jpg|420]]" in path.read_text("utf-8") and app.pipeline.export(lesson).status == "unchanged"
    app.config.update({"screenshot_size": "original"})
    app.pipeline.export(lesson)
    assert ".jpg|Screenshot]]" in path.read_text("utf-8")


def test_timestamps_are_off_until_somebody_turns_them_on(tmp_path):
    (tmp_path / "settings.json").write_text(json.dumps({"timestamps": True, "engine": "ai"}))
    config = Config(tmp_path)
    assert config["timestamps"] is False and config["engine"] == "ai", "0.4 stored every setting, chosen or not"
    config.update({"timestamps": True})
    assert Config(tmp_path)["timestamps"] is True


def test_settings_of_0_5_0_stop_adding_course_guides(tmp_path):
    (tmp_path / "settings.json").write_text(json.dumps({"course_guides": True, "timestamps": True, "format": 5}))
    config = Config(tmp_path)
    assert config["course_guides"] is False and config["timestamps"] is True
    config.update({"course_guides": True})
    assert Config(tmp_path)["course_guides"] is True


def test_a_course_gets_no_extra_file_until_somebody_asks(app):
    add(app, "Kubernetes", 1, "Pods", PODS)
    lesson = add(app, "Kubernetes", 2, "Deployments", DEPLOYMENTS)
    folder = Path(app.config["notes_dir"])
    files = lambda: sorted(p.name for p in folder.rglob("*.md"))  # noqa: E731
    lessons = files()
    course = app.store.courses()[0]["id"]
    assert len(lessons) == 2 and app.store.guide(course) is None

    app.pipeline.request_guide(course)
    app.pipeline.drain()
    assert files() == lessons, "a guide to look at in JotAlong is no file either"
    assert "press Save to notes app" in app.store.guide(course)["message"]
    app.pipeline.restyle_all()
    app.pipeline.drain()
    assert files() == lessons and "changed since" in app.store.guide(course)["message"]
    written = Path(app.pipeline.export_guide(course).target)
    assert "Course guide" in written.name
    written.unlink()
    app.pipeline.restyle_all()
    app.pipeline.request_note(lesson)
    app.pipeline.save_missing()
    app.pipeline.drain()
    assert files() == lessons, "a deleted guide does not come back"


def test_a_screenshot_size_must_be_known(tmp_path):
    config = Config(tmp_path)
    with pytest.raises(ValueError, match="screenshot_size"):
        config.update({"screenshot_size": "huge"})
