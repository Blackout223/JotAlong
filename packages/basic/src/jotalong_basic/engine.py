"""The model-free note engine. Every sentence in its notes was said, shown or typed by a person."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from jotalong_core.course import term_links
from jotalong_core.models import Concept, Frame, Item, LessonData, Note, Question, Topic
from jotalong_core.timeline import Sentence, is_punctuated, to_sentences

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
from .spoken import is_lower_case, name_things, reads_well, without_right
from .text import central, clean_sentence, content_stems, find_tools, key_phrases
from .topics import name_topic, split_topics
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
        note.concepts = find_concepts(sentences, keywords, known=known)
        note.commands = find_commands(sentences, data.frames)
        note.snippets = find_snippets(data.frames)
        note.visuals = [look_at(f) for f in data.frames]
        self.stands = reads_well if rough else lambda text: True
        note.concepts = [c for c in note.concepts if self.stands(c.definition.text)]
        note.examples = [i for i in distinct(find_examples(sentences)) if self.stands(i.text)]
        used = {i.text for i in note.examples} | {c.definition.text for c in note.concepts}
        note.takeaways = self._takeaways(sentences, ranks, used)
        used |= {i.text for i in note.takeaways}
        note.topics = self._topics(sentences, ranks, data.frames, note.concepts, used)
        note.overview = self._overview(sentences, note)
        note.questions = self._questions(note)
        note.relations = term_links(data, note.concepts)
        note.flashcards = [Question(ask(c), c.definition.text, c.definition.t) for c in note.concepts]
        if len(sentences) and not data.frames:
            note.warnings.append("No screenshots were captured, so commands shown only on screen are missing.")
        note.memory = {
            "summary": " ".join(i.text for i in note.overview)[:600],
            "terms": {c.term: c.definition.text for c in note.concepts},
        }
        return note

    def _overview(self, sentences: list[Sentence], note: Note) -> list[Item]:
        early = [s for i, s in enumerate(sentences) if i < 5 or i < len(sentences) * 0.2]
        early = [s for s in early if self.stands(clean_sentence(s.text))]
        picked = [s for s in early if INTRO.search(s.text) and len(s.text.split()) >= 7][:2]
        picked += [s for s in early if _PURPOSE.search(s.text) and s not in picked][:1]
        items = [Item(clean_sentence(s.text), s.start) for s in picked]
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
            if is_chatter(text) or points_at_screen(text) or is_vague(text) or not self.stands(text):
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
        frames: list[Frame],
        concepts: list[Concept],
        used: set[str],
    ) -> list[Topic]:
        out: list[Topic] = []
        names: set[str] = set()
        spans = split_topics(sentences, frames)
        for n, (a, b) in enumerate(spans):
            part = sentences[a:b]
            start = part[0].start if n else 0.0
            end = sentences[b].start if b < len(sentences) else max(part[-1].end, *(f.t for f in frames), 0)
            shown = [f for f in frames if start <= f.t < end or n == len(spans) - 1 and f.t >= start]
            terms = [c.term for c in concepts if start <= (c.definition.t or 0) < end]
            topic = Topic(name_topic(part, shown, terms, names), start, part[-1].end)
            topic.frame_ids = [f.id for f in shown]
            topic.points = self._points(part, ranks[a:b], used)
            used |= {p.text for p in topic.points}
            out.append(topic)
        return out

    def _points(self, part: list[Sentence], ranks: list[float], used: set[str]) -> list[Item]:
        scored = []
        for sentence, rank in zip(part, ranks, strict=True):
            text = clean_sentence(sentence.text)
            size = len(text.split())
            if not 7 <= size <= 45 or text in used or text.endswith("?") or is_chatter(text):
                continue
            if not self.stands(text) or len(set(content_stems(text))) < 3 or INTRO.search(text):
                continue
            score = rank + 0.15 * min(advice_score(text), 2) + 0.1 * bool(find_tools(text))
            # Leaning on an earlier sentence or on the picture makes a line hard to follow on its own.
            score -= 0.25 * bool(re.match(r"(?:it|this|that|they|these|those|he|she)\b", text, re.I))
            score -= 0.4 * points_at_screen(text) + 0.4 * is_vague(text)
            scored.append((score, Item(text, sentence.start)))
        minutes = (part[-1].end - part[0].start) / 60
        limit = min(6, max(2, round(minutes * 1.5)))
        best = distinct([i for _, i in sorted(scored, key=lambda x: -x[0])], 0.6)[:limit]
        return sorted(best, key=lambda i: i.t or 0)

    def _questions(self, note: Note) -> list[Question]:
        out = [Question(ask(c), c.definition.text, c.definition.t) for c in note.concepts[:6]]
        explained = list({c.said: c for c in reversed(note.commands) if c.said and "`" not in c.code}.values())[::-1]
        out += [Question(f"What does `{c.code}` do?", c.said, c.said_at) for c in explained[:4]]
        out += [gap for item in note.takeaways if (gap := _cloze(item, note))][:4]
        return out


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
