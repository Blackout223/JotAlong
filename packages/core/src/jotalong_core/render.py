"""Turn a structured note into Markdown.

The result is the canonical form that is stored and edited in the dashboard. It uses Obsidian
callouts, `frame:12` as the address of a screenshot and `lesson:12` for links to other lessons.
Each exporter rewrites those for its own application.
"""

from __future__ import annotations

import difflib
import re
from dataclasses import replace

from .condense import condense
from .models import Code, Concept, Frame, Item, Lesson, LessonData, Note, Practice, Relation, Visual
from .risk import warning
from .templates import Template
from .timeline import merge_ranges, stamp, to_sentences

# With the Dataview plugin, Obsidian runs inline code that starts like this.
_RUNS = re.compile(r"\s*\$?=")


def esc(text: str) -> str:
    """Keep captured text from being read as Markdown or HTML. Paired backticks stay, as inline code."""
    parts = text.split("`") if text.count("`") % 2 == 0 else [text.replace("`", "'")]
    if any(_RUNS.match(p) for p in parts[1::2]):
        parts = [text.replace("`", "'")]
    parts = [p if i % 2 else re.sub(r"([<\[\]*])", r"\\\1", p) for i, p in enumerate(parts)]
    return re.sub(r"^(\s*)([#>+-]|\d+\.)(?=\s)", r"\1\\\2", "`".join(parts))


def fence(code: str, lang: str = "") -> str:
    ticks = "`" * max(3, max((len(m) for m in re.findall(r"`+", code)), default=0) + 1)
    return f"{ticks}{lang}\n{code.rstrip()}\n{ticks}"


SOURCES = {
    "screen": "Read from the screen",
    "page": "Copied from the page",
    "said": "Heard in the audio, so check the spelling",
}


def address(url: str) -> str:
    """A bracket in an address would end the Markdown link too early."""
    return url.replace("(", "%28").replace(")", "%29").replace(" ", "%20")


def stamp_link(lesson: Lesson, t: float) -> str:
    """A time in the video, as a link when the site can open one."""
    link = address(lesson.time_link)
    return f"[{stamp(t)}]({link.replace('{t}', str(int(t)))})" if link else stamp(t)


def define(term: str, text: str) -> str:
    """A definition with its term in bold, so the page can be scanned. The term is only repeated if it is missing."""
    found = re.search(rf"(?<!\w){re.escape(term)}(?!\w)", text, re.I)
    if found and len(text[: found.start()].split()) <= 3:
        return f"{esc(text[: found.start()])}**{esc(found.group(0))}**{esc(text[found.end() :])}"
    if re.fullmatch(r"[a-z]+( [a-z]+)+", term):
        term = term[0].upper() + term[1:]
    return f"**{esc(term)}**: {esc(text)}"


def relation_line(relation: Relation) -> str:
    target, _, title = relation.b.partition("|")
    other = f"[{esc(title)}]({target})" if target.startswith("lesson:") else f"**{esc(relation.b)}**"
    return f"- **{esc(relation.a)}** {esc(relation.relation)} {other}"


def table(head: list[str], rows: list[list[str]]) -> str:
    """The cells are Markdown already. Only what would end a cell too early is changed here."""

    def line(cells: list[str]) -> str:
        return "| " + " | ".join(re.sub(r"\s*\n\s*", " ", c).replace("|", "\\|") for c in cells) + " |"

    return "\n".join([line(head), "|" + " --- |" * len(head), *map(line, rows)])


def practice_text(practice: Practice) -> str:
    out = [
        "*Suggested by AI, not part of the lesson. Use only systems that are yours or that are made for practice.*",
        f"**{esc(practice.title)}**",
    ]
    if practice.needs:
        out.append(f"You need: {esc(practice.needs)}")
    if practice.costs:
        out.append("**This can cost money.** Look at the prices first, and remove everything afterwards.")
    commands = "\n".join(x for step in practice.steps for x in re.findall(r"`([^`]+)`", step))
    if careful := warning(commands):
        out.append(f"**{careful.replace('this ', 'one of the commands ')}**")
    out.append("\n".join(f"{n}. {esc(step)}" for n, step in enumerate(practice.steps, 1)))
    if practice.check:
        out.append(f"**It worked when:** {esc(practice.check)}")
    if practice.clean_up:
        out.append(f"**Afterwards:** {esc(practice.clean_up)}")
    if practice.unknown:
        out.append("*The lesson did not show these, so check them first:* " + esc(", ".join(practice.unknown)))
    return "\n\n".join(out)


def code_block(item: Code, source: str, output: bool = True, times: bool = True, brief: bool = False) -> str:
    """`brief` says what a command does before it, and folds what it printed."""
    parts = []
    if brief and item.explanation:
        parts.append(esc(item.explanation))
    if item.said:
        at = "" if item.said_at is None or not times else f" *(said at {stamp(item.said_at)})*"
        parts.append(f"> {esc(item.said)}{at}")
    if source:
        parts.append(source)
    if careful := warning(item.code):
        parts.append(f"**{careful}**")
    parts.append(fence(item.code, item.lang))
    unsure = " ".join(x for x in (item.problem, *item.doubts) if x)
    if unsure:
        parts.append(f"*Check this against the video:* {esc(unsure)}")
    if item.original and "\n" not in item.original:
        parts.append(f"*Read from the screen as* {inline_code(item.original)}*, and corrected.*")
    elif item.original:
        parts.append(folded("As it was read from the screen", fence(item.original, item.lang)))
    if item.output and output and brief:
        parts.append(folded("Output on screen", fence(item.output, "text")))
    elif item.output and output:
        parts += ["Output on screen:", fence(item.output, "text")]
    if item.explanation and not brief:
        parts.append(f"*What it does:* {esc(item.explanation)}")
    if output:
        parts += changes(item, times)
    return "\n\n".join(parts)


def inline_code(text: str) -> str:
    text = text.replace("`", "'")
    return f"'{esc(text)}'" if _RUNS.match(text) else f"`{text}`"


def folded(title: str, body: str) -> str:
    """Shown when somebody opens it."""
    return f"> [!note]- {title}\n" + "\n".join(f"> {line}".rstrip() for line in body.split("\n"))


def changes(item: Code, times: bool = True) -> list[str]:
    """How a file changed during the lesson, one part for each change."""
    out = []
    for n, before in enumerate(item.history):
        after = item.history[n + 1].code if n + 1 < len(item.history) else item.code
        lines = list(difflib.unified_diff(before.code.split("\n"), after.split("\n"), lineterm="", n=2))[2:]
        added, gone = (sum(x[0] == sign and bool(x[1:].strip()) for x in lines) for sign in "+-")
        if not added and not gone:
            continue
        told = [f"{count} {word}" for count, word in ((added, "added"), (gone, "removed")) if count]
        told[0] = told[0].replace(" ", " line " if told[0].startswith("1 ") else " lines ", 1)
        when = f" at {stamp(before.t)}" if times else ""
        name = f"{item.name} changed" if item.name else "The file changed"
        shown = "\n".join("..." if x.startswith("@@") else x for x in lines[1:])
        out.append(folded(f"{esc(name)}{when}: {', '.join(told)}", fence(shown, "diff")))
    return out


def about_visual(visual: Visual) -> list[str]:
    out = []
    if visual.description:
        out.append(f"*Screenshot described by AI:* {esc(visual.description)}")
    if visual.links:
        out += ["*Diagram redrawn by AI, so check it against the screenshot:*", fence(mermaid(visual.links), "mermaid")]
    return out


def mermaid(links: list[list[str]]) -> str:
    """A flow chart of [from, label, to]. Quotes and brackets have a meaning in Mermaid, so they are removed."""
    names = list(dict.fromkeys(x for a, _, b in links for x in (a, b)))
    ids = {name: f"n{i}" for i, name in enumerate(names)}

    def clean(text: str) -> str:
        return re.sub(r"[\"<>\[\]{}|`#;\n]+", " ", text).strip()

    out = ["flowchart LR", *(f'    {ids[n]}["{clean(n) or "?"}"]' for n in names)]
    for a, label, b in links:
        text = f'|"{clean(label)}"|' if clean(label) else ""
        out.append(f"    {ids[a]} -->{text} {ids[b]}")
    return "\n".join(out)


class Renderer:
    def __init__(
        self,
        data: LessonData,
        note: Note,
        template: Template,
        max_screenshots: int = 8,
        short: bool = False,
        times: bool = True,
    ) -> None:
        self.data, self.template, self.short = data, template, short
        self.times = times and not data.lesson.reading
        self.note = condense(note) if short else note
        # What a table explains is not explained again in the list of concepts.
        self.tables = self.compared(self.note) if "comparisons" in template.sections else []
        self.lesson = data.lesson
        self.shots = choose_frames(data.frames, note, max_screenshots)
        # Screenshots that the short form leaves out of a topic do not come back at the end, unless you took them.
        self.left_out = {i for t in note.topics for i in t.frame_ids} - {
            i for t in self.note.topics for i in t.frame_ids
        }
        self.left_out -= {f.id for f in data.frames if f.reason == "manual"}
        self.by_topic = template.by_topic and "topics" in template.sections
        self.codes: dict[int, list[Code]] = {}  # by the number of their topic
        self.terms: dict[int, list[Concept]] = {}
        if self.by_topic:
            self._place()

    def _place(self) -> None:
        """Move what belongs to a topic there. What has no time stays in the section for its kind."""
        note = self.note

        def topic_at(t: float | None) -> int | None:
            if t is None or not note.topics:
                return None
            return max((n for n, x in enumerate(note.topics) if x.start <= t), default=0)

        if "technical" in self.template.sections:
            for code in sorted((c for c in note.commands + note.snippets if c.t is not None), key=lambda c: c.t or 0):
                if (n := topic_at(code.t)) is not None:
                    self.codes.setdefault(n, []).append(code)
            placed = {id(c) for codes in self.codes.values() for c in codes}
            self.loose = [c for c in note.commands + note.snippets if id(c) not in placed]
        # The full form can hold a definition in a topic already, so there the list of concepts stays.
        if self.short and "concepts" in self.template.sections:
            in_table = {c.term for concepts, *_ in self.tables for c in concepts}
            for concept in note.concepts:
                if concept.term not in in_table and (n := topic_at(concept.definition.t)) is not None:
                    self.terms.setdefault(n, []).append(concept)

    def time(self, t: float | None) -> str:
        return "" if t is None or not self.times else stamp_link(self.lesson, t)

    def at(self, t: float | None) -> str:
        """A time in brackets, or nothing when the note has no times."""
        return f" ({when})" if (when := self.time(t)) else ""

    def item(self, item: Item, term: str = "") -> str:
        label = {"screen": " *(on screen)*", "user": " *(you)*"}.get(item.origin, "")
        term = term or item.term
        return f"{define(term, item.text) if term else esc(item.text)}{label}{self.at(item.t)}"

    def point(self, item: Item) -> str:
        """In the short form, a line from a slide has no label and no time."""
        if item.origin != "screen":
            return self.item(item)
        return define(item.term, item.text) if item.term else esc(item.text)

    def bullets(self, items: list[Item]) -> str:
        """A list. Points read from one slide are introduced once, not labelled one by one."""
        if self.short:
            return "\n".join(f"{'    ' * i.level}- {self.point(i)}" for i in items)
        out: list[str] = []
        blocks: list[list[Item]] = []
        for item in items:
            last = blocks[-1][0] if blocks else None
            same = last and (last.origin, last.origin == "screen" and last.t) == (
                item.origin,
                item.origin == "screen" and item.t,
            )
            if same or last and item.level and item.origin != "screen":
                blocks[-1].append(item)  # also what was said about a point of the slide
            else:
                blocks.append([item])
        for block in blocks:
            slide = block[0].origin == "screen" and len(block) > 1
            lines = [f"*On the slide{f' at {self.time(block[0].t)}' if self.times else ''}:*\n"] if slide else []
            if not slide and out:
                lines = ["*More detail:*\n"]
            lines += [
                f"{'    ' * i.level}- {esc(i.text) if slide and i.origin == 'screen' else self.item(i)}" for i in block
            ]
            out.append("\n".join(lines))
        return "\n\n".join(out)

    def render(self) -> str:
        parts = [f"# {esc(self.lesson.title)}", self.header(), *self.sections()]
        if self.by_topic and not self.serious():
            parts.append(self.about())
        return "\n\n".join(p for p in parts if p) + "\n"

    def sections(self) -> list[str]:
        out = []
        wanted = self.template.sections
        # The person asked for this one, so a template of their own that does not know it cannot hide it.
        for section in wanted if "practice" in wanted else [*wanted, "practice"]:
            body = getattr(self, f"_{section}")()
            if body and section == "topics" and self.by_topic:
                out.append(body)  # each topic is a section
            elif body:
                out.append(f"## {self.template.heading(section)}\n\n{body}")
        return out

    def header(self) -> str:
        lesson = self.lesson
        facts = [esc(lesson.course)] if lesson.course else []
        if lesson.duration:
            facts.append(stamp(lesson.duration))
            seen = sum(b - a for a, b in merge_ranges(self.data.watched))
            if self.data.watched and seen < lesson.duration * 0.95:
                facts.append(f"you watched {min(99, round(100 * seen / lesson.duration))}%")
        about = "" if self.by_topic and not self.serious() else self.about()  # else it is at the end
        return "\n\n".join(x for x in (" · ".join(facts), about) if x)

    def serious(self) -> list[str]:
        """Warnings that a reader should see before the note."""
        return [w for w in self.note.warnings if not (self.short and w.startswith("Statements by the model left out"))]

    def about(self) -> str:
        """How the note was made, and what went wrong."""
        ai = self.note.engine != "rules"
        source = "page" if self.lesson.reading else "lesson"
        told = "what the page says" if self.lesson.reading else "the slides and from what the instructor said"
        how = (
            f"Written by an AI model from this {source}. Commands and code are copied from the source, not"
            f" rewritten. It can also explain things that the {source} did not say."
            if ai
            else f"Built by rules, without AI. Points come from {told},"
            " shortened by fixed rules." + (" Open a time to hear the full sentence." if self.times else "")
        )
        lines = [f"> [!abstract]{'' if self.serious() else '-'} About this note\n> {how}"]
        return "\n".join([*lines, *(f"> {esc(w)}" for w in self.note.warnings)])

    def _overview(self) -> str:
        return "\n\n".join(self.item(i) for i in self.note.overview)

    def _marked(self) -> str:
        out = []
        sentences = to_sentences(self.data.cues)
        for mark in self.data.marks:
            if mark.kind == "note":
                out.append(f"- {self.time(mark.t)} **Your note:** {esc(mark.text)}".replace("-  ", "- "))
            else:
                # People press the key just after hearing something worth keeping.
                near = [s.text for s in sentences if s.end > mark.t - 15 and s.start < mark.t + 1][-2:]
                said = f" {esc(' '.join(near))}" if near else ""
                out.append(f"- {self.time(mark.t)} **Marked important:**{said}".replace("-  ", "- "))
        return "\n".join(out)

    def compared(self, note: Note) -> list[tuple[list[Concept], list[list[str]], list[str]]]:
        """The tables worth showing, as (concepts that the table explains, rows, things)."""
        by_term = {c.term: c for c in note.concepts}
        out = []
        for c in note.comparisons:
            if c.rows:
                out.append(([], c.rows, c.things))
            elif len(found := [by_term[t] for t in c.things if t in by_term]) > 1:
                out.append((found, [], c.things))
        return out

    def _comparisons(self) -> str:
        out = []
        for concepts, rows, things in self.tables:
            if rows:
                head = ["", *(esc(t) for t in things)]
                out.append(table(head, [[f"**{esc(a)}**", *(esc(v) or "-" for v in values)] for a, *values in rows]))
            else:
                cells = [[f"**{esc(c.term)}**", self.item(c.definition)] for c in concepts]
                out.append(table(["", "What it is"], cells))
        return "\n\n".join(out)

    def _practice(self) -> str:
        return practice_text(self.note.practice) if self.note.practice else ""

    def _concepts(self) -> str:
        shown = [c.term for concepts, *_ in self.tables for c in concepts]
        shown += [c.term for concepts in self.terms.values() for c in concepts]
        return self.definitions([c for c in self.note.concepts if c.term not in shown])

    def definitions(self, concepts: list[Concept]) -> str:
        out = []
        for c in concepts:
            out.append(f"- {self.item(c.definition, c.term)}")
            if c.simpler:
                out.append(f"    - *In simpler words:* {esc(c.simpler)}")
        return "\n".join(out)

    def _topics(self) -> str:
        out = []
        by_id = {f.id: f for f in self.shots}
        marks = "##" if self.by_topic else "###"
        task = ""
        for n, topic in enumerate(self.note.topics):
            # A task is a section with its name, and the headings inside it are one step smaller.
            parts = [f"{marks}{'#' if topic.task else ''} {esc(topic.title)}"]
            if topic.task == topic.title:
                parts = [""]
            if self.times:
                parts[0] += f"\n\n*{self.time(topic.start)} to {stamp(topic.end)}*"
            if topic.summary:
                parts.append(self.item(topic.summary))
            terms = self.definitions(self.terms.get(n, []))
            points = self.bullets(topic.points) if topic.points else ""
            if terms or points:
                parts.append("\n".join(x for x in (terms, points) if x))  # one list
            parts += self.listing(self.codes.get(n, []))
            parts += [self.shot(by_id[i]) for i in topic.frame_ids if i in by_id]
            if len(parts) > 1:
                if topic.task and topic.task != task:
                    out.append(f"{marks} {esc(topic.task)}")
                    task = topic.task
                out.append("\n\n".join(p for p in parts if p))
        return "\n\n".join(out)

    def code(self, item: Code) -> str:
        name = f"**{esc(item.name)}** · " if item.name else ""
        when = f" at {self.time(item.t)}" if self.times else ""
        joined = f", joined from {item.joined} screenshots" if item.joined > 1 else ""
        source = f"{name}{SOURCES.get(item.origin, 'From the lesson')}{when}{joined}:"
        return code_block(item, source, times=self.times)

    def listing(self, codes: list[Code]) -> list[str]:
        """Commands and files at their topic."""
        if not self.short:
            return [self.code(c) for c in codes]
        out: list[str] = []
        block: list[Code] = []  # commands that need no words share one block, and what they printed is folded once

        def close() -> None:
            if not block:
                return
            if self.times and block[0].t is not None:
                out.append(f"At {self.time(block[0].t)}:")
            out.append(fence("\n".join(c.code for c in block), block[0].lang))
            printed = [c for c in block if c.output]
            if printed:
                shown = [f"$ {c.code}\n{c.output.rstrip()}" if len(block) > 1 else c.output for c in printed]
                out.append(folded("Output on screen", fence("\n\n".join(shown), "text")))
            block.clear()

        for item in codes:
            joined = f"joined from {item.joined} screenshots" if item.joined > 1 else ""
            heard = SOURCES["said"] if item.origin == "said" else ""
            about = " · ".join(x for x in (f"**{esc(item.name)}**" if item.name else "", heard, joined) if x)
            wordless = code_block(replace(item, output=""), about, times=self.times, brief=True)
            if "\n" not in item.code.strip() and wordless == fence(item.code, item.lang):
                if block and block[0].lang != item.lang:
                    close()
                block.append(item)
                continue
            close()
            when = self.at(item.t) if about else ""
            out.append(code_block(item, f"{about}{when}", times=self.times, brief=True))
        close()
        return out

    def _technical(self) -> str:
        note, out = self.note, []
        if self.by_topic:
            tools = "" if self.short else ", ".join(esc(t) for t in note.tools)
            out = [f"**Tools and technologies:** {tools}"] if tools else []
            return "\n\n".join([*out, *self.listing(self.loose)])
        if note.tools:
            out.append("**Tools and technologies:** " + ", ".join(esc(t) for t in note.tools))
        if note.commands:
            out.append("### Commands\n\n" + "\n\n".join(self.code(c) for c in note.commands))
        if note.snippets:
            out.append("### Code and configuration\n\n" + "\n\n".join(self.code(c) for c in note.snippets))
        return "\n\n".join(out)

    def _examples(self) -> str:
        return self.bullets(self.note.examples)

    def _relations(self) -> str:
        return "\n".join(relation_line(r) for r in self.note.relations)

    def _takeaways(self) -> str:
        return self.bullets(self.note.takeaways)

    def _questions(self) -> str:
        again = "Read" if self.lesson.reading else "Rewatch"
        out = []
        for q in self.note.questions:
            answer = esc(q.answer) if q.answer else f"{again} this part to check your answer."
            out.append(f"> [!question]- {esc(q.question)}\n> {answer}{self.at(q.t)}")
        return "\n\n".join(out)

    def _flashcards(self) -> str:
        return "\n".join(f"- {esc(c.question)} :: {esc(c.answer)}" for c in self.note.flashcards)

    def _timestamps(self) -> str:
        if len(self.note.topics) < 2 or not self.times or self.short:
            return ""
        return "\n".join(f"- {self.time(t.start)} {esc(t.title)}" for t in self.note.topics)

    def shot(self, frame: Frame) -> str:
        text = f"![Screenshot{f' at {stamp(frame.t)}' if self.times else ''}](frame:{frame.id})"
        visual = next((v for v in self.note.visuals if v.frame_id == frame.id), None)
        return "\n\n".join([text, *about_visual(visual)]) if visual else text

    def _screenshots(self) -> str:
        used = {i for t in self.note.topics for i in t.frame_ids} if "topics" in self.template.sections else set()
        return "\n\n".join(self.shot(f) for f in self.shots if f.id not in used | self.left_out)

    def _transcript(self) -> str:
        return "\n\n".join(f"{self.time(s.start)} {esc(s.text)}".strip() for s in to_sentences(self.data.cues))


def choose_frames(frames: list[Frame], note: Note, limit: int) -> list[Frame]:
    """Keep every screenshot the person took, then those with the most content, spread over the lesson."""
    manual = [f for f in frames if f.reason == "manual"]
    auto = [f for f in frames if f.reason != "manual"]
    code_times = [c.t for c in note.commands + note.snippets if c.t is not None]

    def value(frame: Frame) -> float:
        return min(len(frame.text), 600) / 600 + any(abs(frame.t - t) < 1 for t in code_times)

    room = max(0, limit - len(manual))
    if len(auto) > room and room:
        size = len(auto) / room
        auto = [max(auto[int(i * size) : int((i + 1) * size)], key=value) for i in range(room)]
    return sorted(manual + auto[:room], key=lambda f: f.t)


def anki(note: Note, tag: str) -> str:
    """Tab-separated cards for Anki's File > Import."""
    clean = str.maketrans({"\t": " ", "\n": " ", "\r": " "})
    cards = [(c.question, c.answer) for c in note.flashcards] or [
        (q.question, q.answer) for q in note.questions if q.answer
    ]
    cards += [(f"What does this do? {c.code}", c.explanation) for c in note.commands if c.explanation]
    asked = {a for a, _ in cards}
    said = [(f"What does `{c.code}` do?", c.said) for c in note.commands if c.said and not c.explanation]
    cards += [card for card in said if card[0] not in asked]
    tag = re.sub(r"[^\w-]+", "-", tag).strip("-")
    head = f"#separator:tab\n#html:false\n#tags:JotAlong {tag}\n"
    return head + "".join(f"{a.translate(clean)}\t{b.translate(clean)}\n" for a, b in cards if b)
