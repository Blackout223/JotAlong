"""Daily review and exams."""

from __future__ import annotations

import sqlite3
from datetime import date, timedelta

import pytest
from jotalong_core import exams, review
from jotalong_core.models import Lesson, Note, Topic
from test_server import LESSON, client  # noqa: F401

DAY = date(2026, 12, 24)


def note(*questions):
    return {"questions": [{"question": q, "answer": "Because.", "t": 1} for q in questions]}


def questions(app, day):
    return [q["question"] for q in review.due(app.store, day)["questions"]]


def test_questions_come_back_after_longer_breaks(app):
    lesson = app.lesson()
    app.store.save_note(lesson, "rules", note("Why Pods?", "Why Services?"), "")
    assert questions(app, DAY) == ["Why Pods?", "Why Services?"]
    day = DAY
    for wait in (1, 3, 7, 16, 35, 90, 90):
        back = review.answer(app.store, lesson, "Why Pods?", True, day)
        assert back == (day + timedelta(wait)).isoformat()
        assert "Why Pods?" not in questions(app, day)
        assert "Why Pods?" not in questions(app, day + timedelta(wait - 1))
        day += timedelta(wait)
        assert "Why Pods?" in questions(app, day)
    assert review.answer(app.store, lesson, "Why Pods?", False, day) == (day + timedelta(1)).isoformat()
    assert review.answer(app.store, lesson, "Why Pods?", True, day) == (day + timedelta(1)).isoformat(), "too early"
    assert review.answer(app.store, lesson, "Why Pods?", True, day + timedelta(1)) == (day + timedelta(2)).isoformat()


def test_a_note_that_is_written_again_keeps_what_was_learned(app):
    lesson = app.lesson()
    app.store.save_note(lesson, "rules", note("Why Pods?"), "")
    review.answer(app.store, lesson, "Why Pods?", True, DAY)
    app.store.save_note(lesson, "rules", note("why pods", "Why Services?"), "")
    assert questions(app, DAY) == ["Why Services?"]
    app.store.delete_lesson(lesson)
    assert app.store.rows("SELECT * FROM reviews") == []


def test_new_questions_are_spread_over_days(app):
    lesson = app.lesson()
    app.store.save_note(lesson, "rules", note(*(f"Question {n}?" for n in range(20))), "")
    first = questions(app, DAY)
    assert len(first) == review.NEW_EACH_DAY
    for q in first:
        review.answer(app.store, lesson, q, True, DAY)
    assert review.due(app.store, DAY) == {"questions": [], "due": 0, "next": "2026-12-25"}
    assert len(questions(app, DAY + timedelta(1))) == 20


def lesson_about(title, *topics, course="", keywords=()):
    lesson = Lesson(1, title, "", title, course)
    return lesson, Note(title, "rules", topics=[Topic(t, 0, 1) for t in topics], keywords=list(keywords))


@pytest.mark.parametrize(
    ("exam", "title", "course", "topics", "found"),
    [
        ("security-plus", "Phishing - CompTIA Security+ SY0-701 - 2.2", "Professor Messer", [], ["2.2"]),
        ("security-plus", "Incident Response", "", [], ["4.8"]),
        ("security-plus", "Making sourdough bread 2.2", "", ["Flour"], []),
        ("cka", "Load Balancers in EKS", "AWS EKS", ["Service type LoadBalancer", "NodePort"], ["Use ClusterIP"]),
        ("cka", "Persistent Volumes", "", ["Persistent volume claims"], ["Manage persistent"]),
        ("cka", "CoreDNS", "", [], ["Understand and use CoreDNS"]),
        ("cka", "What is Kubernetes?", "", ["History"], []),
    ],
)
def test_lessons_are_matched_with_objectives(exam, title, course, topics, found):
    built_in = exams.BUILT_IN[exam]
    objectives = exams.parse(built_in["text"])
    matched = exams.compare(objectives, built_in["name"], [lesson_about(title, *topics, course=course)])
    hits = [o["text"] for o, lessons in zip(objectives, matched, strict=True) if lessons]
    assert len(hits) == len(found) and all(h.startswith(f) for h, f in zip(hits, found, strict=True)), hits


def test_pasted_objectives():
    assert len(exams.parse(exams.SECURITY_PLUS)) == 28
    pasted = "1.0 Concepts\n1.1 Compare controls\n• Categories\n– Technical\n1.2 Zero trust\n2.0 Threats\n2.1 Actors\n2.2 Vectors"
    found = exams.parse(pasted)
    assert [(o["section"], o["text"]) for o in found][1:3] == [
        ("1.0 Concepts", "1.2 Zero trust"),
        ("2.0 Threats", "2.1 Actors"),
    ]
    assert found[0]["more"] == " Categories Technical"
    assert [o["text"] for o in exams.parse("- Networks\n\n* Storage\n- Networks")] == ["Networks", "Storage"]


def test_review_and_exams_over_the_web(client):  # noqa: F811
    lesson = client.post("/api/capture/lesson", json={**LESSON, "title": "CoreDNS"}).json()["id"]
    client.pipeline.store.save_note(lesson, "rules", note("Why DNS?"), "# CoreDNS")
    assert client.get("/api/status").json()["review"] == 1
    assert client.get("/api/review").json()["questions"][0]["question"] == "Why DNS?"
    body = {"lesson": lesson, "question": "Why DNS?", "known": True}
    assert client.post("/api/review", json=body).status_code == 200
    assert client.post("/api/review", json={**body, "lesson": 99}).status_code == 404
    assert client.get("/api/status").json()["review"] == 0

    assert client.post("/api/exams", json={"name": "Mine", "text": " \n"}).status_code == 422
    assert client.post("/api/exams", json={"text": "DNS"}).status_code == 422
    exam = client.post("/api/exams", json={"built_in": "cka"}).json()["id"]
    objective = "Understand and use CoreDNS"
    assert client.put(f"/api/exams/{exam}/done", json={"objective": objective, "done": True}).status_code == 200
    shown = {o["text"]: o for o in client.get(f"/api/exams/{exam}").json()["objectives"]}
    assert shown[objective]["done"] and shown[objective]["lessons"] == [{"id": lesson, "title": "CoreDNS"}]
    assert client.get("/api/exams").json()["exams"][0] | {"id": 0} == {
        "id": 0,
        "name": "Certified Kubernetes Administrator (CKA)",
        "total": 27,
        "with_notes": 1,
        "done": 1,
    }
    client.delete(f"/api/exams/{exam}")
    assert client.get(f"/api/exams/{exam}").status_code == 404


def test_a_database_of_0_2_is_upgraded(app):
    lesson = app.lesson()
    db = sqlite3.connect(app.store.path)
    db.executescript(
        "DROP TABLE reviews; DROP TABLE exams; DROP TABLE corrections; DROP TABLE consents;"
        " DROP TABLE vectors; DROP TABLE practised; DROP TABLE scores; DROP TABLE chapter_versions; DROP TABLE chapters; DROP TABLE document_exports; DROP TABLE documents; DROP TABLE timings; DROP TABLE numbers; DROP TABLE pages; ALTER TABLE lessons DROP COLUMN teacher; PRAGMA user_version = 2;"
    )
    db.close()
    store = type(app.store)(app.home)
    assert store.lesson(lesson) and store.rows("SELECT * FROM reviews") == store.rows("SELECT * FROM exams") == []
