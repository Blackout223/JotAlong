import pytest
from auto_captions import rolling_vtt
from lesson_script import SCRIPT
from lessoncairn_basic.engine import RulesEngine
from lessoncairn_basic.extract import find_commands, find_snippets, screen_command, spoken_commands
from lessoncairn_basic.text import clean_sentence, find_tools
from lessoncairn_core.models import Frame, Lesson, LessonData, OcrLine
from lessoncairn_core.timeline import Sentence, merge_sources, parse_subtitles, to_sentences


def frame(t: float, lines: list[str], id: int = 1) -> Frame:
    boxes = [
        OcrLine(x.strip(), 40 + (len(x) - len(x.lstrip())) * 14, 60 + 36 * i, 14 * len(x.strip()), 28, 0.98)
        for i, x in enumerate(lines)
    ]
    return Frame(id, t, "", lines=boxes, text="\n".join(lines))


def lesson(cues, frames=()) -> LessonData:
    info = Lesson(1, "k", "https://learn.test/1", "Services", "Kubernetes")
    return LessonData(info, merge_sources(cues), list(frames))


@pytest.fixture
def script_cues():
    out, t = [], 0.0
    for _, text in SCRIPT:
        out.append(f"{int(t // 60):02d}:{t % 60:06.3f} --> {int((t + 5.5) // 60):02d}:{(t + 5.5) % 60:06.3f}\n{text}\n")
        t += 6
    return parse_subtitles("WEBVTT\n\n" + "\n".join(out))


def test_note_from_a_whole_lesson(script_cues):
    note = RulesEngine({}).generate(lesson(script_cues))
    terms = {c.term for c in note.concepts}
    assert {"Pod", "Deployment", "Service", "ClusterIP", "Rolling update"} <= terms
    assert any("never create Pods directly" in i.text for i in note.takeaways)
    assert any("checkout Pod crashes" in i.text for i in note.examples)
    assert len(note.topics) >= 3
    assert note.overview[0].text.startswith("In this lesson we're going to learn")


def test_every_sentence_comes_from_the_lesson(script_cues):
    """The promise of the model-free edition: it selects, it never writes."""
    said = " ".join(clean_sentence(s.text) for s in to_sentences(script_cues))
    note = RulesEngine({}).generate(lesson(script_cues))
    items = [
        *note.takeaways,
        *note.examples,
        *(c.definition for c in note.concepts),
        *(p for t in note.topics for p in t.points),
    ]
    assert items
    for item in items:
        assert item.text in said, item.text


def test_nothing_is_said_twice(script_cues):
    note = RulesEngine({}).generate(lesson(script_cues))
    texts = [i.text for i in (*note.takeaways, *(p for t in note.topics for p in t.points))]
    assert len(texts) == len(set(texts))
    everything = " ".join(texts).lower()
    for chatter in ("welcome back", "leave a review", "thanks for watching"):
        assert chatter not in everything


def test_automatic_captions_without_punctuation():
    note = RulesEngine({}).generate(lesson(parse_subtitles(rolling_vtt())))
    assert {"Virtual environment", "Pip", "Requirements file"} <= {c.term for c in note.concepts}
    assert any(i.text.startswith("Always pin the versions") for i in note.takeaways)


def test_empty_lesson():
    note = RulesEngine({}).generate(lesson([]))
    assert note.topics == [] and note.overview == []


@pytest.mark.parametrize(
    ("line", "command"),
    [
        ("$ kubectl get pods -A", "kubectl get pods -A"),
        ("root@node1:~# systemctl restart nginx", "systemctl restart nginx"),
        ("(venv) sam@pc:~/app$ python main.py", "python main.py"),
        ("PS C:\\Users\\Sam> Get-Service", "Get-Service"),
        ("docker run -p 80:80 nginx", "docker run -p 80:80 nginx"),
        ("sudo apt install nginx", "sudo apt install nginx"),
        ("Docker is a container platform", ""),
        ("git is a version control system.", ""),
        ("make sure you save", ""),
        ("Price: $ 20 per month", ""),
        ("deployment.apps/web created", ""),
    ],
)
def test_commands_on_screen(line, command):
    assert screen_command(line) == command


@pytest.mark.parametrize(
    ("said", "commands"),
    [
        ("Now run kubectl get pods to see them.", ["kubectl get pods"]),
        ("Docker is a tool and git is another one.", []),
        ("Type docker build and then docker push.", ["docker build", "docker push"]),
        ("The go mod file lists them.", ["go mod"]),
    ],
)
def test_commands_in_speech(said, commands):
    assert [c.code for c in spoken_commands(Sentence(said, 0, 5))] == commands


def test_command_captured_while_typed_is_kept_once():
    frames = [
        frame(10, ["$ kubectl get po"]),
        frame(13, ["$ kubectl get pods -n web"]),
        frame(20, ["$ kubectl get pods -n web", "$ kubectl logs web-1"]),
        frame(25, ["$ kubectl logs web-2"]),
    ]
    assert [(c.code, c.t) for c in find_commands([], frames)] == [
        ("kubectl get pods -n web", 10),
        ("kubectl logs web-1", 20),
        ("kubectl logs web-2", 25),
    ]


def test_yaml_keeps_its_indentation():
    code = ["apiVersion: v1", "kind: Service", "spec:", "  ports:", "    - port: 80", "      targetPort: 8080"]
    found = find_snippets([frame(5, code)])
    assert [(c.lang, c.code) for c in found] == [("yaml", "\n".join(code))]


def test_growing_file_is_kept_once_in_full():
    code = [
        "FROM python:3.12",
        "WORKDIR /app",
        "COPY . .",
        "RUN pip install -r requirements.txt",
        'CMD ["python", "app.py"]',
    ]
    found = find_snippets([frame(5, code[:3]), frame(9, code), frame(12, code[:4])])
    assert [(c.lang, c.code, c.t) for c in found] == [("dockerfile", "\n".join(code), 5)]


def test_slides_are_not_code():
    assert (
        find_snippets([frame(1, ["What is a Pod?", "Smallest unit", "One or more containers", "Shared network"])]) == []
    )


def test_cleaning_changes_no_meaning():
    assert clean_sentence("So, um, basically a Pod is, you know, ephemeral.") == "A Pod is ephemeral."
    assert clean_sentence("kubectl get pods lists them") == "kubectl get pods lists them"
    assert clean_sentence("It was 10 10 times") == "It was 10 10 times"


def test_plain_words_are_not_tools():
    assert find_tools("You have to go and express how you react to a flask of rust") == []
    assert set(find_tools("We write it in Go and deploy on k8s with Terraform")) == {"Go", "Kubernetes", "Terraform"}


@pytest.mark.parametrize(
    ("read", "meant"),
    [
        ("$ kubectl get pods -1 app=web", "kubectl get pods -l app=web"),
        ("$ git log -1 --format=%h", "git log -1 --format=%h"),
        ("$ ls -1 docs", "ls -1 docs"),
        ("$ kubectl apply_-f_deployment.yaml", "kubectl apply -f deployment.yaml"),
        ("$ kubectl apply -f my_app.yaml", "kubectl apply -f my_app.yaml"),
    ],
)
def test_options_misread_by_ocr(read, meant):
    assert screen_command(read) == meant


def test_verbs_are_not_main_terms():
    from lessoncairn_basic.text import key_phrases
    from lessoncairn_core.timeline import Sentence

    lines = [
        "A Service keeps the same address.",
        "A Deployment keeps the Pods alive behind the Service.",
        "The Service reaches our Pods.",
        "Traffic reaches your Deployment.",
    ]
    found = key_phrases([Sentence(text, n, n + 1) for n, text in enumerate(lines)])
    assert {"Service", "Pods", "Deployment"} <= set(found) and not {"keeps", "reaches"} & set(found)


def test_a_term_known_from_another_lesson_is_a_concept_here_too():
    from lessoncairn_basic.extract import find_concepts
    from lessoncairn_core.timeline import Sentence

    lines = [Sentence("A Pod is the smallest unit on a cluster.", 5, 9)]
    assert not find_concepts(lines, [])
    assert [c.term for c in find_concepts(lines, [], known=["Pods"])] == ["Pod"]


def test_a_textbook_definition_counts_even_when_said_once():
    from lessoncairn_basic.extract import find_concepts
    from lessoncairn_core.timeline import Sentence

    lines = [
        "Phishing is an attack that tricks people into giving away passwords.",
        "A threat is anything that could use a vulnerability to cause harm.",
        "Least privilege is the rule that every program gets only the access it needs.",
        "The building is a place that we visit later.",
        "Lunch is a bit late today, sorry about that.",
    ]
    found = find_concepts([Sentence(text, n, n + 1) for n, text in enumerate(lines)], [])
    assert [c.term for c in found] == ["Phishing", "Threat", "Least privilege"]


def test_only_brackets_are_added_to_json():
    import json

    from lessoncairn_basic.extract import close_json

    seen = '"Statement": [\n  {\n    "Action": "s3:GetObject",\n    "Resource": "a]{b"'
    whole = close_json(seen)
    assert json.loads(whole) == {"Statement": [{"Action": "s3:GetObject", "Resource": "a]{b"}]}
    assert [x.strip() for x in seen.split("\n")] == [x.strip() for x in whole.split("\n")][1:5]
    assert whole.split("\n")[-3:] == ["    }", "  ]", "}"]
    assert close_json('{\n  "a": 1,') == "" and close_json('{"a": ]') == ""
