"""The model-free note engine.

The points on the instructor's slides lead each topic. What was said fills the gaps, shortened by fixed rules.
Everything in a note was said, shown or typed by a person.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import replace
from typing import Any

from jotalong_core.course import mentions, term_key, term_links
from jotalong_core.models import Concept, Item, LessonData, Note, Question, Topic
from jotalong_core.timeline import Sentence, is_punctuated, to_sentences

from .compare import find_comparisons
from .extract import (
    INTRO,
    advice_score,
    distinct,
    find_commands,
    find_concepts,
    find_examples,
    find_snippets,
    is_chatter,
    is_vague,
)
from .extract import _deictic as points_at_screen
from .extract import _with_words as with_words
from .page import around, first_blocks, page_code, page_terms, spans, task_at
from .shorten import shorten, split_long
from .slides import Slide, read_slides, slide_concepts
from .spoken import is_lower_case, name_things, reads_well, without_right
from .text import central, clean_sentence, content_stems, find_tools, key_phrases, similarity
from .topics import begins, name_topic, split_topics
from .visual import look_at

_PURPOSE = re.compile(
    r"\b(?:by the end|the goal|the purpose|so that you|the reason (?:we|you)|why (?:do )?(?:we|you) need)\b", re.I
)


class RulesEngine:
    name = "rules"
    label = "Without AI"
    uses_ai = False

    def __init__(self, settings: dict[str, Any]) -> None:
        self.settings = settings
        self.stands: Callable[[str], bool] = lambda text: True

    def generate(self, data: LessonData, progress: Any = None) -> Note:
        sentences = to_sentences(data.cues)
        rough = not is_punctuated(data.cues)
        if rough:
            sentences = without_right(sentences)
        if is_lower_case(data.cues):
            sentences = name_things(sentences)
        everything = " ".join(s.text for s in sentences) + "\n" + "\n".join(f.text for f in data.frames)
        keywords = key_phrases(sentences)
        ranks = central(sentences)
        note = Note(title=data.lesson.title, engine=self.name, keywords=keywords)
        note.tools = find_tools(everything)[:12]
        known = [t for lesson in (*data.course_context, *data.library) for t in lesson.get("terms", {})]
        note.concepts = find_concepts(sentences, keywords, 12 + 6 * len(first_blocks(data.page)), known)
        read = data.lesson.reading
        # Nobody speaks on a page, and its code can be copied. Only its pictures still have to be read.
        note.commands = find_commands([] if read else sentences, data.frames)
        note.snippets = find_snippets(data.frames)
        if read:
            commands, snippets = page_code(data.page)
            note.commands = [with_words(c, around(c.t, sentences, data.page)) for c in commands] + note.commands
            note.snippets = snippets + note.snippets
        note.visuals = [look_at(f) for f in data.frames]
        self.stands = reads_well if rough else lambda text: True
        note.concepts = [c for c in note.concepts if self.stands(c.definition.text)]
        slides = [] if read else [s for s in read_slides(data.frames) if _is_slide(note, s)]
        named = {c.definition.t: c.definition.text for c in note.concepts if ": " in c.definition.text}
        note.concepts = _with_slides(note.concepts, *slide_concepts(slides, sentences))
        terms, defined = page_terms(data.page)
        note.concepts = _with_slides(note.concepts, terms, [])
        if read:
            told = {c.definition.text for c in note.concepts}
            for command in note.commands:  # a sentence that explains two commands, or a term, stands there once
                command.said = "" if command.said in told else command.said
                told.add(command.said)
        note.comparisons = find_comparisons(note.title, [s.text for s in sentences], note.concepts)
        note.examples = [i for i in distinct(find_examples(sentences)) if self.stands(i.text)]
        used = {i.text for i in note.examples} | {c.definition.text for c in note.concepts} | defined
        note.takeaways = self._takeaways(sentences, ranks, used)
        used |= {i.text for i in note.takeaways}
        note.topics = self._topics(sentences, ranks, data, note.concepts, used, slides, named)
        note.examples = [replace(i, text=shorten(i.text, example=True)) for i in note.examples]
        note.takeaways = [replace(i, text=shorten(i.text)) for i in note.takeaways]
        note.overview = self._overview(sentences, note, read)
        note.questions = self._questions(note)
        note.relations = term_links(data, note.concepts)
        note.flashcards = [Question(ask(c), c.definition.text, c.definition.t) for c in note.concepts]
        if len(sentences) and not data.frames and not read:
            note.warnings.append("No screenshots were captured, so commands shown only on screen are missing.")
        note.memory = {
            "summary": " ".join(i.text for i in note.overview)[:600],
            "terms": {c.term: c.definition.text for c in note.concepts},
        }
        return note

    def _overview(self, sentences: list[Sentence], note: Note, read: bool = False) -> list[Item]:
        early = [s for i, s in enumerate(sentences) if i < 5 or i < len(sentences) * 0.2]
        early = [s for s in early if self.stands(clean_sentence(s.text))]
        picked = [s for s in early if INTRO.search(s.text) and len(s.text.split()) >= 7][:2]
        picked += [s for s in early if _PURPOSE.search(s.text) and s not in picked][:1]
        if read and not picked:  # a text begins with what it is about
            picked = [
                s for s in early if len(s.text.split()) >= 7 and s.text[-1] not in ":?" and not is_chatter(s.text)
            ][:2]
        items = [Item(clean_sentence(s.text), s.start) for s in picked]
        if not items and (main := _main_concept(note)):
            text = main.definition.text
            named = re.match(rf"(?:an? |the )?{re.escape(main.term)}\b", text, re.I)
            items.append(replace(main.definition, text=text if named else f"{main.term}: {text}"))
        covered = [t.title for t in note.topics]
        if len(covered) > 1:
            items.append(
                Item(f"Topics, in order: {'; '.join(covered[:10])}{' and more' if len(covered) > 10 else ''}.")
            )
        elif note.keywords:
            items.append(Item(f"Main terms: {', '.join(note.keywords[:6])}."))
        return items

    def _takeaways(self, sentences: list[Sentence], ranks: list[float], used: set[str]) -> list[Item]:
        scored = []
        for i, sentence in enumerate(sentences):
            text = clean_sentence(sentence.text)
            strength = advice_score(text)
            if not strength or not 6 <= len(text.split()) <= 45 or text in used or text.endswith("?"):
                continue
            if is_chatter(text) or points_at_screen(text) or is_vague(shorten(text)) or not self.stands(text):
                continue
            scored.append((strength + ranks[i], Item(text, sentence.start)))
        minutes = (sentences[-1].end - sentences[0].start) / 60 if sentences else 0
        limit = min(8, max(5, round(minutes / 2)))
        best = distinct([item for _, item in sorted(scored, key=lambda x: -x[0])])[:limit]
        return sorted(best, key=lambda i: i.t or 0)

    def _topics(
        self,
        sentences: list[Sentence],
        ranks: list[float],
        data: LessonData,
        concepts: list[Concept],
        used: set[str],
        slides: list[Slide],
        named: dict[float | None, str],
    ) -> list[Topic]:
        out: list[Topic] = []
        names: set[str] = set()
        frames, page = data.frames, data.page
        # The headings of a page say where its parts begin and what they are called.
        parts = spans(sentences, page) or [(a, b, "", 0.0) for a, b in split_topics(sentences, [] if page else frames)]
        for n, (a, b, heading, _) in enumerate(parts):
            part = sentences[a:b]
            start = begins(sentences, frames, a, page)
            end = begins(sentences, frames, b, page)
            shown = [f for f in frames if start <= f.t < end or n == len(parts) - 1 and f.t >= start]
            terms = [c.term for c in concepts if start <= (c.definition.t or 0) < end]
            title = heading or name_topic(part, [] if page else shown, terms, names)
            topic = Topic(title, start, part[-1].end, task=task_at(page, part[0].start))
            topic.frame_ids = [f.id for f in shown]
            here = [s for s in slides if start <= s.t < end or n == len(parts) - 1 and s.t >= start]
            topic.points = [
                Item(text, slide.t, "screen", level)
                for slide in here
                for level, text in _outline(slide, slide.title != topic.title)
            ]
            topic.points += self._points(part, ranks[a:b], used, topic.points, named)
            if out and not heading and title.startswith("More on"):  # nothing names this stretch, so the topic goes on
                out[-1].end = topic.end
                out[-1].points += topic.points
                out[-1].frame_ids += topic.frame_ids
            else:
                out.append(topic)
        _place_below(out)
        return out

    def _points(
        self,
        part: list[Sentence],
        ranks: list[float],
        used: set[str],
        shown: list[Item],
        named: dict[float | None, str],
    ) -> list[Item]:
        """The best of what was said here, shortened, without what the slides already say."""
        scored = []
        told_there = [i.text for i in shown if len(i.text.split()) > 3]  # a bare term leaves its meaning to be told
        for sentence, rank in zip(part, ranks, strict=True):
            text = named.get(sentence.start) or clean_sentence(sentence.text)
            size = len(text.split())
            if not 7 <= size <= 45 or text in used or text.endswith(("?", ":")) or is_chatter(text):
                continue
            if not self.stands(text) or len(set(content_stems(text))) < 3 or INTRO.search(text):
                continue
            if sentence.start not in named and any(text.rstrip(".") in x for x in named.values()):
                continue  # the next sentence gives this a name
            teaches = bool(_TEACHES.search(shorten(text)))
            told = bool(_TOLD.search(text)) and not named.get(sentence.start)
            if shown and (told or not (named.get(sentence.start) or teaches or advice_score(text))):
                continue  # the slides carry the note, so only add what explains something
            if (
                _LOOSE.match(text)
                or _STORY.search(text.rstrip(".:"))
                or any(similarity(text, x) > 0.6 for x in told_there)
            ):
                continue
            score = rank + 0.15 * min(advice_score(text), 2) + 0.1 * bool(find_tools(text))
            # Leaning on an earlier sentence or on the picture makes a line hard to follow on its own.
            score -= 0.25 * bool(re.match(r"(?:it|this|that|they|these|those|he|she)\b", text, re.I))
            score += (
                0.15 * teaches
                + 0.5 * any(_is_about(text, i.text, set()) for i in shown)
                - 0.3 * told
                + (sentence.start in named)
            )
            score -= 0.4 * points_at_screen(text) + 0.4 * is_vague(text)
            score -= 0.3 * bool(re.search(r"\b(?:I|my|me|mine)\b", text)) + 0.2 * bool(
                re.search(r"\bhere\b", text, re.I)
            )
            scored.append((score, Item(text, sentence.start)))
        minutes = (part[-1].end - part[0].start) / 60
        limit = min(6, max(2, round(minutes * 1.5))) + sum(s.start in named for s in part)
        best = distinct([i for _, i in sorted(scored, key=lambda x: -x[0])], 0.6)[:limit]
        used |= {i.text for i in best}
        out = []
        for item in sorted(best, key=lambda i: i.t or 0):
            first, *more = split_long(shorten(item.text))
            out.append(Item(first, item.t))
            out += [Item(x, None, "said", 1) for x in more]
        return out

    def _questions(self, note: Note) -> list[Question]:
        out = [Question(ask(c), c.definition.text, c.definition.t) for c in note.concepts[:6]]
        explained = list({c.said: c for c in reversed(note.commands) if c.said and "`" not in c.code}.values())[::-1]
        out += [Question(f"What does `{c.code}` do?", c.said, c.said_at) for c in explained[:4]]
        out += [gap for item in note.takeaways if (gap := _cloze(item, note))][:4]
        return out


# The instructor's own story of the demo, not something to learn.
_STORY = re.compile(
    r"\bprevious example\b|^(?:this|that)(?:'s| is) (?:our|my|where)\b|^we have\b|\bsorry\b|\byou(?:'ve| have) probably\b|^this is (?:obviously|clearly)\b"
    r"|\bI(?:'m| am) (?:just )?(?:going to|gonna)\b|^(?:so |and )?that(?:'s| is) (?:essentially |basically |like )?(?:how|what|why|it|like)\b"
    r"|\bin this video\b|\bthe following$|\bwe(?:'re| are) going to (?:go through|look at|see|talk about|cover)\b"
    r"|\bI (?:went|clicked|opened|typed|received|got)\b|\bmy (?:last|first|own) \w+",
    re.I,
)


# The second half of a thought. Without the first half it says nothing.
_LOOSE = re.compile(
    r"(?:which|whether|plus|or|only|otherwise|like|than|rather than|yes|no|maybe)\b(?! (?:the|one)\b)|because\b[^,]*$",
    re.I,
)


# What happened in the demo, told in the past tense.
_TOLD = re.compile(
    r"\b(?:was|were|asked|noticed|looked|came|had|did|told|sent me|opened|tried|wanted|expected|showed|said)\b(?! by\b)",
    re.I,
)
# Says how something works, what it is for or what to do.
_TEACHES = re.compile(
    r"\b(?:means?|because|so that|which (?:means|is|lets|allows|makes)|allows?|lets|prevents?|protects?|requires?|needs?"
    r"|uses? [\w -]{1,40} to|controls?|connects?|stores?|causes?|instead of|rather than|unless|otherwise|used (?:to|for)|responsible for|depends? on|difference|types? of"
    r"|can|cannot|can't|will|might|may|must|should|always|never|usually|often|typically|every|only)\b"
    r"|^(?:check|use|avoid|if|when|to) ",
    re.I,
)


def _place_below(topics: list[Topic]) -> None:
    """Move what was said about a point of a slide below that point, so that the note reads as one outline."""
    title = {s for t in topics for s in content_stems(t.title)}
    for topic in topics:
        for item in [p for p in topic.points if p.origin == "said" and p.level == 0]:
            home = next(
                (
                    (other, n)
                    for other in topics
                    for n, p in enumerate(other.points)
                    if p.origin == "screen"
                    and abs((p.t or 0) - (item.t or 0)) < 150
                    and _is_about(item.text, p.text, title)
                ),
                None,
            )
            if not home:
                continue
            other, n = home
            at = topic.points.index(item)
            size = 1
            while (
                at + size < len(topic.points)
                and topic.points[at + size].level > 0
                and topic.points[at + size].t is None
            ):
                size += 1
            moved = topic.points[at : at + size]
            del topic.points[at : at + size]
            n -= size if other is topic and at < n else 0
            level = other.points[n].level
            end = n + 1
            while end < len(other.points) and other.points[end].level > level:
                end += 1
            head, _, rest = re.sub(
                r"^((?:an? )?[\w-]+(?: [\w-]+){0,3}?) is (?=(?:when|where|an?|the) )", r"\1: ", moved[0].text
            ).partition(": ")
            if rest and len(head.split()) <= 6:
                moved[0] = replace(moved[0], text=rest[0].upper() + rest[1:])  # the point above names the term
            other.points[end:end] = [replace(m, level=m.level + level + 1) for m in moved]


def _is_about(said: str, point: str, title: set[str]) -> bool:
    """Does the sentence explain the term that this point of the slide starts with?"""
    if point.endswith("?"):
        return False
    head = re.split(r"\s*[(:–]", point)[0]
    term = set(content_stems(head)) - title
    if not term or len(head.split()) > 3:
        return similarity(said, point) >= 0.45
    return term <= set(content_stems(" ".join(said.split()[:8])))


def _is_slide(note: Note, slide: Slide) -> bool:
    """Terminals, editors and web pages can have lines that look like points."""
    return any(v.kind == "slide" and v.t == slide.t for v in note.visuals)


def _outline(slide: Slide, titled: bool) -> list[tuple[int, str]]:
    """The points of a slide, below its title when the topic is called something else."""
    return [(0, slide.title), *((level + 1, text) for level, text in slide.points)] if titled else slide.points


def _with_slides(said: list[Concept], points: list[Concept], titles: list[Concept]) -> list[Concept]:
    """A point on a slide beats what was said about a term. The title of a slide only fills a gap."""
    found = {term_key(c.term): c for c in titles}
    found.update({term_key(c.term): c for c in said})
    found.update({term_key(c.term): c for c in points})
    return sorted(found.values(), key=lambda c: c.definition.t or 0)


def _main_concept(note: Note) -> Concept | None:
    """The concept that the lesson is named after."""
    title = term_key(note.title)
    return next((c for c in note.concepts if mentions(term_key(c.term), title)), None)


def ask(concept: Concept) -> str:
    """A question about a term, in the grammar its definition uses."""
    text, term = concept.definition.text, concept.term
    if " stands for " in text:
        return f"What does {term} stand for?"
    if re.search(rf"\b{re.escape(term.lower())}\b", text):
        term = term.lower()  # "A tag is a name": only the list of concepts gives it a capital
    article = re.match(rf"(an?|the) {re.escape(term)}\b", text, re.I)
    if article:
        return f"What is {article.group(1).lower()} {_mid(term)}?"
    plural = re.match(rf"{re.escape(term)} (?:are|mean|refer|allow|let|enable|provide|contain)\b", text, re.I)
    return f"What {'are' if plural else 'is'} {_mid(term)}?"


def _mid(term: str) -> str:
    """The term as written in the middle of a sentence, when it was only capitalised for a list."""
    return term[0].lower() + term[1:] if " " in term and term[1:].islower() else term


def _cloze(item: Item, note: Note) -> Question | None:
    """Blank out the most telling term of a sentence."""
    names = re.findall(r"\b[a-z]+[A-Z]\w+|\b[A-Z]\w*[A-Z]\w*", item.text)
    rare_first = sorted(note.keywords, key=lambda k: (-len(k.split()), -note.keywords.index(k)))
    for term in [*names, *rare_first]:
        pattern = re.compile(rf"\b{re.escape(term)}\b", re.I)
        if len(pattern.findall(item.text)) == 1:
            return Question(f"Fill in the gap: {pattern.sub('_____', item.text)}", term, item.t)
    return None
