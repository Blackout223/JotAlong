"""Render a course guide as Markdown, in the same dialect as lesson notes. Every entry names its source."""

from __future__ import annotations

from .course import Guide, GuideCode, Place
from .models import Item, Lesson, Relation
from .render import about_visual, code_block, define, esc, relation_line, stamp_link


class GuideRenderer:
    def __init__(self, guide: Guide, times: bool = True) -> None:
        self.guide, self.times = guide, times
        self.lessons = {x.id: x for x in guide.lessons}

    def render(self) -> str:
        guide = self.guide
        out = [f"# {esc(guide.course)}: course guide", self._header()]
        for heading, body in (
            ("Overview", self.overview_text()),
            ("Themes", self.themes_text()),
            ("Lessons", self.lessons_text()),
            ("Key concepts", self.concepts_text()),
            ("How the ideas connect", "\n".join(relation_line(r) for r in guide.relations)),
            ("Command reference", self._commands()),
            ("Scripts and configuration", "\n\n".join(self.code_text(c) for c in guide.files)),
            ("Diagrams", self._diagrams()),
            ("Important takeaways", self._takeaways()),
            ("Revision questions", self._questions()),
            ("Tools and technologies", self.tools_text()),
            ("Links to your other courses", self._other_courses()),
        ):
            if body:
                out.append(f"## {heading}\n\n{body}")
        return "\n\n".join(out) + "\n"

    # Sources

    def name(self, lesson: Lesson) -> str:
        """The number stays outside esc(), which would take "1." for the start of a list."""
        return f"{lesson.number}. {esc(lesson.title)}" if lesson.number is not None else esc(lesson.title)

    def link(self, lesson_id: int) -> str:
        return f"[{self.name(self.lessons[lesson_id])}](lesson:{lesson_id})"

    def place(self, place: Place) -> str:
        when = f" at {stamp_link(self.lessons[place.lesson], place.t)}" if place.t is not None and self.times else ""
        return f"{self.link(place.lesson)}{when}"

    def item(self, item: Item, lesson_id: int) -> str:
        label = {"screen": " *(on screen)*", "user": " *(you)*", "extra": " *(added by AI)*"}.get(item.origin, "")
        when = f" ({stamp_link(self.lessons[lesson_id], item.t)})" if item.t is not None and self.times else ""
        return f"{esc(item.text)}{label}{when}"

    # Sections

    def _header(self) -> str:
        guide = self.guide
        count = len(guide.lessons)
        how = (
            "The overview, the themes and the connections were written by an AI model from your lesson notes, and"
            " anything those notes did not say is labelled. The rest is copied from the notes."
            if guide.engine != "rules"
            else "Put together by rules from your lesson notes. Nothing in it was written by AI for this guide."
        )
        lines = [
            f"{count} lesson{'s' if count != 1 else ''} with notes",
            "",
            f"> [!abstract] About this guide\n> {how}",
        ]
        return "\n".join(lines + [f"> {esc(w)}" for w in guide.warnings])

    def overview_text(self) -> str:
        label = {"extra": " *(added by AI)*"}
        return "\n\n".join(f"{esc(i.text)}{label.get(i.origin, '')}" for i in self.guide.overview)

    def themes_text(self) -> str:
        out = []
        for theme in self.guide.themes:
            label = " *(added by AI)*" if theme.text.origin == "extra" else ""
            covered = ", ".join(self.link(n) for n in theme.lessons)
            out.append(f"### {esc(theme.title)}\n\n{esc(theme.text.text)}{label}\n\nCovered in {covered}.")
        return "\n\n".join(out)

    def lessons_text(self) -> str:
        out = []
        for lesson in self.guide.lessons:
            summary = self.guide.summaries.get(lesson.id)
            text = f": {self.item(summary, lesson.id)}" if summary else ""
            out.append(f"- {self.link(lesson.id)}{text}")
        return "\n".join(out)

    def concepts_text(self) -> str:
        out = []
        for c in self.guide.concepts:
            label = " *(added by AI)*" if c.definition.origin == "extra" else ""
            out.append(f"- {define(c.term, c.definition.text)}{label} ({self.place(c.place)})")
            if c.simpler:
                out.append(f"    - *In simpler words (added by AI):* {esc(c.simpler)}")
            if c.also:
                out.append(f"    - Also explained in {', '.join(self.place(p) for p in c.also)}")
            if c.mentions:
                out.append(f"    - Builds on {', '.join(f'**{esc(m)}**' for m in c.mentions)}")
        return "\n".join(out)

    def code_text(self, entry: GuideCode) -> str:
        name = f"**{esc(entry.code.name)}** · " if entry.code.name else ""
        how = "Heard in the audio, so check the spelling, in" if entry.code.origin == "said" else "Shown in"
        source = f"{name}{how} {self.place(entry.place)}"
        if entry.also:
            source += f". Also in {', '.join(self.place(p) for p in entry.also)}"
        return code_block(entry.code, source, output=False, times=self.times)

    def _commands(self) -> str:
        return "\n\n".join(
            f"### {esc(program)}\n\n" + "\n\n".join(self.code_text(c) for c in entries)
            for program, entries in self.guide.commands.items()
        )

    def _diagrams(self) -> str:
        out = []
        for lesson_id, visuals in self.guide.visuals.items():
            for v in visuals:
                parts = [self.place(Place(lesson_id, v.t)), f"![Diagram from the lesson](frame:{v.frame_id})"]
                out.append("\n\n".join(parts + about_visual(v)))
        return "\n\n".join(out)

    def _by_lesson(self, groups: dict[int, list[str]], join: str) -> str:
        return "\n\n".join(f"### {self.link(n)}\n\n{join.join(items)}" for n, items in groups.items() if items)

    def _takeaways(self) -> str:
        return self._by_lesson(
            {n: [f"- {self.item(i, n)}" for i in items] for n, items in self.guide.takeaways.items()}, "\n"
        )

    def _questions(self) -> str:
        groups = {
            n: [
                f"> [!question]- {esc(q.question)}\n> {esc(q.answer)}"
                + (f" ({stamp_link(self.lessons[n], q.t)})" if q.t is not None and self.times else "")
                for q in items
            ]
            for n, items in self.guide.questions.items()
        }
        combined = [
            f"> [!question]- {esc(q.question)}\n> {esc(q.answer)} ({self.link(n)})"
            for q, n in self.guide.linked_questions
        ]
        first = "### Across the course, written by AI\n\n" + "\n\n".join(combined) if combined else ""
        return "\n\n".join(x for x in (first, self._by_lesson(groups, "\n\n")) if x)

    def tools_text(self) -> str:
        return "\n".join(f"- **{esc(t)}**: {', '.join(map(self.link, ids))}" for t, ids in self.guide.tools.items())

    def _other_courses(self) -> str:
        relations = [
            Relation(term, "is also explained in", f"lesson:{e['lesson_id']}|{e['course']}: {e['title']}", "said")
            for term, e in self.guide.other_courses
        ]
        return "\n".join(relation_line(r) for r in relations)
