"""How people really talk: no punctuation, half sentences, remarks that only matter at that moment.

The sentences are made up, in the manner of recorded tutorials.
"""

from jotalong_basic.engine import RulesEngine, ask
from jotalong_basic.extract import find_commands, find_concepts, is_vague
from jotalong_basic.spoken import reads_well, with_capitals
from jotalong_basic.text import clean_sentence
from jotalong_core.models import Cue, Frame, Lesson, LessonData, OcrLine
from jotalong_core.render import code_block, define
from jotalong_core.timeline import Sentence, to_sentences


def cues(text: str, size: int = 7) -> list[Cue]:
    words = text.split()
    return [Cue(i / 3, (i + size) / 3, " ".join(words[i : i + size])) for i in range(0, len(words), size)]


def sentences(*texts: str) -> list[Sentence]:
    return [Sentence(t, i * 6.0, i * 6.0 + 6) for i, t in enumerate(texts)]


def test_captions_without_punctuation_are_cut_where_sentences_end():
    said = (
        "okay so today we are going to scan our own server with a port scanner "
        "now the first thing we need is the address of the server "
        "so let's open the terminal and type the name of the tool "
        "and then you can see that three ports are open "
        "but we only want people to reach the web server "
        "so i'm going to close the other two in the firewall"
    )
    starts = [s.text.split()[0] for s in to_sentences(cues(said))]
    assert starts == ["Okay", "Now", "So", "And", "But", "So"]


def test_no_sentence_ends_on_a_word_that_leads_on():
    said = " ".join(["the server sends the key to the client and the client checks it with the"] * 20)
    for sentence in to_sentences(cues(said))[:-1]:
        assert sentence.text.rstrip(".").split()[-1] not in {"the", "to", "and", "with"}


def test_words_are_never_lost_or_changed():
    said = " ".join(f"word{i} so i think" for i in range(300))
    again = " ".join(s.text for s in to_sentences(cues(said)))
    assert again.replace(".", "").lower() == said


def test_remarks_of_the_moment_are_not_takeaways():
    for text in (
        "Make sure you can do that if you can.",
        "Instead of the word street, I'm using road.",
        "Don't forget that this is a log here.",
        "The content of this isn't particularly important.",
    ):
        assert is_vague(text), text
    for text in (
        "Never store an access key in the source code of an application.",
        "Make sure the bucket policy blocks public access.",
        "You should always rotate the keys of a service account.",
    ):
        assert not is_vague(text), text


def test_definitions_in_the_middle_of_a_sentence():
    found = find_concepts(
        sentences(
            "The first part of the score is the TF, which is the term frequency.",
            "You merge the two branches, and a merge is a process that joins two lines of work.",
            "A honeypot fundamentally is a machine that attackers are meant to find.",
        ),
        ["TF", "merge", "honeypot"],
    )
    assert {c.term: c.definition.text for c in found} == {
        "TF": "TF is the term frequency.",
        "Merge": "A merge is a process that joins two lines of work.",
        "Honeypot": "A honeypot fundamentally is a machine that attackers are meant to find.",
    }
    assert ask(found[1]) == "What is a merge?"


def shell(t: float, *lines: str) -> Frame:
    boxes = [OcrLine(x, 40, 60 + 36 * i, 14 * len(x), 28, 0.98) for i, x in enumerate(lines)]
    return Frame(1, t, "", lines=boxes, text="\n".join(lines))


def test_a_command_comes_with_what_the_instructor_said_about_it():
    said = sentences(
        "Let's look at who can reach this machine right now.",
        "The nmap scan with the service option shows which version runs behind each open port.",
        "Never scan a network that you have no permission to test.",
    )
    command = find_commands(said, [shell(8, "$ nmap --service 10.0.0.5")])[0]
    assert command.said == said[1].text
    assert command.said_at == said[1].start
    assert f"> {said[1].text} *(said at 00:06)*" in code_block(command, "From the screen")
    unrelated = find_commands(said, [shell(8, "$ docker images")])[0]
    assert unrelated.said == ""


def test_questions_about_commands_have_an_answer():
    said = sentences("The nmap scan with the service option shows which version runs behind each open port.")
    data = LessonData(
        Lesson(1, "k", "https://learn.test/1", "Scanning", "Security"),
        [Cue(s.start, s.end, s.text) for s in said],
        [shell(3, "$ nmap --service 10.0.0.5")],
    )
    questions = RulesEngine({}).generate(data).questions
    assert next(q for q in questions if "nmap --service" in q.question).answer == said[0].text
    assert all(q.answer for q in questions)


def test_lines_that_were_cut_badly_are_left_out():
    for text in (
        "Meant that the server did not need a key.",
        "We can stop the attack with a firewall however.",
        "You see the port here you have two choices for the rule.",
        "The scan counts one two three four five six ports.",
        "It is like a door like a very small door.",
    ):
        assert not reads_well(text), text
    for text in (
        "A firewall blocks traffic that no rule allows.",
        "Never share a private key, because anyone who has it can sign in as you.",
        "The first scan is slow and the second one uses the saved results.",
    ):
        assert reads_well(text), text


def test_names_get_their_capitals_but_commands_do_not():
    assert with_capitals("the api runs on kubernetes with python") == "the API runs on Kubernetes with Python"
    assert with_capitals("then docker run starts it") == "then docker run starts it"
    assert with_capitals("we pip install flask and open server.python") == "we pip install flask and open server.python"
    assert with_capitals("keep the key in a vault") == "keep the key in a vault"


def test_spoken_filler_is_removed_and_the_rest_stays():
    assert clean_sentence("So we can go ahead and close the port, okay.") == "We can close the port."
    assert clean_sentence("We have we have two rules.") == "We have two rules."
    assert clean_sentence("The port is on the right.") == "The port is on the right."
    assert clean_sentence("Run it 10 20 10 20 times.") == "Run it 10 20 10 20 times."


def test_a_definition_shows_its_term_once():
    assert define("Firewall", "A firewall is a filter for traffic.") == "A **firewall** is a filter for traffic."
    assert define("traffic flow", "Users reach the firewall first.").startswith("**Traffic flow**: Users")
    assert define("TLS", "It protects data on its way.") == "**TLS**: It protects data on its way."
