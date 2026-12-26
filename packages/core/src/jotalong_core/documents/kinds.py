"""The built-in kinds of documents. All are put together by rules from lesson notes, so they work without AI.

A note that a model wrote brings its text and its labels along. Nothing is added here that no lesson said or showed:
a kind that finds nothing for a chapter leaves the chapter out.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from dataclasses import replace
from typing import Any

from .. import lab
from ..course import GuideCode, term_key
from ..effects import verify
from ..guide import GuideRenderer
from ..models import Code, Item, Lesson, LessonData, Note
from ..render import Renderer, about_visual, define, esc, fence, inline_code, relation_line, table
from ..risk import warning
from ..templates import Template
from .base import Chapter, Course

BEGINNING = "start"
SCREENSHOTS = 4  # in a chapter of the handbook


class _Kind:
    name = label = description = ""

    def __init__(self, settings: dict[str, Any]) -> None:
        self.settings = settings


def by_lesson(lesson: Lesson, title: str = "") -> tuple[str, str]:
    """The key and the title of a chapter about one lesson."""
    name = f"{lesson.number}. {lesson.title}" if lesson.number is not None else lesson.title
    return f"lesson:{lesson.id}", title or name


def joined(parts: Iterable[str]) -> str:
    return "\n\n".join(x for x in parts if x)


def _source(lesson: Lesson) -> str:
    if lesson.url.startswith("http"):
        return f"[Watch the lesson]({lesson.url.replace('(', '%28').replace(')', '%29').replace(' ', '%20')})"
    return ""


def deeper(text: str, by: int = 1) -> str:
    """Move the headings down, but not a # inside code."""
    out, inside = [], ""
    for line in text.split("\n"):
        mark = re.match(r"(?:> ?)*(`{3,})", line)
        if mark and not inside:
            inside = mark[1]
        elif mark and mark[1] == inside:
            inside = ""
        elif not inside and (heading := re.match(r"#{1,6}(?= )", line)):
            line = "#" * min(6, len(heading[0]) + by) + line[heading.end() :]
        out.append(line)
    return "\n".join(out)


def _points(note: Note) -> Iterator[tuple[Item, int]]:
    """Every sentence of a note with the number of its topic. Sentences outside of topics have -1."""
    for n, topic in enumerate(note.topics):
        for item in ([topic.summary] if topic.summary else []) + topic.points:
            yield item, n
    for item in [*(c.definition for c in note.concepts), *note.examples, *note.takeaways]:
        yield item, -1


class Handbook(_Kind):
    name = "handbook"
    label = "Handbook"
    description = "The whole course as one book: an introduction, a chapter for each lesson, and a glossary."

    template = Template(
        "handbook",
        "",
        ["overview", "marked", "concepts", "comparisons", "topics", "technical", "takeaways"],
    )
    left_out = ("Revision questions", "Flashcards", "Transcript", "Timestamps", "Screenshots")

    def build(self, course: Course) -> list[Chapter]:
        out = [Chapter(BEGINNING, "About this course", self._beginning(course))]
        for lesson, note in course.notes:
            text = joined([_source(lesson), self._lesson(course, lesson, note)])
            out.append(Chapter(*by_lesson(lesson), text))
        parts = GuideRenderer(course.guide, course.times)
        if words := parts.concepts_text():
            out.append(Chapter("glossary", "Glossary", words))
        return out

    def _beginning(self, course: Course) -> str:
        parts = GuideRenderer(course.guide, course.times)
        themes = deeper(parts.themes_text())
        return joined(
            [
                parts.overview_text(),
                f"### Lessons\n\n{parts.lessons_text()}",
                themes and f"### Themes\n\n{themes}",
                (tools := parts.tools_text()) and f"### Tools and technologies\n\n{tools}",
                (links := "\n".join(relation_line(r) for r in course.guide.relations))
                and f"### How the ideas connect\n\n{links}",
            ]
        )

    def _lesson(self, course: Course, lesson: Lesson, note: Note) -> str:
        if mine := course.edited.get(lesson.id):  # the words of the person count, not what was written before
            sections = re.split(r"^(?=## )", mine, flags=re.M)
            kept = [x for x in sections[1:] if not x.startswith(tuple(f"## {name}" for name in self.left_out))]
            return deeper("".join(kept).strip() or re.sub(r"^# .*\n", "", mine).strip())
        data = course.read(lesson.id) if course.read else LessonData(lesson, [])
        made = Renderer(data, note, self.template, SCREENSHOTS, short=True, times=course.times)
        return deeper("\n\n".join(made.sections()))


class CheatSheet(_Kind):
    name = "cheatsheet"
    label = "Cheat sheet"
    description = "Every command of the course in one place, by program, with what it does."

    def build(self, course: Course) -> list[Chapter]:
        return [
            Chapter(f"program:{program}", program, joined(self._entry(course, e) for e in entries))
            for program, entries in course.guide.commands.items()
        ]

    def _entry(self, course: Course, entry: GuideCode) -> str:
        code = entry.code
        about = f"{esc(code.explanation)} *(added by AI)*" if code.explanation else esc(code.said)
        notes = [f"**{x}**" for x in [warning(code.code)] if x]
        if code.origin == "said":
            notes.append("Heard, not seen, so check the spelling.")
        if unsure := " ".join(x for x in (code.problem, *code.doubts) if x):
            notes.append(f"*Check this against the video:* {esc(unsure)}")
        where = course.link(entry.place.lesson, entry.place.t)
        return joined([about, " ".join(notes), fence(code.code, code.lang or "bash"), f"*From {where}*"])


# A setting is `key: value` in YAML, `key = value` in Terraform and INI files, and `"key": value` in JSON.
_SETTING = re.compile(r'^\s*(?:- )?"?([A-Za-z_][\w.-]*)"?\s*[:=]\s*(.*?),?\s*(?:#.*|//.*)?$')
_EVERYWHERE = {"name", "type", "kind", "spec", "metadata", "version", "value", "values", "data", "description", "true"}


def settings_of(code: str) -> dict[str, list[str]]:
    """The settings of a file with their values, in order. A setting that only opens a block has none."""
    out: dict[str, list[str]] = {}
    for line in code.split("\n"):
        if found := _SETTING.match(line):
            values = out.setdefault(found[1], [])
            if (value := found[2].strip()) not in ("", "{", "[", "|", ">", *values):
                values.append(value)
    return out


def _words(name: str) -> str:
    """containerPort, container_port and container-port are all said as "container port"."""
    return term_key(re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", name).replace("_", " ").replace(".", " "))


class Configuration(_Kind):
    name = "configuration"
    label = "Configuration reference"
    description = "Every configuration file and script in its fullest version, and what the lessons say about it."

    def build(self, course: Course) -> list[Chapter]:
        out: list[Chapter] = []
        for entry in course.guide.files:
            lang = entry.code.lang or "text"
            title = entry.code.name or f"{lang[0].upper()}{lang[1:]} from {self._title(course, entry.place.lesson)}"
            key = f"file:{entry.code.name or f'{entry.place.lesson}:{lang}'}"
            same = sum(c.key == key or c.key.startswith(f"{key}#") for c in out)
            more = f"#{same + 1}" if same else ""
            out.append(Chapter(f"{key}{more}", f"{title}{f' ({same + 1})' if same else ''}", self._file(course, entry)))
        return out

    def _title(self, course: Course, lesson: int) -> str:
        return next(x.title for x, _ in course.notes if x.id == lesson)

    def _file(self, course: Course, entry: GuideCode) -> str:
        parts = GuideRenderer(course.guide, course.times)
        code = replace(entry.code, name="")  # it is the title already
        out = [parts.code_text(replace(entry, code=code))]
        if rows := self._explained(course, entry):
            out += ["### What the lessons say about it", table(["Setting", "Here", "What was said"], rows)]
        return joined(out)

    def _explained(self, course: Course, entry: GuideCode) -> list[list[str]]:
        """Only settings that a lesson talked about. The meaning of the others is not made up here."""
        lessons = {entry.place.lesson, *(p.lesson for p in entry.also)}
        said = [
            (term_key(item.text), item, lesson)
            for lesson, note in course.notes
            if lesson.id in lessons
            for item, _ in _points(note)
            if len(item.text.split()) > 5
        ]
        rows, used = [], set()
        for name, values in settings_of(entry.code.code).items():
            words = _words(name)
            if len(words) < 4 or words in _EVERYWHERE:
                continue
            found = next(((i, x) for key, i, x in said if f" {words} " in f" {key} " and i.text not in used), None)
            if found is None:
                continue
            used.add(found[0].text)
            label = " *(added by AI)*" if found[0].origin == "extra" else ""
            here = ", ".join(inline_code(v) for v in values[:3])
            rows.append([inline_code(name), here, f"{esc(found[0].text)}{label}"])
        return rows


# A word for trouble, and a word for what to do about it. Both are needed in English teaching to find an answer.
_TROUBLE = re.compile(
    r"\b(?:error|errors|fails?|failed|failing|failure|problem|trouble\w*|wrong|crash\w*|denied|refused|timed? ?out|"
    r"timeouts?|broken|not (?:work|start|found|running|reachable|respond)\w*|(?:can|could|won|does|did)(?:n.t|not) "
    r"(?:connect|reach|start|find|work|pull|resolve|access)|stuck|CrashLoopBackOff|ImagePullBackOff|"
    r"mis(?:configur|match)\w*|forg[eo]t|pitfall|mistakes?|unreachable|pending)\b",
    re.I,
)
_REMEDY = re.compile(
    r"\b(?:check|fix|solve|instead|make sure|ensure|verify|restart|run|use|look at|add|remove|change|set|open|allow|"
    r"must|should|need to|try|describe|logs?|caused? by|because|means)\b",
    re.I,
)
_ERROR = re.compile(
    r"\b(?:error|failed|denied|refused|not found|no such|cannot|unable to|timed out|CrashLoopBackOff|"
    r"ImagePullBackOff|ErrImagePull|unauthorized|forbidden|invalid)\b",
    re.I,
)


class Troubleshooting(_Kind):
    name = "troubleshooting"
    label = "Troubleshooting guide"
    description = "Problems and errors from the lessons, what was said to do, and how to check a result."

    def build(self, course: Course) -> list[Chapter]:
        out, checks = [], {}
        for lesson, note in course.notes:
            if text := joined([self._problems(course, lesson, note), self._errors(course, lesson, note)]):
                out.append(Chapter(*by_lesson(lesson), text))
            for command in note.commands:
                if how := verify(command.code):
                    checks.setdefault(how, []).append(command.code)
        if checks:
            rows = [[inline_code(" ".join(codes[0].split())), inline_code(how)] for how, codes in checks.items()]
            text = joined(
                [
                    "What to look for after a command of this course. JotAlong knows these from the program itself, not"
                    " from the lessons.",
                    table(["After this", "Look with this"], rows),
                ]
            )
            out.append(Chapter("checks", "Did it work?", text))
        return out

    def _problems(self, course: Course, lesson: Lesson, note: Note) -> str:
        points, out, used = list(_points(note)), [], set()
        for n, (item, topic) in enumerate(points):
            if not _TROUBLE.search(item.text) or item.text in used:
                continue
            used.add(item.text)
            # What to do is often in the sentence itself. Otherwise it is the next one of the same topic.
            after = next(iter(points[n + 1 : n + 2]), None)
            both = after and topic >= 0 and after[1] == topic and _REMEDY.search(after[0].text)
            if not both and not _REMEDY.search(item.text):
                continue
            out.append(f"- {self._item(course, lesson, item)}")
            if both and not _TROUBLE.search(after[0].text):
                used.add(after[0].text)
                out.append(f"    - {self._item(course, lesson, after[0])}")
        return "\n".join(out)

    def _item(self, course: Course, lesson: Lesson, item: Item) -> str:
        when = f" ({x})" if (x := Renderer.time(_Times(course, lesson), item.t)) else ""
        label = " *(added by AI)*" if item.origin == "extra" else ""
        return f"{define(item.term, item.text) if item.term else esc(item.text)}{label}{when}"

    def _errors(self, course: Course, lesson: Lesson, note: Note) -> str:
        shown = [c for c in note.commands if c.output and _ERROR.search(c.output)]
        return joined(
            joined([f"### After {inline_code(' '.join(c.code.split())[:80])}", self._error(c)]) for c in shown
        )

    def _error(self, command: Code) -> str:
        said = f"What was said: {esc(command.said)}" if command.said else ""
        explained = f"*Added by AI:* {esc(command.explanation)}" if command.explanation else ""
        return joined(["The screen showed:", fence(command.output, "text"), said, explained])


class _Times:
    """What Renderer.time needs to know."""

    def __init__(self, course: Course, lesson: Lesson) -> None:
        self.times, self.lesson = course.times, lesson


class Architecture(_Kind):
    name = "architecture"
    label = "Architecture"
    description = "The diagrams of the course with the parts they name, and how the pieces belong together."

    def build(self, course: Course) -> list[Chapter]:
        out = []
        words = {term_key(c.term): c for c in course.guide.concepts}
        for lesson, note in course.notes:
            parts = []
            for visual in note.visuals:
                if visual.kind != "diagram" and not visual.links:
                    continue
                parts += [f"![Diagram from the lesson](frame:{visual.frame_id})", *about_visual(visual)]
                seen = term_key(" . ".join([*visual.labels, *(x for link in visual.links for x in link)]))
                named = [c for key, c in words.items() if f" {key} " in f" {seen} "]
                if named:
                    parts += [
                        "**Parts in this picture:**",
                        "\n".join(f"- {define(c.term, c.definition.text)}" for c in named),
                    ]
            if note.relations:
                own = [r for r in note.relations if not r.b.startswith("lesson:")]
                parts += ["### How it connects", "\n".join(map(relation_line, own))] if own else []
            if note.comparisons:
                for one in (c for c in note.comparisons if c.rows):
                    rows = [[f"**{esc(a)}**", *(esc(v) or "-" for v in x)] for a, *x in one.rows]
                    parts.append(table(["", *map(esc, one.things)], rows))
            if parts:
                out.append(Chapter(*by_lesson(lesson), joined([f"From {course.link(lesson)}", *parts])))
        return out


class LabManual(_Kind):
    name = "labs"
    label = "Lab manual"
    description = "The labs of all lessons in order, with what you need, checks and clean-up."

    def build(self, course: Course) -> list[Chapter]:
        out = []
        for lesson, note in course.notes:
            if made := lab.build_lab(lesson, note, course.notes):
                text = lab.readme(made, lesson, note, course.times, whole=True)
                out.append(Chapter(*by_lesson(lesson), deeper(re.sub(r"^# .*\n+", "", text))))
        return out


class RevisionNotes(_Kind):
    name = "revision"
    label = "Revision notes"
    description = "For the evening before an exam: the main points, the terms and questions with answers, by lesson."

    def build(self, course: Course) -> list[Chapter]:
        guide, out = course.guide, []
        parts = GuideRenderer(guide, course.times)
        for lesson, _ in course.notes:
            points = "\n".join(f"- {parts.item(i, lesson.id)}" for i in guide.takeaways.get(lesson.id, []))
            terms = "\n".join(
                f"- {define(c.term, c.definition.text)}" for c in guide.concepts if c.place.lesson == lesson.id
            )
            asked = joined(
                f"> [!question]- {esc(q.question)}\n> {esc(q.answer)}" for q in guide.questions.get(lesson.id, [])
            )
            text = joined([points, terms and f"### Terms\n\n{terms}", asked and f"### Questions\n\n{asked}"])
            if text:
                out.append(Chapter(*by_lesson(lesson), text))
        return out
