import json

import pytest
from jotalong_ai.engine import AiEngine, _about_another, _overlooked, _plain, _quoted, _stands_alone, split_parts
from jotalong_ai.grounding import Source
from jotalong_ai.providers import OllamaProvider, OpenAiCompatibleProvider, ProviderError
from jotalong_core import plugins
from jotalong_core.config import DEFAULTS
from jotalong_core.models import Cue, Frame, Item, Lesson, LessonData, Note, OcrLine, Topic
from jotalong_core.render import Renderer
from jotalong_core.templates import BUILT_IN
from jotalong_core.timeline import Sentence, to_sentences
from test_rules_engine import script_cues  # noqa: F401

PART = {
    "title": "Pods and Deployments",
    "summary": "A Deployment keeps the requested number of Pods running.",
    "points": [
        {"text": "Pods are ephemeral, so Kubernetes can replace them at any time.", "lines": [7]},
        {"text": "Kubernetes 1.31 made Deployments forty percent faster.", "lines": [2]},
        {"text": "Penguins migrate south during winter storms.", "lines": [3]},
    ],
    "concepts": [
        {
            "term": "Pod",
            "definition": "The smallest unit you can deploy in Kubernetes.",
            "in_simpler_words": "A lunch box.",
            "lines": [5],
        },
        {
            "term": "Pod",
            "definition": "The smallest unit in Kubernetes to deploy.",
            "in_simpler_words": "",
            "lines": [5],
        },
        {
            "term": "Deployment",
            "definition": "Invented by wizards using arcane blockchain rituals.",
            "in_simpler_words": "",
            "lines": [],
        },
    ],
    "examples": [{"text": "An online shop whose checkout Pod crashes at midnight.", "lines": [9]}],
    "commands": [
        {"number": 1, "what_it_does": "Creates the Deployment from its file."},
        {"number": 99, "what_it_does": "x"},
    ],
}
FINAL = {
    "what_is_taught": "How Deployments manage Pods and how Services reach them.",
    "why_it_matters": "It saves engineers from being woken by pagers on holiday weekends.",
    "takeaways": [
        {"text": "Never create Pods directly in production."},
        {"text": "Buy more expensive hardware quarterly."},
    ],
    "questions": [
        {"question": "Why use a Deployment?", "answer": "It keeps the number of Pods you asked for running."},
        {"question": "What does this lesson explain?", "answer": "A Deployment keeps the number of Pods running."},
        {"question": "Who invented it?", "answer": "Linus Torvalds during 1991."},
    ],
    "relations": [
        {"from": "Deployment", "relation": "creates and replaces", "to": "Pod"},
        {"from": "Pod", "relation": "again", "to": "Deployment"},
    ],
}


class FakeProvider:
    answers: list = []
    prompts: list = []
    ready = (True, "")

    def __init__(self, settings): ...

    def check(self):
        return self.ready

    def ask(self, system, prompt, schema=None, image=None, model=""):
        self.prompts.append(prompt)
        answer = self.answers.pop(0) if self.answers else (FINAL if "what_is_taught" in schema["properties"] else PART)
        if isinstance(answer, Exception):
            raise answer
        return json.loads(json.dumps(answer))


@pytest.fixture
def fake(monkeypatch):
    monkeypatch.setattr(plugins, "load", lambda group: {"ollama": FakeProvider})
    monkeypatch.setattr(FakeProvider, "answers", [])
    monkeypatch.setattr(FakeProvider, "prompts", [])
    monkeypatch.setattr(FakeProvider, "ready", (True, ""))
    return FakeProvider


@pytest.fixture
def data(script_cues):  # noqa: F811
    terminal = Frame(
        1, 122, "", lines=[OcrLine("$ kubectl apply -f web.yaml", 0, 0, 300, 20)], text="$ kubectl apply -f web.yaml"
    )
    return LessonData(Lesson(5, "k", "https://learn.test/5", "Deployments", "Kubernetes"), script_cues, [terminal])


def generate(data):
    return AiEngine(dict(DEFAULTS)).generate(data)


def test_invented_statements_are_dropped_or_labelled(fake, data):
    note = generate(data)
    points = [p.text for t in note.topics for p in t.points]
    assert any("ephemeral" in p for p in points)
    assert not any("1.31" in p or "Penguins" in p for p in points)
    definitions = {c.term: c.definition for c in note.concepts}
    assert definitions["Pod"].origin == "ai" and definitions["Pod"].t is not None
    # The model's definition has nothing to do with the lesson, so the instructor's own is used.
    assert definitions["Deployment"].origin == "said" and "controller" in definitions["Deployment"].text
    assert [i.origin for i in note.overview] == ["ai", "extra"]
    assert [t.text for t in note.takeaways] == ["Never create Pods directly in production."]
    assert [q.question for q in note.questions] == ["Why use a Deployment?"]
    assert any("left out" in w for w in note.warnings)


def test_questions_are_about_the_subject_not_the_lesson(fake, data):
    questions = [q.question for q in generate(data).questions]
    assert "Why use a Deployment?" in questions
    assert "What does this lesson explain?" not in questions


def test_model_cannot_change_a_command(fake, data):
    note = generate(data)
    command = next(c for c in note.commands if c.origin == "screen")
    assert command.code == "kubectl apply -f web.yaml"
    assert command.explanation == "Creates the Deployment from its file."


def test_relations_and_duplicates(fake, data):
    note = generate(data)
    terms = [c.term for c in note.concepts]
    assert terms[:2] == ["Pod", "Deployment"] and terms.count("Pod") == 1
    assert "ClusterIP" in terms  # the instructor defined it and the model left it out
    assert [(r.a, r.b) for r in note.relations] == [("Deployment", "Pod")]


def test_terms_from_earlier_lessons_are_linked(fake, data):
    data.course_context = [
        {"lesson_id": 2, "title": "Pods", "number": 2, "summary": "About Pods.", "terms": {"Pods": "x"}}
    ]
    note = generate(data)
    assert ("Pod", "was introduced in", "lesson:2|Pods") in [(r.a, r.relation, r.b) for r in note.relations]
    assert "About Pods." in fake.prompts[0]


def test_one_bad_answer_costs_one_part_only(fake, data):
    point = {"text": "A Service is a stable network address in front of a group of Pods.", "lines": [2]}
    fake.answers = [ValueError("broken"), ValueError("broken again"), {**PART, "points": [point]}]
    note = generate(data)
    assert note.topics[0].points and all(p.origin == "said" for p in note.topics[0].points)
    assert any(p.origin == "ai" for t in note.topics[1:] for p in t.points)
    assert any("failed on 1 of" in w for w in note.warnings)


@pytest.mark.parametrize("problem", ["unreachable", "dies halfway"])
def test_without_a_model_the_rules_take_over(fake, data, problem, monkeypatch):
    if problem == "unreachable":
        monkeypatch.setattr(fake, "ready", (False, "No AI service answers."))
    else:
        fake.answers = [PART, ProviderError("No AI service answers.")]
    note = generate(data)
    assert note.engine == "rules" and note.concepts
    assert "No AI service answers." in note.warnings[0]


def test_parts_cover_the_lesson_and_stay_small(data):
    sentences = to_sentences(data.cues) * 6
    parts = split_parts(sentences, [])
    assert [a for a, _ in parts[1:]] == [b for _, b in parts[:-1]]
    assert parts[0][0] == 0 and parts[-1][1] == len(sentences)
    assert all(sum(len(s.text.split()) for s in sentences[a:b]) <= 960 for a, b in parts)


def test_grounding():
    source = Source([Sentence("Set replicas to three and use nginx:1.27 on port 8080.", 4, 9)], "maxUnavailable")
    assert source.supports("Use port 8080 with nginx:1.27")
    assert source.supports("Set 3 replicas")
    assert source.supports("maxUnavailable set")
    assert source.supports("Set replicas on ports, maxUnavailables")
    assert not source.supports("Use port 9090 with nginx:1.27")
    assert not source.supports("Set maxSurge replicas")
    assert source.locate("nginx on port 8080", [1]) == 4
    assert source.locate("completely unrelated", [1]) is None


@pytest.mark.parametrize("provider", [OllamaProvider, OpenAiCompatibleProvider])
@pytest.mark.parametrize(
    "url", ["https://api.example.com", "http://192.168.1.5:11434", "http://127.0.0.1.evil.example"]
)
def test_nothing_leaves_this_computer_without_permission(provider, url, monkeypatch):
    monkeypatch.setattr("jotalong_ai.providers.call", lambda *a, **k: pytest.fail("a request was made"))
    external = provider({**DEFAULTS, "provider_url": url})
    assert external.check()[0] is False
    with pytest.raises(ProviderError, match="Allow external AI"):
        external.ask("s", "p")


def test_names_that_were_mixed_up_are_corrected():
    said = ["A load balancer service opens a node port on every node.", "You can disable the node port."]
    source = Source([Sentence(t, i, i) for i, t in enumerate(said)], "LoadBalancer\nNodePort\nClusterIP")
    assert source.right_names("Turn off the LoadBalancer port.") == "Turn off the NodePort."
    assert source.right_names("Load balancer ports are open on every node.") == "NodePorts are open on every node."
    assert source.right_names("The LoadBalancer service has a NodePort.") == "The LoadBalancer service has a NodePort."
    told = Source(
        [Sentence("The load balancer port is 443, and the node port is 30080.", 0, 1)], "LoadBalancer NodePort"
    )
    assert told.right_names("The LoadBalancer port is 443.") == "The LoadBalancer port is 443.", "the lesson says so"


def test_a_reason_stands_below_its_point(fake, data):
    part = json.loads(json.dumps(PART))
    part["points"] = [
        {
            "text": "Never create Pods directly in production.",
            "why_or_how": "Nothing replaces a Pod that dies.",
            "lines": [],
        },
        {"text": "Pods are ephemeral.", "why_or_how": "Pods are ephemeral.", "lines": [7]},
    ]
    fake.answers = [part]
    points = generate(data).topics[0].points
    at = next(i for i, p in enumerate(points) if p.text.startswith("Never create"))
    assert (points[at + 1].text, points[at + 1].level) == ("Nothing replaces a Pod that dies.", 1)
    assert points[at + 1].origin in ("ai", "extra")
    assert sum(p.text == "Pods are ephemeral." for p in points) == 1, "a reason that only repeats is left out"


def test_short_lesson():
    lesson = LessonData(Lesson(1, "k", "", "t"), [Cue(0, 1, "Hi.")])
    assert split_parts(to_sentences(lesson.cues), []) == [(0, 1)]


def test_a_report_about_the_lesson_becomes_the_fact():
    assert _plain("The instructor shows a fake login page.") == "A fake login page."
    assert _plain("This lesson explains that a Pod is ephemeral.") == "A Pod is ephemeral."
    assert _plain("kubectl get pods lists them.") == "kubectl get pods lists them."


def test_a_slide_the_model_overlooked_is_noticed():
    points = [("Rolling updates replace Pods step by step", 0), ("Rollbacks restore the last version", 0)]
    rules = Note("Updates", "rules")
    rules.topics = [Topic("Updates", 0, 60, points=[Item(text, 10, "screen", level) for text, level in points])]
    assert [p.text for p in _overlooked(rules, 0, 60, [])] == [text for text, _ in points]
    written = [Item("Rolling updates replace Pods step by step", 12, "ai"), Item(points[1][0] + " quickly", 14, "ai")]
    assert _overlooked(rules, 0, 60, written) == []
    assert _overlooked(rules, 20, 60, []) == []


def test_a_definition_of_another_term_is_refused():
    assert _about_another("WAF", "IAM controls access in the cloud using policies.", ["WAF", "IAM"])
    assert not _about_another("WAF", "A web application firewall that blocks harmful requests.", ["WAF", "IAM"])
    assert not _about_another("IAM policy", "IAM policy documents list what is allowed.", ["IAM"])


@pytest.mark.parametrize("short", [True, False])
def test_the_note_has_no_link_to_the_video_and_no_label(fake, data, short):
    note = generate(data)
    assert note.overview[-1].origin == "extra", "it is still known what the lesson did not say"
    text = Renderer(data, note, BUILT_IN["study"], short=short, times=False).render()
    assert note.overview[-1].text in text or short
    assert "Watch the lesson" not in text and "added by AI" not in text
    assert "](http" not in text


SAID = [
    "Managed node groups give you automated upgrades of the nodes.",
    "This was the biggest reason that people stuck with unmanaged node groups.",
    "Let's show you just in general how a node group works, whether it's managed or unmanaged.",
    "During an upgrade the pods move from the old nodes to the new nodes.",
    "The biggest benefit, the absolute biggest benefit you get with managed node groups is you get managed upgrades.",
]


def reword(fake, slide, *answers, written=()):
    part = [Sentence(text, n * 5, n * 5 + 5) for n, text in enumerate(SAID)]
    source = Source(part, "\n".join(slide))
    missed = [Item(text, 7, "screen") for text in slide]
    lesson = LessonData(Lesson(1, "k", "", "Node groups"), [])
    fake.answers = list(answers)
    return AiEngine(dict(DEFAULTS))._reword(fake({}), lesson, missed, part, source, list(written))


SLIDE = ["Upgrades move pods to new nodes", "API Server"]


def test_an_overlooked_slide_is_explained_and_not_copied(fake):
    points = [
        {"text": "During an upgrade, pods move from old nodes to new nodes.", "lines": [4]},
        {"text": "API Server", "lines": []},
        {"text": "Let's show you how a node group works.", "lines": [3]},
        {"text": "Penguins migrate south during winter storms.", "lines": []},
    ]
    out = reword(fake, SLIDE, {"points": points})
    assert [(p.text, p.t, p.origin) for p in out] == [(points[0]["text"], 15, "ai")]
    assert "- API Server" in fake.prompts[0]
    assert reword(fake, SLIDE, {"points": points[:1]}, written=out) == [], "it is in the note already"


def test_labels_of_a_diagram_are_not_worth_a_request(fake):
    assert reword(fake, ["GPU", "Node Group", "API Server"]) == [] and not fake.prompts


@pytest.mark.parametrize("problem", [ValueError("broken"), ProviderError("gone"), {"points": None}, {}])
def test_a_slide_that_cannot_be_explained_costs_nothing_else(fake, problem):
    assert reword(fake, SLIDE, problem) == []


def test_a_fact_that_is_only_on_the_slide_keeps_its_time(fake):
    slide = ["Default kubelet port 10250"]
    out = reword(fake, slide, {"points": [{"text": "Default kubelet port: 10250", "lines": []}]})
    assert [(p.text, p.t) for p in out] == [("Default kubelet port: 10250", 7)]


def test_no_raw_text_between_the_notes_of_a_model(fake, monkeypatch):
    said = [
        *SAID,
        "Never mix a large and a 48xlarge in one node group.",
        "We could have a GPU node group for workloads that require GPU.",
        "Remember that many small node groups make Cluster Autoscaler scale inefficiently.",
    ]
    slide = ["EKS Cluster", "EC2 Instance", "API Server", "Node Group"]
    lines = [OcrLine(x, 60 + 40 * bool(n), 40 + n * 70, 600, 30 if n else 55) for n, x in enumerate(slide)]
    lesson = LessonData(
        Lesson(1, "k", "", "Node groups"),
        [Cue(n * 5, n * 5 + 5, text) for n, text in enumerate(said)],
        [Frame(1, 2, "", lines=lines, text="\n".join(slide))],
    )
    monkeypatch.setitem(PART, "points", [{"text": "AWS automates upgrades of managed node groups.", "lines": [1]}])
    monkeypatch.setitem(FINAL, "takeaways", [])
    monkeypatch.setitem(FINAL, "questions", [])
    note = generate(lesson)
    assert [p.text for t in note.topics for p in t.points] == ["AWS automates upgrades of managed node groups."]
    text = Renderer(lesson, note, BUILT_IN["study"], short=False, times=False).render()
    for raw in ("API Server", "We could have", "absolute biggest", "Let's show", "Fill in the gap"):
        assert raw not in text, raw


def test_no_quote_takes_the_place_of_missing_takeaways(fake, data, monkeypatch):
    monkeypatch.setitem(FINAL, "takeaways", [{"text": "This is the most important setting."}])
    note = generate(data)
    assert note.takeaways == []
    assert any("Advice from the instructor" in p for p in fake.prompts), "the model gets it as material"
    text = Renderer(data, note, BUILT_IN["study"], short=True, times=False).render()
    assert "Important takeaways" not in text


def test_what_needs_the_video_is_no_takeaway():
    for text in (SAID[1], SAID[2], "It is handy for testing on nodes.", "That's the main benefit you get."):
        assert not _stands_alone(text), text
    for text in (
        "IT teams patch every node monthly.",
        "Never share passwords.",
        "This policy allows one bucket only.",
        "I/O limits slow the nodes.",
        "Sort nodes by their size.",
        "Italy hosts one AWS region.",
    ):
        assert _stands_alone(text), text
    source = Source([Sentence(text, n, n) for n, text in enumerate(SAID)])
    assert _quoted(SAID[4], source)
    assert not _quoted("The biggest benefit of managed node groups is managed upgrades.", source)
    assert not _quoted("Pods move from the old nodes to the new nodes.", source), "short ones may use the same words"
