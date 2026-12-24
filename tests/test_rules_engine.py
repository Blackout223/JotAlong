import re

import pytest
from auto_captions import rolling_vtt
from jotalong_basic.engine import RulesEngine
from jotalong_basic.extract import find_commands, find_snippets, screen_command, spoken_commands
from jotalong_basic.shorten import shorten, split_long
from jotalong_basic.slides import read_slide, read_slides
from jotalong_basic.text import clean_sentence, find_tools
from jotalong_core.models import Cue, Frame, Lesson, LessonData, OcrLine
from jotalong_core.render import Renderer
from jotalong_core.templates import BUILT_IN
from jotalong_core.timeline import Sentence, merge_sources, parse_subtitles, to_sentences
from lesson_script import SCRIPT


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
    assert any(i.text.startswith("Never create Pods directly") for i in note.takeaways)
    assert any("checkout Pod crashes" in i.text for i in note.examples)
    assert len(note.topics) >= 3
    assert note.overview[0].text.startswith("In this lesson we're going to learn")


def in_order(short: str, said: str) -> bool:
    """Is every word of the short line in what was said, in the same order?"""
    left = iter(re.findall(r"[\w'-]+", said.lower()))
    return all(any(word == other for other in left) for word in re.findall(r"[\w'-]+", short.lower()))


def test_every_word_comes_from_the_lesson(script_cues):
    """The promise of the model-free edition: it selects and shortens, it never writes."""
    said = {s.start: s.text for s in to_sentences(script_cues)}
    starts = sorted(said)
    note = RulesEngine({}).generate(lesson(script_cues))
    items = [
        *note.takeaways,
        *note.examples,
        *(c.definition for c in note.concepts),
        *(p for t in note.topics for p in t.points if p.t is not None),
    ]
    assert items
    for item in items:
        n = starts.index(item.t)
        assert in_order(item.text, " ".join(said[t] for t in starts[n : n + 2])), item.text


@pytest.mark.parametrize(
    "said,noted",
    [
        ("You can use a password manager in order to keep them apart.", "Use a password manager to keep them apart"),
        ("As we saw in the last demo, the token expires after an hour.", "The token expires after an hour"),
        ("You should never reuse a password.", "Never reuse a password"),
        ("As a good best practice, in fact, you would never share a key.", "Best practice: never share a key"),
        ("It is usually delivered by email or text message.", "Usually delivered by email or text message"),
        ("What we're going to do is open the log file and read it.", "Open the log file and read it"),
        ("To do that, we need to define a function first.", "To do that, define a function first"),
        ("The problem, of course, is the open port on the server here.", "The problem is the open port on the server"),
        ("Copy the finished code from over here.", "Copy the finished code from over here"),
        # Nothing here may change: taking words out would change what is meant.
        ("You can lose data when the disk fails.", "You can lose data when the disk fails"),
        ("You can only use one key per account.", "You can only use one key per account"),
        ("It is not really encrypted at all.", "It is not really encrypted at all"),
        ("You can't use a password twice.", "You can't use a password twice"),
        ("The packet is going to the wrong host.", "The packet is going to the wrong host"),
        ("This is not used by the server.", "This is not used by the server"),
    ],
)
def test_a_sentence_becomes_a_note(said, noted):
    assert shorten(said) == noted


def test_a_long_sentence_becomes_a_point_and_the_point_below_it():
    text = (
        "Check the address that a link in the message really points to before you open it,"
        " because the text of the link can show any address the sender likes"
    )
    assert split_long(text) == [text.split(", because")[0], "Because" + text.split(", because")[1]]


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
    from jotalong_basic.text import key_phrases
    from jotalong_core.timeline import Sentence

    lines = [
        "A Service keeps the same address.",
        "A Deployment keeps the Pods alive behind the Service.",
        "The Service reaches our Pods.",
        "Traffic reaches your Deployment.",
    ]
    found = key_phrases([Sentence(text, n, n + 1) for n, text in enumerate(lines)])
    assert {"Service", "Pods", "Deployment"} <= set(found) and not {"keeps", "reaches"} & set(found)


def test_a_term_known_from_another_lesson_is_a_concept_here_too():
    from jotalong_basic.extract import find_concepts
    from jotalong_core.timeline import Sentence

    lines = [Sentence("A Pod is the smallest unit on a cluster.", 5, 9)]
    assert not find_concepts(lines, [])
    assert [c.term for c in find_concepts(lines, [], known=["Pods"])] == ["Pod"]


def test_a_textbook_definition_counts_even_when_said_once():
    from jotalong_basic.extract import find_concepts
    from jotalong_core.timeline import Sentence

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

    from jotalong_basic.extract import close_json

    seen = '"Statement": [\n  {\n    "Action": "s3:GetObject",\n    "Resource": "a]{b"'
    whole = close_json(seen)
    assert json.loads(whole) == {"Statement": [{"Action": "s3:GetObject", "Resource": "a]{b"}]}
    assert [x.strip() for x in seen.split("\n")] == [x.strip() for x in whole.split("\n")][1:5]
    assert whole.split("\n")[-3:] == ["    }", "  ]", "}"]
    assert close_json('{\n  "a": 1,') == "" and close_json('{"a": ]') == ""


def slide(t: float, title: str, points: list[str], id: int = 1, extra=()) -> Frame:
    """A slide as text recognition returns it. A point that starts with a space sits one level deeper."""
    lines = [OcrLine(title, 80, 60, 500, 70, 0.98)]
    for i, text in enumerate(points):
        deep = text.startswith(" ")
        size = 34 if deep else 40
        lines.append(OcrLine(text.strip(), 150 if deep else 90, 190 + 62 * i, 18 * len(text), size, 0.95))
    lines += [OcrLine("© 2026 Example Training", 80, 1020, 300, 18, 0.95), *extra]
    return Frame(id, t, "", lines=lines, text="\n".join(x.text for x in lines))


WEB_PAGE = [
    OcrLine(text, x, y, 200, h, 0.95)
    for text, x, y, h in [
        ("mailhost", 1100, 200, 60),
        ("Email address", 1100, 330, 20),
        ("Password", 1100, 390, 20),
        ("LOG IN", 1110, 450, 22),
    ]
]

FAKE_MESSAGES = slide(
    8,
    "Baiting",
    ["■ A tempting offer with a trap inside", " -Often left on a USB stick", "■ Look before you open"],
    1,
    WEB_PAGE,
)


def test_points_of_a_slide_are_read_with_their_depth():
    read = read_slide(FAKE_MESSAGES)
    assert read.title == "Baiting"
    assert read.points == [
        (0, "A tempting offer with a trap inside"),
        (1, "Often left on a USB stick"),
        (0, "Look before you open"),
    ]


def test_dashes_at_the_same_edge_as_the_bullets_are_deeper():
    """The boxes of a real slide, with other words. Its "■" were not read, and "–" starts just as far left."""
    boxes = [("A lure that people cannot resist", 38, 140, 55), ("–Often a free USB stick", 42, 195, 50)]
    boxes += [
        ("-Works well on the curious", 44, 246, 42),
        ("Don't be tempted", 40, 310, 48),
        ("-Check theURL", 44, 365, 43),
    ]
    lines = [OcrLine("Baiting", 40, 23, 198, 65), *(OcrLine(t, x, y, len(t) * 20, h) for t, x, y, h in boxes)]
    assert read_slide(Frame(1, 1, "", lines=[*lines, *WEB_PAGE])).points == [
        (0, "A lure that people cannot resist"),
        (1, "Often a free USB stick"),
        (1, "Works well on the curious"),
        (0, "Don't be tempted"),
        (1, "Check the URL"),
    ]


def test_a_name_in_lower_case_is_a_point_of_its_own():
    read = read_slide(slide(5, "Deployments", ["Keep the number of Pods", "Rolling updates", "maxUnavailable"]))
    assert [text for _, text in read.points] == ["Keep the number of Pods", "Rolling updates", "maxUnavailable"]


def test_a_slide_that_fills_up_is_one_slide():
    points = ["• First comes the lure", "• Then comes the hook", "• Then the account is gone"]
    read = read_slides([slide(5, "The attack", points[:2]), slide(20, "The attack", points, 2)])
    assert [(s.t, len(s.points)) for s in read] == [(5, 3)]


@pytest.mark.parametrize(
    "lines",
    [
        ["$ ls -l", "- rw-r--r-- notes.txt", "- rw-r--r-- plan.txt"],
        ["spec:", "  containers:", "  - name: web", "  - name: db"],
    ],
)
def test_terminals_and_yaml_are_not_slides(lines):
    note = RulesEngine({}).generate(lesson([Cue(0, 5, "Here is what we have.")], [frame(1, lines)]))
    assert not [p for t in note.topics for p in t.points if p.origin == "screen"]


def test_slides_lead_the_note():
    said = [
        (2, "Baiting works because people are curious about what they find."),
        (20, "In that previous example, the attacker was hoping that I would log in."),
        (30, "My address there is an example.com address, and an example.com address is a test address."),
        (45, "This is obviously a message for somebody who has an account there."),
        (60, "Now the attacker gets to the person through the phone instead."),
        (
            70,
            "We refer to this type of baiting as phone baiting, or call baiting, where someone rings you with an offer.",
        ),
        (85, "Somebody waits at the door with a heavy box until an employee holds it open. "),
        (95, "We call this tailgating."),
        (110, "Baiting is still one of the most common attacks on a company."),
    ]
    cues = [Cue(t, t + 8, text) for t, text in said]
    page = Frame(2, 30, "", lines=WEB_PAGE, text="mailhost\nhttps://example.com")
    second = slide(58, "Other ways in", ["■ Quid pro quo", " - A service in return for a password", "■ Tailgating"], 3)
    data = lesson([], [FAKE_MESSAGES, page, second])
    data.cues, data.lesson.title = cues, "Baiting"
    note = RulesEngine({}).generate(data)

    assert [t.title for t in note.topics] == ["Baiting", "Other ways in"]  # not "mailhost"
    first = note.topics[0].points
    assert [p.text for p in first if p.origin == "screen"][0] == "A tempting offer with a trap inside"
    everything = " ".join(p.text for t in note.topics for p in t.points)
    assert "previous example" not in everything and "obviously" not in everything
    terms = {c.term: c.definition.text for c in note.concepts}
    assert terms["Baiting"].startswith("A tempting offer with a trap inside")
    assert terms["Phone baiting"] == "Phone baiting, or call baiting: someone rings you with an offer"
    assert terms["Tailgating"].startswith("Tailgating: Somebody waits at the door")
    assert "Quid pro quo" not in terms  # the instructor never said it
    assert not any("example.com" in t for t in terms)
    assert note.overview[0].text.startswith("Baiting: A tempting offer")
    assert "HTTPS" not in note.tools
    assert [v.kind for v in note.visuals] == ["slide", "picture", "slide"]


def test_bullets_that_text_recognition_missed():
    """Boxes as RapidOCR returned them for a slide with "■" and "–" bullets: it read none of the "■"."""
    boxes = [
        ("Baiting and other lures", 44, 30, 60),
        ("A tempting offer with a trap", 49, 129, 35),
        ("- Often left on a USB stick", 88, 179, 26),
        ("- Works well on the curious", 87, 220, 28),
        ("Don't be fooled", 80, 263, 29),
        ("- Check who sent it", 88, 311, 26),
        ("– Ask before you plug it in, even when the label on the", 87, 353, 29),
        ("stick looks official", 119, 395, 27),
        ("Report it to the help desk", 50, 443, 32),
    ]
    lines = [*(OcrLine(text, x, y, len(text) * h * 0.45, h, 0.98) for text, x, y, h in boxes), *WEB_PAGE]
    assert read_slide(Frame(1, 1, "", lines=lines)).points == [
        (0, "A tempting offer with a trap"),
        (1, "Often left on a USB stick"),
        (1, "Works well on the curious"),
        (0, "Don't be fooled"),
        (1, "Check who sent it"),
        (1, "Ask before you plug it in, even when the label on the stick looks official"),
        (0, "Report it to the help desk"),
    ]


def test_what_was_said_sits_below_the_point_it_explains():
    attack = slide(
        2,
        "Ways in",
        ["■ Tailgating", " - Walking in behind an employee", "■ Quid pro quo", " - A service in return for a password"],
    )
    said = [
        (3, "There are two ways into a building that every company should know about."),
        (12, "Quid pro quo is when somebody offers free help so that you hand over your password."),
        (24, "The person I met looked at the badge and asked for my name at the door."),
        (36, "Somebody waits at the door with a heavy box until an employee holds it open."),
        (48, "We call this tailgating."),
    ]
    data = lesson([], [attack])
    data.cues = [Cue(t, t + 8, text) for t, text in said]
    note = RulesEngine({}).generate(data)
    points = [(p.level, p.text) for t in note.topics for p in t.points]
    waits = (1, "Somebody waits at the door with a heavy box until an employee holds it open")
    assert points.index((0, "Tailgating")) < points.index(waits) < points.index((0, "Quid pro quo"))
    assert points[-1][0] in (0, 1) and any(x.startswith("When somebody offers free help") for _, x in points)
    assert not any("badge" in x for _, x in points)  # what happened that day is not a note
    outline = Renderer(data, note, BUILT_IN["study"]).render()
    assert outline.count("On the slide at") == 1
