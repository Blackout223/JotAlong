"""The short form of a note: every fact once, few words, nothing that only repeats the slide next to it.

The full note stays in the database. Only its rendering is shorter, so a note can switch between both at any time.
"""

from __future__ import annotations

import re
from copy import deepcopy

from .course import term_key
from .models import Concept, Item, Note

MAX_WORDS = 20  # a longer point is hard to remember
MAX_SAID = 4  # points for each topic, next to those of the slides
MAX_BELOW = 2  # explanations below one point
MAX_TAKEAWAYS = 4
MAX_EXAMPLES = 2
MAX_QUESTIONS = 5
MAX_RELATIONS = 5
MIN_LABELS = 3  # one or two words alone, such as "GPU", say nothing. Several can be a list, such as kinds of malware

_RECAP = re.compile(r"(?:quick )?(?:recap|summary|key takeaways)[.:!]?", re.I)


def condense(note: Note) -> Note:
    note = deepcopy(note)
    pictures = {v.frame_id: v.kind for v in note.visuals}
    note.overview = [
        Item(first_sentences(i.text, 2), i.t, i.origin)
        for i in note.overview
        if not re.match(
            r"Topics, in order|Main terms:|(?:in|welcome to) (?:this|today's) (?:lesson|video)\b", i.text, re.I
        )
    ][:1]
    told: set[str] = set()  # terms that a topic explains, so the list of concepts leaves them out
    facts = [c.definition.text for c in note.concepts] + [c.said for c in note.commands if c.said]
    facts += [i.text for i in note.takeaways]
    for topic in note.topics:
        topic.points = _points(topic.points, note.concepts, facts, told)
        if topic.points:
            topic.summary = None
        # A topic named after a term explains that term, when its slide does.
        for concept in note.concepts:
            if term_key(concept.term) == term_key(topic.title) and concept.definition.origin == "screen":
                told.add(concept.term)
        # One automatic screenshot shows what a topic looked like. A diagram always says more than its words.
        plain = [i for i in topic.frame_ids if pictures.get(i) != "diagram"]
        topic.frame_ids = [i for i in topic.frame_ids if i not in plain[1:]]
    note.concepts = [c for c in note.concepts if c.term not in told]
    for concept in note.concepts:
        if concept.definition.origin in ("ai", "extra"):
            concept.simpler = ""  # the definition is in plain words already
    facts = [p.text for t in note.topics for p in t.points] + [c.definition.text for c in note.concepts]
    note.overview = [i for i in note.overview if i.origin != "screen"]  # it is on a slide below
    note.takeaways = _new(note.takeaways, [c.definition.text for c in note.concepts])[:MAX_TAKEAWAYS]
    note.examples = [x for x in _new(note.examples, facts) if len(x.text.split()) <= MAX_WORDS + 5][:MAX_EXAMPLES]
    note.questions = note.questions[:MAX_QUESTIONS]
    linked = [r for r in note.relations if r.b.startswith("lesson:")]
    for c in note.comparisons:
        c.rows = c.rows[:4]
    note.relations = (linked + [r for r in note.relations if r not in linked])[:MAX_RELATIONS]
    for command in note.commands:
        if command.explanation:
            command.said, command.said_at = "", None
    for visual in note.visuals:
        known = visual.links or visual.kind in ("terminal", "code", "slide")  # the arrows or the text are in the note
        visual.description = "" if known else first_sentences(visual.description, 1)
    return note


def first_sentences(text: str, count: int) -> str:
    return " ".join(re.split(r"(?<=[.!?])\s+(?=[A-Z])", text.strip())[:count])


def same(a: str, b: str) -> bool:
    """Whether two lines say much the same, judged by the words of the shorter one."""
    x, y = ({w for w in term_key(t).split() if len(w) > 3} for t in (a, b))
    return bool(x and y) and len(x & y) >= 0.7 * min(len(x), len(y)) and min(len(x), len(y)) > 1


def _new(items: list[Item], known: list[str]) -> list[Item]:
    return [i for i in items if not any(same(i.text, k) for k in known)]


def _heading_of(text: str) -> str:
    """The term that a point of a slide is about: "Vishing" in "Vishing (voice phishing) is done over the phone"."""
    return term_key(re.split(r"\s*(?:\(|:|\bis\b|\bare\b)", text, maxsplit=1)[0])


def _heading_words(text: str, terms: set[str]) -> bool:
    """Whether a line starts with one of the terms, such as "Vishing uses caller ID spoofing"."""
    return any(t and re.match(rf"(?:an? |the )?{re.escape(t)} ", term_key(text) + " ") for t in terms)


def _points(points: list[Item], concepts: list[Concept], facts: list[str], told: set[str]) -> list[Item]:
    terms = {term_key(c.term): c for c in concepts}
    out: list[Item] = []
    groups: list[list[Item]] = []
    for point in points:
        if point.level and groups:
            groups[-1].append(point)
        else:
            groups.append([point])
    said = 0

    def label(group: list[Item]) -> bool:
        first = group[0]
        alone = len(group) == 1 and first.origin == "screen" and len(first.text.split()) < 3
        return alone and _heading_of(first.text) not in terms

    # A slide that sums up says again what stands above it.
    groups = [g for g in groups if not (g[0].origin == "screen" and _RECAP.fullmatch(g[0].text.strip()))] or groups
    if sum(map(label, groups)) < MIN_LABELS:
        groups = [g for g in groups if not label(g)] or groups
    for first, *below in groups:
        if first.origin == "screen":
            concept = terms.get(_heading_of(first.text))
            if concept and concept.term not in told:
                told.add(concept.term)
                meaning = concept.definition
                first = Item(meaning.text, None, meaning.origin, first.level, concept.term)
                below = [p for p in below if not same(p.text, meaning.text) and p.text != meaning.text]
                if meaning.origin == "ai":  # it explains the term, so what was said about it adds little
                    below = [p for p in below if p.origin == "screen"]
        else:
            long = len(first.text.split()) > MAX_WORDS
            known = [p.text for p in out] + facts
            explained = {term_key(t) for t in told}
            if (
                long
                or _heading_words(first.text, explained)
                or said == MAX_SAID
                or any(same(first.text, k) for k in known)
            ):
                continue
            said += 1
        out.append(first)
        shown = [p for p in below if p.origin == "screen"]
        extra = [p for p in below if p.origin != "screen" and len(p.text.split()) <= MAX_WORDS][:MAX_BELOW]
        out += [p for p in below if p in shown or p in extra]
    # A topic without anything short enough keeps its first point, rather than nothing.
    return out or points[:1]
