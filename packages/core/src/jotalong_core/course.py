"""Knowledge across lessons: shared terms, a library, and the contents of a course guide.

Everything here compares names and copies what lesson notes already hold, so it works the same in both
editions and needs no AI. An AI engine may add to a guide afterwards, see `Engine.course` in plugins.py.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from typing import Any

from .models import Code, Concept, Item, Lesson, LessonData, Note, Question, Relation, Visual
from .risk import warning
from .timeline import to_sentences

MAX_BUILDS_ON = 6
QUESTIONS_PER_LESSON = 4


def term_key(term: str) -> str:
    """The same key for "Security Groups", "security group" and "security-group"."""
    out = []
    for word in re.findall(r"[^\W_]+", term.lower()):
        if len(word) > 4 and word.endswith("ies"):
            word = word[:-3] + "y"
        elif len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is")):
            word = word[:-1]
        out.append(word)
    return " ".join(out)


def mentions(key: str, text_key: str) -> bool:
    return f" {key} " in f" {text_key} "


# One lesson, seen from the others


def term_links(data: LessonData, concepts: list[Concept]) -> list[Relation]:
    """Tie the terms of a lesson to other lessons, by name.

    Three kinds: explained earlier in the course, used here but explained earlier, and explained in another
    course. The last says no more than that, because the same word can mean something else there.
    """
    first = _first_seen(data.course_context)
    elsewhere = _first_seen(data.library)
    here = {term_key(c.term): c.term for c in concepts}
    out = []
    for key, term in here.items():
        if found := first.get(key):
            out.append(Relation(term, "was introduced in", _lesson_ref(found), "said"))
        elif found := elsewhere.get(key):
            out.append(Relation(term, "is also explained in", _lesson_ref(found), "said"))
    return out + [
        Relation(entry["term"], "is used here and was introduced in", _lesson_ref(entry), "said")
        for entry in used_terms(data)
        if entry["key"] not in here
    ]


def used_terms(data: LessonData, text: str | None = None) -> list[dict[str, Any]]:
    """Terms that earlier lessons of the course explained and this text relies on, most used first."""
    first = _first_seen(data.course_context)
    parts = [text] if text is not None else [s.text for s in to_sentences(data.cues)]
    keys = [term_key(p) for p in parts]
    counted = []
    for key, entry in first.items():
        uses = sum(mentions(key, k) for k in keys)
        if uses >= (1 if text is not None else 2):
            counted.append((uses, {**entry, "key": key}))
    return [e for _, e in sorted(counted, key=lambda x: -x[0])][:MAX_BUILDS_ON]


def _first_seen(lessons: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for lesson in lessons:
        for term, definition in lesson.get("terms", {}).items():
            if key := term_key(term):
                out.setdefault(key, {"term": term, "definition": definition, **lesson})
    return out


def _lesson_ref(entry: dict[str, Any]) -> str:
    title = f"{entry['course']}: {entry['title']}" if entry.get("course") else entry["title"]
    return f"lesson:{entry['lesson_id']}|{title}"


# A whole course


@dataclass
class Place:
    lesson: int
    t: float | None = None


@dataclass
class GuideConcept:
    term: str
    definition: Item
    place: Place
    simpler: str = ""
    also: list[Place] = field(default_factory=list)  # other lessons that explain it
    mentions: list[str] = field(default_factory=list)  # other terms of the course in its definition


@dataclass
class GuideCode:
    code: Code
    place: Place
    also: list[Place] = field(default_factory=list)


@dataclass
class Theme:
    """A thread through several lessons. Only an AI engine writes these."""

    title: str
    text: Item
    lessons: list[int]


@dataclass
class Guide:
    course: str
    lessons: list[Lesson]
    engine: str = "rules"
    summaries: dict[int, Item] = field(default_factory=dict)
    overview: list[Item] = field(default_factory=list)
    themes: list[Theme] = field(default_factory=list)
    concepts: list[GuideConcept] = field(default_factory=list)
    commands: dict[str, list[GuideCode]] = field(default_factory=dict)  # by program
    files: list[GuideCode] = field(default_factory=list)
    tools: dict[str, list[int]] = field(default_factory=dict)
    visuals: dict[int, list[Visual]] = field(default_factory=dict)
    takeaways: dict[int, list[Item]] = field(default_factory=dict)
    questions: dict[int, list[Question]] = field(default_factory=dict)
    linked_questions: list[tuple[Question, int]] = field(default_factory=list)  # combine lessons, by AI
    relations: list[Relation] = field(default_factory=list)
    other_courses: list[tuple[str, dict[str, Any]]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def ai_part(self) -> dict[str, Any]:
        """What a model added, stored so that adding a lesson does not cost a new model run."""
        return {
            "engine": self.engine,
            "lessons": [x.id for x in self.lessons],
            "overview": [asdict(x) for x in self.overview],
            "themes": [asdict(x) for x in self.themes],
            "questions": [[asdict(q), n] for q, n in self.linked_questions],
            "relations": [asdict(x) for x in self.relations],
        }

    def restore_ai(self, stored: dict[str, Any]) -> None:
        known = {x.id for x in self.lessons}
        self.engine = stored["engine"]
        self.overview = [Item(**x) for x in stored["overview"]]
        self.themes = [
            Theme(x["title"], Item(**x["text"]), [n for n in x["lessons"] if n in known]) for x in stored["themes"]
        ]
        self.linked_questions = [(Question(**q), n) for q, n in stored["questions"] if n in known]
        self.relations = [Relation(**x) for x in stored["relations"]]
        added = [x.title for x in self.lessons if x.id not in stored["lessons"]]
        if added:
            self.warnings.append(
                f"The AI summary was written before these lessons were added: {', '.join(added)}."
                " Write the guide again to include them."
            )


def build_guide(course: str, notes: list[tuple[Lesson, Note]], library: Iterable[dict[str, Any]] = ()) -> Guide:
    """Put the notes of a course together. Lessons come in course order; the first explanation of a term leads."""
    guide = Guide(course, [lesson for lesson, _ in notes])
    concepts: dict[str, GuideConcept] = {}
    commands: dict[str, GuideCode] = {}
    asked: set[str] = set()
    known_advice: list[set[str]] = []
    for lesson, note in notes:
        if summary := next(
            (i for i in note.overview if not i.text.startswith(("Topics, in order:", "Main terms:"))), None
        ):
            guide.summaries[lesson.id] = summary
        for concept in note.concepts:
            place = Place(lesson.id, concept.definition.t)
            key = term_key(concept.term)
            if known := concepts.get(key):
                if place.lesson not in {known.place.lesson, *(p.lesson for p in known.also)}:
                    known.also.append(place)
                known.simpler = known.simpler or concept.simpler
            else:
                concepts[key] = GuideConcept(concept.term, concept.definition, place, concept.simpler)
        for command in note.commands:
            _add_code(commands, re.sub(r"\s+", " ", command.code), command, lesson.id)
        for snippet in note.snippets:
            _add_file(guide.files, snippet, lesson.id)
        for tool in note.tools:
            guide.tools.setdefault(tool, []).append(lesson.id)
        guide.visuals[lesson.id] = [v for v in note.visuals if v.kind == "diagram" or v.links]
        guide.takeaways[lesson.id] = [i for i in note.takeaways if _is_new(i.text, known_advice)]
        answered = [q for q in note.questions if q.answer and "_____" not in q.question]
        fresh = [q for q in answered if term_key(q.question) not in asked]
        guide.questions[lesson.id] = fresh[:QUESTIONS_PER_LESSON]
        asked.update(term_key(q.question) for q in fresh)
    guide.concepts = sorted(concepts.values(), key=lambda c: c.term.lower())
    for key, concept in concepts.items():
        said = term_key(concept.definition.text)
        concept.mentions = [o.term for k, o in concepts.items() if k != key and mentions(k, said)]
    for entry in commands.values():
        guide.commands.setdefault(program(entry.code.code), []).append(entry)
    guide.commands = dict(sorted(guide.commands.items()))
    elsewhere = _first_seen(list(library))
    guide.other_courses = [(c.term, elsewhere[k]) for k, c in concepts.items() if k in elsewhere]
    return guide


def _is_new(text: str, known: list[set[str]]) -> bool:
    """False when an earlier lesson gave nearly the same advice. Otherwise remembers this one."""
    bag = {w for w in term_key(text).split() if len(w) > 3}
    if any(len(bag & other) > 0.75 * min(len(bag), len(other)) for other in known if bag and other):
        return False
    known.append(bag)
    return True


def program(command: str) -> str:
    """The program a command runs, looking past sudo and variables."""
    for word in command.split():
        if word != "sudo" and "=" not in word:
            return word.rsplit("/", 1)[-1]
    return command


def _add_code(known: dict[str, GuideCode], key: str, code: Code, lesson: int) -> None:
    place = Place(lesson, code.t)
    entry = known.get(key)
    if entry is None:
        known[key] = GuideCode(code, place)
        return
    if lesson not in {entry.place.lesson, *(p.lesson for p in entry.also)}:
        entry.also.append(place)
    entry.code.explanation = entry.code.explanation or code.explanation
    if entry.code.origin == "said" and code.origin in ("screen", "page"):  # the screen spells it right
        code.explanation = entry.code.explanation
        entry.code, entry.place = code, place
        entry.also = [p for p in entry.also if p.lesson != lesson]


def _add_file(files: list[GuideCode], snippet: Code, lesson: int) -> None:
    """Later lessons often extend a file. The guide shows its fullest version and names the others."""
    mine = {re.sub(r"\s+", "", x) for x in snippet.code.split("\n")}
    for entry in files:
        theirs = {re.sub(r"\s+", "", x) for x in entry.code.code.split("\n")}
        if entry.code.lang != snippet.lang or snippet.name and entry.code.name and snippet.name != entry.code.name:
            continue
        if len(mine & theirs) < 0.6 * min(len(mine), len(theirs)):
            continue
        place = Place(lesson, snippet.t)
        if len(mine) >= len(theirs) and mine != theirs:
            entry.also.append(entry.place)
            entry.code, entry.place = snippet, place
        elif lesson != entry.place.lesson:
            entry.also.append(place)
        entry.also = [p for p in entry.also if p.lesson != entry.place.lesson]
        return
    files.append(GuideCode(snippet, Place(lesson, snippet.t)))


# The library, over all courses


def build_library(notes: Iterable[tuple[Lesson, Note]]) -> dict[str, list[dict[str, Any]]]:
    concepts: dict[str, dict[str, Any]] = {}
    commands: dict[str, dict[str, Any]] = {}
    files = []

    def place(lesson: Lesson, t: float | None) -> dict[str, Any]:
        link = lesson.time_link.replace("{t}", str(int(t))) if lesson.time_link and t is not None else ""
        return {"lesson": lesson.id, "title": lesson.title, "course": lesson.course, "t": t, "link": link}

    for lesson, note in notes:
        for c in note.concepts:
            entry = concepts.setdefault(term_key(c.term), {"term": c.term, "explained": []})
            where = place(lesson, c.definition.t)
            entry["explained"].append({"text": c.definition.text, "origin": c.definition.origin, **where})
        for c in note.commands:
            key = re.sub(r"\s+", " ", c.code)
            entry = commands.setdefault(
                key,
                {
                    "code": c.code,
                    "careful": warning(c.code),
                    "program": program(c.code),
                    "said": "",
                    "explanation": "",
                    "origin": c.origin,
                    "shown": [],
                },
            )
            entry["said"] = entry["said"] or c.said
            entry["explanation"] = entry["explanation"] or c.explanation
            entry["shown"].append(place(lesson, c.t))
        for c in note.snippets:
            files.append(
                {
                    "code": c.code,
                    "lang": c.lang,
                    "name": c.name,
                    "problem": " ".join(x for x in (c.problem, *c.doubts) if x),
                    "careful": warning(c.code),
                    "shown": [place(lesson, c.t)],
                }
            )
    return {
        "concepts": sorted(concepts.values(), key=lambda x: x["term"].lower()),
        "commands": sorted(commands.values(), key=lambda x: (x["program"], x["code"])),
        "files": sorted(files, key=lambda x: (x["lang"], x["name"])),
    }
