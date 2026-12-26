"""An example plugin for JotAlong: a kind of document and a file format, each with a setting of its own."""

import re
import textwrap

from jotalong_core.documents import Chapter
from jotalong_core.plugins import Setting


class WordList:
    name = "wordlist"
    label = "Word list"
    description = "Every term of the course from A to Z, with a chapter for each letter."
    settings_fields = [Setting("lessons", "Name the lesson that explains each word", True)]

    def __init__(self, settings):
        self.lessons = settings["own"]["lessons"]

    def build(self, course):
        words = {}
        for lesson, note in course.notes:
            for concept in note.concepts:
                words.setdefault(concept.term, (concept.definition, lesson))  # the first lesson explains it best
        letters = {}
        for word in sorted(words, key=str.lower):
            meaning, lesson = words[word]
            line = f"- **{word}**: {meaning.text}"
            if self.lessons:
                line += f" ({course.link(lesson, meaning.t)})"
            letters.setdefault(word[0].upper(), []).append(line)
        return [Chapter(f"letter:{letter}", letter, "\n".join(lines)) for letter, lines in letters.items()]


class PlainText:
    name = "text"
    label = "Plain text"
    suffix = ".txt"
    settings_fields = [Setting("width", "Letters on each line", 80, help="0 does not break lines.")]

    def __init__(self, settings):
        self.width = settings["own"]["width"]

    @staticmethod
    def available():
        return True, ""

    def write(self, document, target):
        text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", document.markdown)  # no pictures
        text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text).replace("**", "")  # links without their address
        if self.width:
            text = "\n".join(textwrap.fill(line, self.width) for line in text.split("\n"))
        target.write_text(text, encoding="utf-8")
