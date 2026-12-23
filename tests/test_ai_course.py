"""What the AI edition adds to a course guide and to pictures, with a stand-in for the model."""

import pytest
from autonotes_ai.engine import AiEngine
from autonotes_ai.providers import ProviderError
from autonotes_core import plugins
from autonotes_core.config import DEFAULTS
from autonotes_core.models import Frame, Lesson, LessonData
from autonotes_core.pipeline import Pipeline
from test_ai_engine import FINAL, PART, FakeProvider, fake, script_cues  # noqa: F401
from test_course import AWS, DEPLOYMENTS, DIAGRAM, PODS, add, guide

COURSE = {
    "what_it_teaches": "How Pods and Deployments run containers in Kubernetes.",
    "how_it_builds_up": "Wizards invented blockchain rituals beforehand.",
    "themes": [
        {
            "title": "Keeping Pods alive",
            "explanation": "A Deployment replaces a Pod when it crashes.",
            "lessons": [2, 1, 9],
        },
        {"title": "Nowhere", "explanation": "A Pod is small.", "lessons": [7]},
    ],
    "questions": [
        {"question": "Why not create Pods yourself?", "answer": "A Deployment replaces a Pod that crashes."},
        {"question": "Who pays?", "answer": "Penguins during winter storms."},
    ],
    "relations": [{"from": "Deployment", "relation": "replaces", "to": "Pod"}],
}


@pytest.fixture
def course(app, monkeypatch):
    add(app, "Kubernetes", 1, "Pods", PODS)
    add(app, "Kubernetes", 2, "Deployments", DEPLOYMENTS)
    real = plugins.load
    monkeypatch.setattr(plugins, "load", lambda g: {"ollama": FakeProvider} if g == "providers" else real(g))
    monkeypatch.setattr(FakeProvider, "ready", (True, ""))
    monkeypatch.setattr(FakeProvider, "prompts", [])
    monkeypatch.setattr(FakeProvider, "answers", [COURSE])
    app.config.update({"engine": "ai"})
    app.id = app.store.courses()[0]["id"]
    return app


def write(app):
    app.pipeline.request_guide(app.id)
    app.pipeline.drain()
    return guide(app)


def test_a_model_adds_themes_and_its_inventions_are_labelled(course):
    text = write(course)
    assert "How Pods and Deployments run containers in Kubernetes.\n" in text
    assert "blockchain rituals beforehand. *(added by AI)*" in text
    assert "### Keeping Pods alive" in text and "Covered in [1. Pods](lesson:1), [2. Deployments](lesson:2)." in text
    assert "Nowhere" not in text and "Penguins" not in text
    assert "Why not create Pods yourself?" in text and "**Deployment** replaces **Pod**" in text
    assert "- **Pod**: A Pod is the smallest unit" in text, "the rules' part is still there"
    assert len(FakeProvider.prompts) == 1


def test_a_new_lesson_does_not_cost_a_model_run(course):
    write(course)
    course.config.update({"engine": "rules"})
    add(course, "Kubernetes", 3, "EKS", AWS)
    text = guide(course)
    assert "3 lessons" in text and "### Keeping Pods alive" in text
    assert "before these lessons were added: EKS." in text
    assert len(FakeProvider.prompts) == 1


def test_the_model_free_edition_shows_no_ai_text(course):
    write(course)
    basic = Pipeline(course.store, course.config, allow_ai=False)
    basic.request_guide(course.id)
    basic.drain()
    assert "Keeping Pods alive" not in guide(course) and "Nothing in it was written by AI" in guide(course)
    assert len(FakeProvider.prompts) == 1


@pytest.mark.parametrize("problem", [ProviderError("No AI service answers."), ValueError("bad"), {"themes": []}])
def test_a_guide_without_a_working_model(course, problem):
    FakeProvider.answers = [problem]
    text = write(course)
    assert "The AI model was not used" in text and "- **Pod**" in text and "Themes" not in text


PICTURE = {
    "shows": "diagram",
    "description": "Users reach two web servers through a load balancer.",
    "arrows": [
        {"from": "Users", "label": "", "to": "load balancer"},
        {"from": "Load balancer", "label": "HTTP", "to": "Web server 1"},
        {"from": "Load balancer", "label": "", "to": "Mainframe"},
    ],
}


def test_only_arrows_between_labels_in_the_picture_are_kept(fake, script_cues):  # noqa: F811
    from autonotes_core.render import Renderer
    from autonotes_core.templates import BUILT_IN

    picture = Frame(1, 20, "x.jpg", lines=DIAGRAM, text="\n".join(x.text for x in DIAGRAM))
    data = LessonData(Lesson(5, "k", "", "Traffic", "Kubernetes"), script_cues, [picture])
    fake.answers = [PART] * 20
    engine = AiEngine({**DEFAULTS, "vision_model": "eyes"})
    real = fake.ask
    fake.ask = lambda self, s, p, schema=None, image=None, model="": (
        PICTURE if image else FINAL if "what_is_taught" in schema["properties"] else real(self, s, p, schema)
    )
    try:
        note = engine.generate(data)
    finally:
        fake.ask = real
    [visual] = note.visuals
    assert visual.links == [["Users", "", "Load balancer"], ["Load balancer", "HTTP", "Web server 1"]]
    text = Renderer(data, note, BUILT_IN["study"]).render()
    assert 'n1["Load balancer"]' in text and 'n1 -->|"HTTP"| n2' in text and "Mainframe" not in text
    assert "*Diagram redrawn by AI" in text and "*Screenshot described by AI:* Users reach" in text


def test_earlier_definitions_help_the_model(fake, script_cues):  # noqa: F811
    data = LessonData(Lesson(5, "k", "", "Deployments", "Kubernetes"), script_cues)
    earlier = {
        "lesson_id": 2,
        "title": "Pods",
        "number": 2,
        "terms": {"Pod": "The smallest unit.", "Quasar": "A star."},
    }
    data.course_context = [earlier]
    AiEngine(dict(DEFAULTS)).generate(data)
    assert "Pod: The smallest unit." in fake.prompts[0] and "Quasar" not in fake.prompts[0]
