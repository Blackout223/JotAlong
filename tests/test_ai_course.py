"""What the AI edition adds to a course guide and to pictures, with a stand-in for the model."""

import pytest
from jotalong_ai.engine import AiEngine
from jotalong_ai.providers import ProviderError
from jotalong_core import plugins
from jotalong_core.config import DEFAULTS
from jotalong_core.models import Frame, Lesson, LessonData
from jotalong_core.pipeline import Pipeline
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
    "relations": [{"from": "Deployment", "relation": "keeps the wanted number of", "to": "Pod"}],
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


def test_a_model_adds_themes_without_labels_in_the_text(course):
    text = write(course)
    assert "How Pods and Deployments run containers in Kubernetes.\n" in text
    assert "blockchain rituals beforehand.\n" in text and "added by AI" not in text
    assert "### Keeping Pods alive" in text and "Covered in [1. Pods](lesson:1), [2. Deployments](lesson:2)." in text
    assert "Nowhere" not in text and "Penguins" not in text
    assert "Why not create Pods yourself?" in text and "**Deployment** keeps the wanted number of **Pod**" in text
    assert "- A **Pod** is the smallest unit" in text, "the rules' part is still there"
    assert len(FakeProvider.prompts) == 1


def test_a_new_lesson_does_not_cost_a_model_run(course):
    course.config.update({"course_guides": True})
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
    assert "The AI model was not used" in text and "- A **Pod**" in text and "Themes" not in text


PICTURE = {
    "shows": "diagram",
    "description": "Users reach two web servers through a load balancer.",
    "arrows": [
        {"from": "Users", "label": "→", "to": "load balancer"},
        {"from": "Load balancer", "label": "HTTP", "to": "Web server 1"},
        {"from": "Load balancer", "label": "", "to": "Mainframe"},
        {"from": "Users", "label": "Load balancer", "to": "Web server 2"},
    ],
}


def test_only_arrows_between_labels_in_the_picture_are_kept(fake, script_cues):  # noqa: F811
    from jotalong_core.render import Renderer
    from jotalong_core.templates import BUILT_IN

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


def test_a_definition_from_an_earlier_lesson_is_not_dated_to_this_one(fake, script_cues):  # noqa: F811
    old = "A Volume is a directory whose data outlives the containers of its Pod."
    data = LessonData(Lesson(5, "k", "", "Deployments", "Kubernetes"), script_cues)
    data.course_context = [{"lesson_id": 2, "title": "Volumes", "number": 2, "terms": {"Volume": old, "Pod": "x"}}]
    concept = {"term": "Pod volume", "definition": old, "in_simpler_words": "", "lines": [4]}
    fake.answers = [{**PART, "concepts": [*PART["concepts"], concept], "points": [{"text": old, "lines": [4]}]}] * 2
    note = AiEngine(dict(DEFAULTS)).generate(data)
    everything = [c.definition.text for c in note.concepts] + [p.text for t in note.topics for p in t.points]
    assert old not in everything and "Pod" in [c.term for c in note.concepts]


@pytest.mark.parametrize(
    ("question", "answer", "kept"),
    [
        ("What is a Pod?", "The smallest unit.", ("What is a Pod?", "The smallest unit.")),
        ("The smallest unit.", "What is a Pod?", ("What is a Pod?", "The smallest unit.")),
        ("What is a Pod?", "What is a Pod?", ("", "")),
        ("Explain Pods.", "Explain pods", ("", "")),
    ],
)
def test_questions_that_a_small_model_mixed_up(question, answer, kept):
    from jotalong_ai.engine import _question

    assert _question({"question": question, "answer": answer}) == kept


def _source():
    from jotalong_ai.grounding import Source
    from jotalong_core.timeline import Sentence

    lines = [
        "An Ingress is a set of rules that sends web traffic to the right Service.",
        "A Service keeps the same address while Pods are replaced by a Deployment.",
        "The Deployment keeps the Pods alive and the Ingress opens the door.",
    ]
    return Source([Sentence(text, n * 10.0, n * 10.0 + 9) for n, text in enumerate(lines)])


def test_a_statement_moved_to_another_subject_is_refused():
    source = _source()
    wrong = "An Ingress keeps the same address while Pods are replaced by a Deployment."
    right = "A Service keeps the same address while a Deployment replaces its Pods."
    assert not source.supports(wrong) and source.supports(right)
    assert source.without_mix_ups(f"{right} {wrong}") == right
    assert source.supports("Pods are replaced by a Deployment while the Service keeps the same address.")


def test_the_time_is_that_of_the_best_line_when_a_model_names_them_all():
    source = _source()
    assert source.locate("The Deployment keeps the Pods alive.", [1, 2, 3]) == 20
    assert source.locate("A Service keeps the same address.", [1, 2, 3]) == 10
    assert source.locate("A Service keeps the same address.", [1]) == 10


def test_a_link_between_terms_needs_a_sentence_that_says_it():
    from jotalong_ai.engine import _read_relations

    entries = [
        {"from": "Deployment", "relation": "creates and manages", "to": "Ingress"},
        {"from": "Ingress", "relation": "directs traffic to", "to": "Service"},
    ]
    assert [(r.a, r.b, r.origin) for r in _read_relations(entries, _source())] == [("Ingress", "Service", "ai")]


def test_a_link_that_is_not_one_statement_is_left_out():
    from jotalong_ai.engine import _read_relations

    entry = {"from": "Ingress", "relation": "sends web traffic, while", "to": "Service"}
    assert _read_relations([entry], _source()) == []
