"""The study layout: every topic with its own definitions, commands and files."""

import re

import pytest
from jotalong_core.condense import condense
from jotalong_core.documents.kinds import Handbook
from jotalong_core.exporters.base import folds
from jotalong_core.models import Code, Comparison, Concept, Item, Lesson, LessonData, Note, Question, Topic
from jotalong_core.render import Renderer
from jotalong_core.templates import BUILT_IN, load_templates

PODS = Code("kubectl get pods", "bash", 70, output="NAME  READY\nweb   1/1")


def note(**more) -> Note:
    out = Note("Updates", "ai:test")
    out.overview = [Item("How to update without downtime.", 1, "ai")]
    out.takeaways = [Item("Never create Pods by hand.", 2, "ai")]
    out.concepts = [
        Concept("Pod", Item("The smallest unit to deploy.", 5, "ai"), "A lunch box."),
        Concept("Service", Item("A stable address for clients.", 65, "ai")),
        Concept("Cluster", Item("A group of machines.", None, "extra")),
    ]
    out.topics = [
        Topic("Pods", 3, 60, points=[Item("Pods can be replaced at any time.", 9, "ai")]),
        Topic("Reaching them", 60, 120, points=[Item("Traffic finds its target by label.", 66, "ai")]),
    ]
    out.commands = [PODS]
    out.questions = [Question("Why use a Service?", "Its address stays.", 65, "ai")]
    out.tools = ["kubectl"]
    for key, value in more.items():
        setattr(out, key, value)
    return out


def show(made: Note, short=True, times=False, template=BUILT_IN["study"]) -> str:
    lesson = Lesson(1, "k", "https://learn.test/1", "Updates", "Kubernetes")
    return Renderer(LessonData(lesson, []), made, template, short=short, times=times).render()


def section(text: str, name: str) -> str:
    return re.split(r"^## ", text.split(f"## {name}\n", 1)[1], maxsplit=1, flags=re.M)[0]


def test_order_and_place():
    text = show(note())
    names = re.findall(r"^## (.*)$", text, re.M)
    assert names == ["Summary", "Must remember", "Key concepts", "Pods", "Reaching them", "Test yourself"]
    assert "**Pod**" in section(text, "Pods") and "A lunch box" not in section(text, "Reaching them")
    assert "**Service**" in section(text, "Reaching them") and "kubectl get pods" in section(text, "Reaching them")
    assert "**Cluster**" in section(text, "Key concepts") and "**Pod**" not in section(text, "Key concepts")
    assert text.rstrip().split("\n\n")[-1].startswith("> [!abstract]- About this note")


@pytest.mark.parametrize("short", [True, False])
@pytest.mark.parametrize("times", [True, False])
def test_nothing_is_lost_or_told_twice(short, times):
    odd = [
        Code("kubectl apply -f a.yaml", "bash", 1),  # before the first topic
        Code("helm list", "bash", 500),  # after the last
        Code("kubectl top nodes", "bash", None),  # nobody knows when
        PODS,
    ]
    text = show(note(commands=odd, snippets=[Code("a: 1\nb: 2", "yaml", 80, name="a.yaml")]), short, times)
    for code in ("kubectl apply -f a.yaml", "helm list", "kubectl top nodes", "a: 1\nb: 2"):
        assert len(re.findall(rf"^{re.escape(code)}$", text, re.M)) == 1, code
    assert "kubectl top nodes" in section(text, "Commands and code")
    for definition in ("smallest unit", "stable address", "group of machines"):
        assert text.count(definition) == 1, definition


def test_a_lesson_without_topics_keeps_its_commands():
    text = show(note(topics=[]))
    assert "kubectl get pods" in section(text, "Commands and code") and "smallest unit" in text


def test_commands_share_a_block_and_stay_exact():
    more = [PODS, Code("kubectl rollout undo deployment/web", "bash", 71, output="rolled back")]
    text = show(note(commands=more))
    assert "```bash\nkubectl get pods\nkubectl rollout undo deployment/web\n```" in text
    assert text.count("Output on screen") == 1 and "> $ kubectl get pods\n> NAME  READY" in text


@pytest.mark.parametrize(
    ("code", "told"),
    [
        (Code("kubectl delete pod web", "bash", 71), "deletes data"),
        (Code("kubectl scale x", "bash", 71, explanation="Changes the number of Pods."), "Changes the number of Pods."),
        (Code("kubectl logs web", "bash", 71, doubts=["Line 1 was hard to read."]), "hard to read"),
        (Code("kubectl logs web", "bash", 71, origin="said"), "check the spelling"),
        (Code("kubectl logs web", "bash", 71, original="kubectl 1ogs web"), "and corrected"),
    ],
)
def test_what_must_be_said_about_a_command_is_never_lost_in_a_block(code, told):
    text = show(note(commands=[PODS, code, Code("kubectl version", "bash", 72)]))
    assert told in text
    assert f"```bash\n{code.code}\n```" in text, "it has a block of its own"


def test_a_warning_about_the_note_stays_on_top():
    text = show(note(warnings=["The AI model was not used."]))
    assert text.index("The AI model was not used.") < text.index("## Summary")
    assert text.count("About this note") == 1


def test_a_term_in_a_table_is_not_defined_again():
    both = [Comparison(["Pod", "Service"], [["Lives", "Briefly", "Long"], ["Address", "Changes", "Stays"]])]
    text = show(note(comparisons=both))
    assert text.index("## Side by side") < text.index("## Pods\n") and "| **Lives** | Briefly | Long |" in text


def test_a_lone_label_is_left_out_but_a_list_stays():
    def points(*texts):
        made = note(topics=[Topic("Slide", 0, 60, points=[Item(x, 3, "screen") for x in texts])], concepts=[])
        return [p.text for p in condense(made).topics[0].points]

    assert points("GPU", "Keep three Pods running") == ["Keep three Pods running"]
    assert points("Virus", "Worm", "Trojan horse") == ["Virus", "Worm", "Trojan horse"]
    assert points("GPU") == ["GPU"], "a topic never becomes empty"


def test_a_recap_is_left_out():
    points = [
        Item("Keep three Pods running", 3, "screen"),
        Item("Recap", 4, "screen"),
        Item("Use labels", 4, "screen", 1),
    ]
    made = condense(note(topics=[Topic("Slide", 0, 60, points=points)], concepts=[]))
    assert [p.text for p in made.topics[0].points] == ["Keep three Pods running"]
    made = condense(note(topics=[Topic("Slide", 0, 60, points=points[1:])], concepts=[]))
    assert [p.text for p in made.topics[0].points] == ["Recap", "Use labels"], "the only thing on the slide stays"


def test_other_templates_keep_their_layout(tmp_path):
    text = show(note(), template=BUILT_IN["concise"])
    assert "## Technical notes\n\n**Tools and technologies:** kubectl\n\n### Commands" in text
    (tmp_path / "templates").mkdir()
    for name, line in (("old", ""), ("new", "by_topic = true\n")):
        (tmp_path / "templates" / f"{name}.toml").write_text(f'{line}sections = ["topics", "technical"]\n', "utf-8")
    own = load_templates(tmp_path)
    assert "## Lesson notes\n\n### Pods" in show(note(), template=own["old"])
    assert "kubectl get pods" in section(show(note(), template=own["new"]), "Reaching them")


def test_folds_for_markdown_viewers():
    text = "> [!question]- What does `a<b` do \\*here\\*?\n> It *works*.\n\nEnd\n\n```text\n> [!note]- code\n```"
    assert folds(text) == (
        "<details>\n<summary>What does <code>a&lt;b</code> do *here*?</summary>\n\nIt *works*.\n\n</details>"
        "\n\nEnd\n\n```text\n> [!note]- code\n```"
    )
    assert folds("> [!note]- <script>x</script>\n> y").count("<script") == 0
    assert folds("> [!abstract] Open\n> x") == "> [!abstract] Open\n> x"


def test_an_edited_note_brings_no_questions_into_a_handbook():
    class Course:
        edited = {1: show(note())}

    text = Handbook({})._lesson(Course, Lesson(1, "k", "", "Updates"), note())
    assert "Reaching them" in text and "Why use a Service?" not in text and "About this note" not in text
