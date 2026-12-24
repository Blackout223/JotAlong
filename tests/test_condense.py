"""The short form: every fact once, and nothing that is hard to remember."""

from jotalong_core.condense import condense, first_sentences, same
from jotalong_core.models import Code, Concept, Frame, Item, Lesson, LessonData, Note, Question, Topic, Visual
from jotalong_core.render import Renderer
from jotalong_core.templates import BUILT_IN

LONG = "One day somebody walked into the office and " + "talked and " * 20 + "left."


def note() -> Note:
    return Note(
        "Phishing",
        "ai",
        overview=[Item("Attackers trick people. They use trust. They do more.", None, "ai"), Item("Why.", None, "ai")],
        concepts=[
            Concept("Typosquatting", Item("Registering a name one letter away from a known site.", 8, "ai"), "A fake."),
            Concept("Smishing", Item("Phishing by text message.", 9, "said"), "Bad texts."),
        ],
        topics=[
            Topic(
                "Tricks",
                0,
                60,
                Item("About tricks.", None, "ai"),
                [
                    Item("Typosquatting", 5, "screen"),
                    Item("A type of URL hijacking", 5, "screen", 1),
                    Item(LONG, 7, "said", 1),
                    Item(LONG, 12),
                    Item("Check the address of the sender.", 15, "ai"),
                ],
                [1, 2, 3],
            )
        ],
        questions=[Question(f"Question {i}?", "Yes.", i) for i in range(9)],
        commands=[Code("ls", t=3, explanation="Lists files.", said="We type ls to see files", said_at=3)],
        visuals=[Visual(3, 20, "diagram", ["Users", "Server"], "Users reach the server. It answers.")],
    )


def test_a_term_on_a_slide_gets_its_meaning_once():
    full = note()
    short = condense(full)
    assert [c.term for c in short.concepts] == ["Smishing"]
    points = short.topics[0].points
    assert points[0].term == "Typosquatting" and "one letter away" in points[0].text
    assert [p.text for p in points[1:]] == ["A type of URL hijacking", "Check the address of the sender."]
    assert first_sentences(full.overview[0].text, 2) == short.overview[0].text and len(short.overview) == 1
    assert len(short.questions) == 5 and short.topics[0].summary is None
    assert short.commands[0].said == "" and short.visuals[0].description == "Users reach the server."
    assert short.topics[0].frame_ids == [1, 3]  # a diagram is never left out
    assert full == note()  # the full note is untouched


def test_a_topic_never_ends_up_empty():
    only = Note("x", "rules", topics=[Topic("A", 0, 60, points=[Item(LONG, 1)])])
    assert condense(only).topics[0].points


def test_without_times_nothing_is_left_of_them():
    lesson = Lesson(1, "k", "https://learn.test/1", "Phishing", time_link="https://learn.test/1?t={t}")
    frames = [Frame(i, i * 10, "") for i in (1, 2, 3)]
    for short in (True, False):
        text = Renderer(LessonData(lesson, [], frames), note(), BUILT_IN["study"], short=short, times=False).render()
        assert "?t=" not in text and "00:" not in text and "()" not in text and " at " not in text
        assert "Users, Server" not in text  # the words of a diagram stay in the search, not in the note
    assert "(frame:2)" in text


def test_same():
    assert same("Always check the sender address", "Check the address of the sender first")
    assert not same("Check the sender address", "Smishing uses text messages")
