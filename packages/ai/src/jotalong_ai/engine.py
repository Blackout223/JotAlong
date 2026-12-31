"""The AI note engine.

A lesson is split into parts by the same rules as the model-free edition. A model writes notes for each
part, then ties them together. Three things keep small local models honest:

* commands and code come from the rules, copied from the source; the model may only explain them;
* every statement is checked against the lesson, and dropped or labelled when it is not backed by it;
* if the model fails on a part, that part uses the model-free result instead.

When the model does its work, raw text of a slide or a transcript is never put between its notes.
"""

from __future__ import annotations

import logging
import re
from dataclasses import replace
from pathlib import Path
from typing import Any

from jotalong_basic.compare import find_comparisons
from jotalong_basic.engine import RulesEngine, ask
from jotalong_basic.extract import distinct, is_chatter
from jotalong_basic.page import spans, task_at
from jotalong_basic.slides import Slide, read_slides
from jotalong_basic.text import content_stems, similarity
from jotalong_basic.topics import begins, split_topics
from jotalong_core import plugins
from jotalong_core.course import Guide, Theme, mentions, term_key, term_links, used_terms
from jotalong_core.models import (
    Block,
    Code,
    Comparison,
    Concept,
    Frame,
    Item,
    LessonData,
    Note,
    Practice,
    Question,
    Relation,
    Scenario,
    Topic,
    Visual,
)
from jotalong_core.net import is_local
from jotalong_core.timeline import Sentence, stamp, to_sentences

from . import prompts
from .grounding import Source
from .providers import ProviderError

log = logging.getLogger(__name__)

MIN_WORDS, MAX_WORDS = 220, 900
PAGE_WORDS = 90  # as MIN_WORDS, for a part of a web page
MAX_SCREEN_LINES = 40
MAX_DESCRIBED = 4
MAX_COURSE_TEXT = 12000
MAX_EXAMPLE_WORDS = 70
MAX_COURSE_TERMS = 40
MAX_MISSED = 3  # points for the slides of one part that the model skipped at first
MAX_QUOTED = 12  # words. A longer takeaway in the exact words of the lesson is a quote


class AiEngine:
    name = "ai"
    label = "With AI"
    uses_ai = True

    def __init__(self, settings: dict[str, Any]) -> None:
        self.settings = settings

    def _provider(self) -> Any:
        return plugins.create("providers", self.settings["provider"], self.settings)

    def generate(self, data: LessonData, progress: Any = None) -> Note:
        rules = RulesEngine(self.settings).generate(data)
        provider_class = plugins.load("providers").get(self.settings["provider"])
        if provider_class is None:
            return _fall_back(rules, f"The AI service {self.settings['provider']} is not installed.")
        provider = self._provider()
        ready, message = provider.check()
        if not ready:
            return _fall_back(rules, message)
        try:
            return self._write(data, rules, provider, progress or (lambda *_: None))
        except ProviderError as error:
            return _fall_back(rules, str(error))

    def _write(self, data: LessonData, rules: Note, provider: Any, progress: Any) -> Note:
        lesson = data.lesson
        sentences = to_sentences(data.cues)
        if not sentences:
            return _fall_back(rules, "There were no words for the model to work with.")
        parts = split_parts(sentences, data.frames, data.page)
        total = len(parts) + 1
        before = _course_so_far(data)
        earlier = [f"{t} {d}" for m in data.course_context for t, d in m.get("terms", {}).items()]
        taught = [t for m in data.course_context for t in m.get("terms", {})]
        note = Note(title=lesson.title, engine=f"ai:{self.settings['model']}")
        note.keywords, note.tools, note.snippets = rules.keywords, rules.tools, rules.snippets
        note.commands = [replace(c) for c in rules.commands]
        note.visuals = rules.visuals
        dropped = failed = 0
        kinds = {v.t: v.kind for v in rules.visuals}
        slides = [s for s in ([] if data.page else read_slides(data.frames)) if kinds.get(s.t) == "slide"]

        for n, (a, b) in enumerate(parts):
            progress(n + 1, total)
            part = sentences[a:b]
            start = begins(sentences, data.frames, a, data.page)
            end = begins(sentences, data.frames, b, data.page)
            frames = [f for f in data.frames if start <= f.t < end]
            commands = [c for c in note.commands if start <= (c.t or 0) < end]
            try:
                answer = self._ask_part(
                    provider,
                    data,
                    n,
                    len(parts),
                    part,
                    frames,
                    commands,
                    note,
                    before,
                    [s for s in slides if start <= s.t < end],
                )
                topic, lost = _read_part(answer, part, frames, commands, note, earlier, taught)
                dropped += lost
            except (ValueError, KeyError, TypeError, AttributeError) as error:
                log.warning("part %d was unusable: %s", n + 1, type(error).__name__)
                failed += 1
                topic = _rules_topic(rules, start, end, part)
                note.concepts += [c for c in rules.concepts if start <= (c.definition.t or 0) < end]
                note.examples += [e for e in rules.examples if start <= (e.t or 0) < end]
            else:
                missed = _overlooked(rules, start, end, topic.points)
                source = Source(part, "\n".join(f.text for f in frames), earlier)
                topic.points = self._reword(provider, data, missed, part, source, topic.points) + topic.points
            topic.title = _heading(sentences, data.page, a, b) or topic.title
            topic.task = task_at(data.page, part[0].start)
            topic.frame_ids = [f.id for f in frames]
            note.topics.append(topic)

        # A term that a slide or the instructor defines is never left out, also when the model overlooked it. The
        # lesson's own definition also replaces one that the lesson does not back.
        given = [c for c in rules.concepts if c.definition.origin == "screen" or _DEFINES.search(c.definition.text)]
        backed = [c for c in note.concepts if c.definition.origin != "extra"]
        note.concepts = _merge_concepts(backed + given + note.concepts)
        if given:
            note.concepts.sort(key=lambda c: c.definition.t or 0)
        note.examples = distinct(note.examples)
        progress(total, total)
        source = Source(sentences, "\n".join(f.text for f in data.frames), earlier)
        try:
            dropped += self._finish(provider, data, note, source, before, rules)
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            log.warning("the summary was unusable: %s", type(error).__name__)
            note.overview, note.takeaways, note.questions = rules.overview, rules.takeaways, rules.questions
            failed += 1
        try:
            self._compare(provider, data, note, source, rules)
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            log.warning("the table was unusable: %s", type(error).__name__)
        told = " ".join(i.text for i in note.overview)
        for topic in note.topics:
            if topic.summary and (
                len(note.topics) == 1 or topic.summary.text[:60] in told or _REPORTED.match(topic.summary.text)
            ):
                topic.summary = None  # the overview says the same, or it only announces what the points say
        # A gap to fill in is a sentence of the instructor with a word left out, so it is a quote.
        note.questions = note.questions or [q for q in rules.questions if not q.question.startswith("Fill in the gap")]
        _right_names(note, source)
        self._describe(provider, data, note)
        note.relations += term_links(data, note.concepts)
        cards = [Question(ask(c), c.definition.text, c.definition.t, "ai") for c in note.concepts]
        note.flashcards = cards + note.questions
        if failed:
            note.warnings.append(f"The model failed on {failed} of {total} steps. Those parts were written without AI.")
        if dropped:
            note.warnings.append(f"Statements by the model left out because the lesson did not back them: {dropped}.")
        note.memory = {
            "summary": " ".join(i.text for i in note.overview)[:600],
            "terms": {c.term: c.definition.text for c in note.concepts},
        }
        return note

    def _ask_part(
        self,
        provider: Any,
        data: LessonData,
        n: int,
        total: int,
        part: list[Sentence],
        frames: list[Frame],
        commands: list[Code],
        note: Note,
        before: str,
        slides: list[Slide],
    ) -> dict[str, Any]:
        lines = [f"[{i}] {s.text}" for i, s in enumerate(part, 1)]
        seen: dict[str, None] = {}
        outlines = [line for s in slides for line in (s.title, *(f"{'  ' * n}- {text}" for n, text in s.points))]
        on_slides = {x.t for x in slides}
        for frame in (f for f in frames if f.t not in on_slides):
            seen.update(dict.fromkeys(x.text.strip() for x in frame.lines if x.conf > 0.7 and len(x.text) > 2))
        prompt = prompts.part_prompt(
            data.lesson.course,
            data.lesson.title,
            n + 1,
            total,
            lines,
            list(seen)[:MAX_SCREEN_LINES],
            [c.code for c in commands],
            [c.term for c in note.concepts],
            before if n == 0 else "",
            [f"{e['term']}: {e['definition'][:200]}" for e in used_terms(data, " ".join(s.text for s in part))],
            outlines,
            Source(part, "\n".join(f.text for f in frames)).names[:12],
            bool(data.page),
        )
        schema = prompts.part_schema(len(commands), len(part))
        try:
            return provider.ask(prompts.SYSTEM, prompt, schema)
        except ValueError:
            return provider.ask(prompts.SYSTEM, prompt + "\n\nKeep the answer short.", schema)

    def _reword(
        self,
        provider: Any,
        data: LessonData,
        missed: list[Item],
        part: list[Sentence],
        source: Source,
        written: list[Item],
    ) -> list[Item]:
        """Points for what a slide shows and the model skipped, in its own words.

        The text of a slide alone, such as "GPU" or "Node", tells a reader nothing. So what the model cannot explain is
        left out. The screenshot still shows it.
        """
        if not any(len(i.text.split()) > 2 for i in missed):
            return []  # only labels, such as the boxes of a diagram
        lines = [f"[{n}] {s.text}" for n, s in enumerate(part, 1)]
        shown = [f"{'  ' * i.level}- {i.text}" for i in missed]
        try:
            answer = provider.ask(
                prompts.SYSTEM, prompts.reword_prompt(data.lesson.title, shown, lines), prompts.REWORD_SCHEMA
            )
            entries = [(_plain(str(e["text"])), e.get("lines")) for e in answer["points"]]
            points = [
                Item(text, t if (t := source.locate(text, named)) is not None else missed[0].t, "ai")
                for text, named in entries
                if len(text.split()) > 3  # less is a label
                and _stands_alone(text)
                and not is_chatter(text)
                and not _ANNOUNCES.match(text)
                and not source.from_elsewhere(text)
                and source.supports(text)
            ]
        except (ProviderError, ValueError, KeyError, TypeError, AttributeError) as error:
            log.warning("the points of a slide were unusable: %s", type(error).__name__)
            return []  # the part itself is written, so this must not cost the note
        known = [i for i in written if not i.level]
        return distinct([*known, *points])[len(distinct(known)) :][:MAX_MISSED]

    def _finish(self, provider: Any, data: LessonData, note: Note, source: Source, before: str, rules: Note) -> int:
        written = []
        for topic in note.topics:
            written.append(f"## {topic.title}")
            written += [topic.summary.text] if topic.summary else []
            written += [f"- {p.text}" for p in topic.points]
        written += [f"- {c.term}: {c.definition.text}" for c in note.concepts]
        terms = [c.term for c in note.concepts]
        notes = "\n".join(written)[:12000]
        answer = provider.ask(
            prompts.FINAL_SYSTEM,
            prompts.final_prompt(
                data.lesson.title, data.lesson.course, notes, terms, before, [i.text for i in rules.takeaways]
            ),
            prompts.final_schema(terms),
        )
        dropped = 0
        for key in ("what_is_taught", "why_it_matters"):
            text = source.without_mix_ups(str(answer[key]).strip())
            if text:
                # A purpose is often the model's own reasoning, so it is labelled unless the lesson says it.
                note.overview.append(Item(text, None, "ai" if source.supports(text, 0.5) else "extra"))
        for entry in answer["takeaways"]:
            text = _plain(str(entry["text"]))
            if not _stands_alone(text) or _quoted(text, source):
                continue
            t = source.locate(text)
            if t is not None and source.supports(text) and not source.from_elsewhere(text):
                note.takeaways.append(Item(text, t, "ai"))
            else:
                dropped += 1
        written_already = [p for t in note.topics for p in t.points]
        written_already += [c.definition for c in note.concepts]
        fresh = distinct([*written_already, *note.takeaways], 0.85)[len(distinct(written_already, 0.85)) :]
        note.takeaways = distinct(fresh)
        for entry in answer["questions"]:
            question, reply = _question(entry)
            t = source.locate(reply)
            if question and t is not None and source.supports(reply, 0.5) and not source.from_elsewhere(reply):
                note.questions.append(Question(question, reply, t, "ai"))
            else:
                dropped += 1
        note.relations += _read_relations(answer.get("relations", []), source)
        return dropped

    def _compare(self, provider: Any, data: LessonData, note: Note, source: Source, rules: Note) -> None:
        """Put things that the lesson contrasts next to each other. The rules choose them, the model fills the table."""
        texts = [s.text for s in source.sentences]
        note.comparisons = find_comparisons(note.title, texts, note.concepts)
        # A term that is only talked about, and never defined, can be compared all the same.
        known = {term_key(c.term) for c in note.concepts}
        named = [
            Concept(k, Item("It is talked about in this lesson.")) for k in rules.keywords if term_key(k) not in known
        ]
        for found in find_comparisons(note.title, texts, [*note.concepts, *rules.concepts, *named])[:1]:
            keys = [term_key(t) for t in found.things]
            about = [any(mentions(k, term_key(x)) for k in keys) for x in texts]
            # The sentence after one that names a thing often says more about it.
            near = [x for n, x in enumerate(texts) if about[n] or n and about[n - 1]][:40]
            if sum(about) < 3:
                continue
            answer = provider.ask(
                prompts.COMPARE_SYSTEM,
                prompts.compare_prompt(found.things, near),
                prompts.compare_schema(len(found.things)),
            )
            if table := _read_comparison(answer, found.things, note, source):
                others = [c for c in note.comparisons if not {term_key(t) for t in c.things} & set(keys)]
                note.comparisons = [table, *others]

    def _ready(self) -> Any:
        """The model for something that the person asked for now, so a problem is told instead of worked around."""
        provider_class = plugins.load("providers").get(self.settings["provider"])
        if provider_class is None:
            raise ProviderError(f"The AI service {self.settings['provider']} is not installed.")
        provider = self._provider()
        ready, message = provider.check()
        if not ready:
            raise ProviderError(message)
        return provider

    def answer(self, question: str, notes: list[str]) -> tuple[str, list[int]]:
        """Answer from numbered notes. Returns the answer, empty when they do not hold one, and the notes it is from."""
        try:
            answer = self._ready().ask(
                prompts.ANSWER_SYSTEM, prompts.answer_prompt(question, notes), prompts.ANSWER_SCHEMA
            )
            if not answer["covered"]:
                return "", []
            source = Source([Sentence(text, n, n) for n, text in enumerate(notes, 1)])
            text = re.sub(r"\s*\[\d+(?:, ?\d+)*\]", "", str(answer["reply"])).strip()
            kept = [x for x in re.split(r"(?<=[.!?])\s+(?=[A-Z])", text) if source.supports(x, 0.55)]
            used = [int(n) for n in answer["taken_from"] if 0 < int(n) <= len(notes)]
            used += [int(n) for x in kept if (n := source.locate(x)) is not None]
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            log.warning("the answer was unusable: %s", type(error).__name__)
            return "", []
        return " ".join(kept), sorted(set(used)) if kept else []

    def embed(self, texts: list[str], questions: bool) -> list[list[float]]:
        """Vectors for the search by meaning. Whole transcripts go through it, so only a model on this computer may."""
        if not is_local(self.settings["provider_url"]):
            raise ProviderError("The search by meaning only works with a model on this computer.")
        provider_class = plugins.load("providers").get(self.settings["provider"])
        if not hasattr(provider_class, "embed"):
            raise ProviderError("This AI service cannot search by meaning.")
        model = self.settings["search_model"].strip()
        before = next((p[questions] for name, p in prompts.SEARCH_PREFIXES.items() if name in model.lower()), "")
        return self._provider().embed([before + t for t in texts], model)

    def practice(self, data: LessonData, note: Note) -> Practice:
        written = _written(note)
        commands = [c.code for c in note.commands]
        prompt = prompts.practice_prompt(
            data.lesson.title, data.lesson.course, "\n".join(written)[:9000], commands[:20]
        )
        try:
            answer = self._ready().ask(prompts.PRACTICE_SYSTEM, prompt, prompts.PRACTICE_SCHEMA)
            steps = [re.sub(r"^\s*(?:step )?\d+[.):]\s*", "", str(s), flags=re.I).strip() for s in answer["steps"]]
            made = Practice(
                str(answer["aim"]).strip(),
                [" ".join(s.split()) for s in steps if s],
                " ".join(str(answer["success"]).split()),
                " ".join(str(answer["bring"]).split()),
                " ".join(str(answer.get("undo", "")).split()),
            )
            # A model forgets this easily, and a cloud bill is worse than a warning too many.
            made.costs = answer.get("will_cost_money") is True or bool(_PAID.search(f"{made.title} {made.needs}"))
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            log.warning("the task was unusable: %s", type(error).__name__)
            raise ProviderError("The model did not write a usable task. Try again.") from None
        if not made.title or len(made.steps) < 3:
            raise ProviderError("The model did not write a usable task. Try again.")
        made.unknown = _not_shown(made, data, note)
        return made

    def scenarios(self, data: LessonData, note: Note) -> list[Scenario]:
        """Situations with a choice of answers.

        Small models write questions that do not fit their own answer. So the lesson has to support each fact and
        answer. Then the model takes its own test without knowing the answers, and what it gets wrong is left out.
        """
        written = "\n".join(_written(note))[:9000]
        commands = [c.code for c in note.commands]
        prompt = prompts.scenario_prompt(data.lesson.title, data.lesson.course, written, commands[:20])
        source = Source(to_sentences(data.cues), "\n".join([*(f.text for f in data.frames), written]))
        provider = self._ready()
        made: list[Scenario] = []
        try:
            answer = provider.ask(prompts.SCENARIO_SYSTEM, prompt, prompts.SCENARIO_SCHEMA)
            for entry in answer["scenarios"]:
                fact, question, right = (" ".join(str(entry[k]).split()) for k in ("fact", "situation", "right"))
                options = [right, *(" ".join(str(x).split()) for x in entry["wrong"])]
                if not all(options) or "?" not in question or not 3 <= len(options) == len(set(map(term_key, options))):
                    continue
                if term_key(question) in {term_key(s.question) for s in made}:
                    continue
                if _made_up(f"{question} {right} {fact}", data, note) or not source.supports(fact, 0.5):
                    continue
                if source.supports(right, 0.4):
                    made.append(Scenario(question, options, fact, source.locate(fact)))
            made = self._passed(provider, written, made)
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            log.warning("the scenarios were unusable: %s", type(error).__name__)
            made = []
        if not made:
            raise ProviderError("The model wrote no scenario that the lesson supports. Try again.")
        return made

    def _passed(self, provider: Any, written: str, made: list[Scenario]) -> list[Scenario]:
        """The questions that the model answers right when it does not know which option is meant."""
        if not made:
            return []
        shown = [(s.question, sorted(s.options, key=term_key)) for s in made]
        prompt = prompts.scenario_check_prompt(written, shown)
        given = provider.ask(prompts.SCENARIO_CHECK_SYSTEM, prompt, prompts.SCENARIO_CHECK_SCHEMA)["answers"]
        return [
            s
            for s, (_, options), n in zip(made, shown, given, strict=False)
            if 0 < int(n) <= len(options) and options[int(n) - 1] == s.options[0]
        ]

    def _describe(self, provider: Any, data: LessonData, note: Note) -> None:
        """Look at the pictures that text recognition cannot explain: diagrams first, then those you took."""
        model = self.settings["vision_model"]
        if not model:
            return
        frames = {f.id: f for f in data.frames}
        order = {"diagram": 0, "picture": 2, "slide": 3}
        wanted = [
            (1 if frames[v.frame_id].reason == "manual" and v.kind != "diagram" else order[v.kind], v.t, v)
            for v in note.visuals
            if v.kind in order or frames[v.frame_id].reason == "manual"
        ]
        for _, _, visual in sorted(wanted, key=lambda x: x[:2])[:MAX_DESCRIBED]:
            frame = frames[visual.frame_id]
            topic = next((t.title for t in reversed(note.topics) if t.start <= frame.t), note.title)
            seen = list(dict.fromkeys(x.text.strip() for x in frame.lines if x.conf > 0.7))[:MAX_SCREEN_LINES]
            try:
                answer = provider.ask(
                    prompts.VISION_SYSTEM,
                    prompts.vision_prompt(note.title, topic, seen),
                    prompts.VISION_SCHEMA,
                    image=Path(data.media) / frame.path,
                    model=model,
                )
                _read_picture(answer, visual, frame)
            except (ProviderError, OSError) as error:
                note.warnings.append(f"Screenshots were not described: {error}")
                return
            except (ValueError, KeyError, TypeError, AttributeError) as error:
                log.warning("a picture description was unusable: %s", type(error).__name__)

    def course(self, guide: Guide) -> None:
        """Add an overview, themes and links between lessons to a guide built by the rules."""
        provider_class = plugins.load("providers").get(self.settings["provider"])
        reason = f"The AI service {self.settings['provider']} is not installed."
        if provider_class is not None:
            provider = self._provider()
            ready, reason = provider.check()
            if ready:
                try:
                    _write_course(provider, guide)
                    guide.engine = f"ai:{self.settings['model']}"
                    return
                except ProviderError as error:
                    reason = str(error)
                except (ValueError, KeyError, TypeError, AttributeError) as error:
                    log.warning("the course summary was unusable: %s", type(error).__name__)
                    reason = "Its answer could not be read."
        guide.warnings.insert(0, f"The AI model was not used, so this guide was written without AI. {reason}")


_UNFINISHED = re.compile(r",|\b(?:while|and|but|because|which|that|or)$", re.I)  # more than one statement


_ABOUT_THE_LESSON = re.compile(r"^what (?:does|is|will|did) (?:this|the) (?:lesson|video|course|lecture)\b", re.I)


_REPORTED = re.compile(
    r"^(?:the (?:instructor|speaker|presenter|teacher|lesson|video)|this (?:lesson|video)) "
    r"(?:shows|explains|says|states|mentions|notes|demonstrates|gives|describes)(?: that| us)? ",
    re.I,
)


# Says what the lesson is about, which is not something to learn.
_ANNOUNCES = re.compile(r"(?:this|the) (?:lesson|video|part)\b|how (?:to|attackers|you|we)\b", re.I)


def _plain(text: str) -> str:
    """The fact itself, without "The instructor shows"."""
    text = text.strip()
    fact = _REPORTED.sub("", text)
    return text if fact == text else fact[:1].upper() + fact[1:]


# "This was the biggest reason" and "Let's look at it" need the sentence before them.
_LEANS = re.compile(
    r"(?:(?:This|That|These|Those) (?:is|are|was|were|will|would|can|does|do|has|have|means|makes|gives|allows)\b"
    r"|(?:It|They|He|She|We|I)(?=['’ ])|(?:This|That)(?:['’]s| (?:is|does|was)n['’]t)|Let['’]?s |(?:So|And|But),? )"
)


def _stands_alone(text: str) -> bool:
    """Whether a reader who has not seen the video can understand this."""
    return not _LEANS.match(text)


def _quoted(text: str, source: Source) -> bool:
    """Whether this is a long piece of the transcript, word for word."""
    said = " ".join(re.findall(r"\w+", " ".join(s.text for s in source.sentences).lower()))
    own = re.findall(r"\w+", text.lower())
    return len(own) > MAX_QUOTED and f" {' '.join(own)} " in f" {said} "


def _overlooked(rules: Note, start: float, end: float, points: list[Item]) -> list[Item]:
    """The outline of each slide that the model's points do not cover, with what the instructor said about its lines."""
    slides: dict[float | None, list[Item]] = {}
    for topic in rules.topics:
        last = None
        for point in topic.points:
            if point.origin == "screen":
                last = slides.setdefault(point.t, [])
            elif not point.level:
                last = None
            if last is not None:
                last.append(point)
    out = []
    for t, slide in slides.items():
        shown = [p for p in slide if p.origin == "screen"]
        covered = sum(any(similarity(p.text, x.text) > 0.5 for x in points) for p in shown)
        if start <= (t or 0) < end and covered < 0.7 * len(shown):
            out += slide
    return out


def _adds(more: str, text: str) -> bool:
    """Whether a reason says something that its point does not."""
    words, known = set(content_stems(more)), set(content_stems(text))
    return len(words - known) > 1 and len(words & known) < 0.7 * len(words) and len(more.split()) <= 22


def _right_names(note: Note, source: Source) -> None:
    items = [*note.overview, *note.examples, *note.takeaways, *(c.definition for c in note.concepts)]
    for topic in note.topics:
        topic.title = source.right_names(topic.title)
        items += [*topic.points, *([topic.summary] if topic.summary else [])]
    for item in items:
        if item.origin in ("ai", "extra"):
            item.text = source.right_names(item.text)
    for q in note.questions:
        q.question, q.answer = source.right_names(q.question), source.right_names(q.answer)


def _question(entry: dict[str, Any]) -> tuple[str, str]:
    """A question and its answer. Small models swap the two, or answer with the question itself."""
    question, reply = str(entry["question"]).strip(), str(entry["answer"]).strip()
    if reply.endswith("?") and not question.endswith("?"):
        question, reply = reply, question
    useless = reply.endswith("?") or term_key(question) == term_key(reply) or _ABOUT_THE_LESSON.match(question)
    return ("", "") if useless else (question, reply)


def _read_picture(answer: dict[str, Any], visual: Visual, frame: Frame) -> None:
    """Keep the description, and only those arrows whose two ends are written in the picture."""
    visual.description = " ".join(str(answer["description"]).split())[:700]
    if visual.kind not in ("diagram", "slide", "picture") or answer["shows"] != "diagram":
        return
    written = [(term_key(x.text), x.text.strip()) for x in frame.lines if x.conf > 0.5 and term_key(x.text)]

    def label(name: str) -> str:
        key = term_key(name)
        return next((text for k, text in written if k == key), "") or next(
            (text for k, text in written if key and (mentions(key, k) or mentions(k, key))), ""
        )

    links = []
    for entry in answer["arrows"]:
        a, b = label(str(entry["from"])), label(str(entry["to"]))
        words = str(entry["label"]).strip()[:40]
        link = [a, words if re.search(r"\w", words) else "", b]  # small models draw an arrow as its label
        if label(link[1]):
            continue  # it named a third box, so what it calls an arrow is not one
        if a and b and a != b and not any(a == x and b == y for x, _, y in links):
            links.append(link)
    visual.links = links
    if links:
        visual.kind = "diagram"


def _write_course(provider: Any, guide: Guide) -> None:
    room = MAX_COURSE_TEXT // max(1, len(guide.lessons))
    listed, statements = [], []
    for n, lesson in enumerate(guide.lessons, 1):
        concepts = [c for c in guide.concepts if lesson.id in {c.place.lesson, *(p.lesson for p in c.also)}]
        summary = [guide.summaries[lesson.id].text] if lesson.id in guide.summaries else []
        lines = (
            summary
            + [f"{c.term}: {c.definition.text}" for c in concepts]
            + [i.text for i in guide.takeaways.get(lesson.id, [])]
        )
        text = f"[{n}] {lesson.title}\n"
        for line in lines:
            if len(text) + len(line) > room:
                break
            text += f"- {line}\n"
        listed.append(text)
        statements += [Sentence(line, n, n) for line in [lesson.title, *lines]]
    terms = [c.term for c in guide.concepts][:MAX_COURSE_TERMS]
    answer = provider.ask(
        prompts.FINAL_SYSTEM, prompts.course_prompt(guide.course, listed), prompts.course_schema(terms)
    )
    source = Source(statements)
    ids = {n: lesson.id for n, lesson in enumerate(guide.lessons, 1)}

    def labelled(text: str) -> Item:
        return Item(text, None, "ai" if source.supports(text, 0.5) else "extra")

    overview = [
        labelled(t)
        for k in ("what_it_teaches", "how_it_builds_up")
        if (t := source.without_mix_ups(re.sub(r"\[(\d+)\]", r"\1", str(answer[k])).strip()))
    ]
    themes = []
    for entry in answer["themes"]:
        lessons = sorted({ids[n] for n in entry["lessons"] if n in ids}, key=list(ids.values()).index)
        title, text = str(entry["title"]).strip(), source.without_mix_ups(str(entry["explanation"]).strip())
        bag = set(content_stems(text))
        repeats = any(len(bag & set(content_stems(i.text))) > 0.8 * len(bag) for i in overview)
        if len(lessons) > 1 and title and text and not repeats:
            themes.append(Theme(title, labelled(text), lessons))
    asked = {term_key(q.question) for found in guide.questions.values() for q in found}
    questions = []
    for entry in answer["questions"]:
        question, reply = _question(entry)
        place = source.locate(reply)
        if question and term_key(question) not in asked and place is not None and source.supports(reply, 0.5):
            questions.append((Question(question, reply, None, "ai"), ids[int(place)]))
    relations = _read_relations(answer.get("relations", []), source)
    # Nothing is stored until the whole answer was readable.
    guide.overview, guide.themes, guide.linked_questions, guide.relations = overview, themes, questions, relations


def _read_relations(entries: list[dict[str, Any]], source: Source) -> list[Relation]:
    out = []
    seen: set[frozenset[str]] = set()
    for entry in entries:
        a, relation, b = (str(entry[k]).strip() for k in ("from", "relation", "to"))
        pair = frozenset((a, b))
        if len(pair) < 2 or pair in seen or not relation or len(relation.split()) > 12 or _UNFINISHED.search(relation):
            continue
        wanted = set(content_stems(a)), set(content_stems(b))
        said = set(content_stems(relation))
        if re.search(r"\b[A-Z]", relation):
            continue  # it is about a third thing, such as "exposes applications via an Elastic Load Balancer"
        # One sentence must name both things and share a word with the claim, or it is a guess.
        if any(all(w <= bag for w in wanted) and said & bag for bag in source.bags):
            seen.add(pair)
            out.append(Relation(a, relation, b, "ai"))
    return out


def _read_comparison(answer: dict[str, Any], things: list[str], note: Note, source: Source) -> Comparison | None:
    """Keep the cells that the lesson backs, and the rows that still say something."""
    meaning = {term_key(c.term): c.definition.text for c in note.concepts}
    rows: list[list[str]] = []
    for entry in answer["rows"]:
        aspect = str(entry["aspect"]).strip().rstrip(":")
        if not aspect or len(aspect.split()) > 6:
            continue
        cells = []
        for n, thing in enumerate(things):
            text = str(entry[f"column_{n + 1}"]).strip().rstrip(".")
            others = [x for x in things if x != thing]
            backed = len(text.split()) <= 14 and source.says_about(
                text, thing, others, meaning.get(term_key(thing), "")
            )
            cells.append(source.right_names(text) if backed else "")
        told = [term_key(c) for c in cells if c]
        if len(told) > 1 and len(set(told)) > 1 and not any(set(cells) == set(r[1:]) for r in rows):
            rows.append([aspect[:1].upper() + aspect[1:], *cells])
    filled = all(any(row[n + 1] for row in rows) for n in range(len(things)))
    # One row says no more than the definitions do.
    return Comparison([t[:1].upper() + t[1:] for t in things], rows) if len(rows) > 1 and filled else None


_PAID = re.compile(r"\b(?:AWS|Amazon|Azure|Google Cloud|GCP|EKS|AKS|GKE|EC2|cloud account)\b")
_IN_CODE = re.compile(r"`([^`]+)`")


def _written(note: Note) -> list[str]:
    """What a model gets to read of a note when it makes something to practise with."""
    out = [i.text for i in note.overview]
    for topic in note.topics:
        out += [f"## {topic.title}", *(f"- {p.text}" for p in topic.points)]
    return out + [f"- {c.term}: {c.definition.text}" for c in note.concepts]


def _not_shown(made: Practice, data: LessonData, note: Note) -> list[str]:
    """The commands of a task that the lesson never showed or said. A model can get those wrong."""
    return _made_up(" ".join([*made.steps, made.check, made.clean_up]), data, note)


def _made_up(text: str, data: LessonData, note: Note) -> list[str]:
    seen = [c.text for c in data.cues] + [f.text for f in data.frames] + [c.code for c in note.commands + note.snippets]
    flat = re.sub(r"\s+", " ", " ".join(seen)).lower()
    used = _IN_CODE.findall(text)
    return [f"`{x}`" for x in dict.fromkeys(used) if " " in x and re.sub(r"\s+", " ", x).lower().strip() not in flat]


def _heading(sentences: list[Sentence], page: list[Block], a: int, b: int) -> str:
    """The page's own name for this part, when it has one or two."""
    names = [title for first, _, title, _ in spans(sentences, page) if a <= first < b]
    if names and names[0] == task_at(page, sentences[a].start):
        return names[0]  # the words below the name of a task, with the small parts that follow
    inside = any(first < a < stop for first, stop, *_ in spans(sentences, page))
    return "" if inside or not all(names) or len(names) > 2 else " and ".join(names)


def split_parts(sentences: list[Sentence], frames: list[Frame], page: list[Block] = ()) -> list[tuple[int, int]]:
    """Topics, with small neighbours joined and long ones cut, so each fits a small model's attention."""

    def size(a: int, b: int) -> int:
        return sum(len(s.text.split()) for s in sentences[a:b])

    out: list[tuple[int, int]] = []
    # The parts of a page are short, and its headings are worth keeping.
    least = PAGE_WORDS if page else MIN_WORDS
    whole = [(a, b) for a, b, *_ in spans(sentences, page)] or split_topics(sentences, [] if page else frames)
    for a, b in whole:
        same = out and task_at(page, sentences[out[-1][0]].start) == task_at(page, sentences[a].start)
        if same and (size(*out[-1]) < least or size(a, b) < least / 3) and size(out[-1][0], b) <= MAX_WORDS:
            out[-1] = (out[-1][0], b)
        else:
            out.append((a, b))
    cut: list[tuple[int, int]] = []
    for a, b in out:
        while size(a, b) > MAX_WORDS:
            stop = a + 1
            while size(a, stop) < MAX_WORDS * 0.8:
                stop += 1
            cut.append((a, stop))
            a = stop
        if a < b:
            cut.append((a, b))
    return cut


def _read_part(
    answer: dict[str, Any],
    part: list[Sentence],
    frames: list[Frame],
    commands: list[Code],
    note: Note,
    earlier: list[str],
    taught: list[str],
) -> tuple[Topic, int]:
    source = Source(part, "\n".join(f.text for f in frames), earlier)
    dropped = 0
    reasons: dict[str, Item] = {}

    def grounded(entries: list[dict[str, Any]]) -> list[Item]:
        nonlocal dropped
        items = []
        for entry in entries:
            text = _plain(str(entry["text"]))
            t = source.locate(text, entry.get("lines"))
            if is_chatter(text) or source.from_elsewhere(text) or _ANNOUNCES.match(text):
                continue
            if t is None or not source.supports(text):
                dropped += 1
                continue
            items.append(Item(text, t, "ai"))
            more = _plain(str(entry.get("why_or_how") or ""))
            if more and _adds(more, text) and not source.from_elsewhere(more):
                reasons[text] = Item(more, None, "ai" if source.supports(more) else "extra", 1)
        return distinct(items)

    title = str(answer["title"]).strip().rstrip(".") or f"Part from {stamp(part[0].start)}"
    summary = source.without_mix_ups(str(answer["summary"]).strip())
    topic = Topic(title, part[0].start, part[-1].end)
    if summary:
        topic.summary = Item(summary, None, "ai" if source.supports(summary, 0.5) else "extra")
    points, examples = grounded(answer["points"]), grounded(answer["examples"])
    # A model that finds no example may hand back the whole lesson instead.
    examples = [e for e in examples if len(e.text.split()) <= MAX_EXAMPLE_WORDS]
    concepts = []
    others = [str(e["term"]).strip() for e in answer["concepts"]] + [c.term for c in note.concepts] + taught
    for entry in answer["concepts"]:
        term, text = str(entry["term"]).strip(), str(entry["definition"]).strip()
        if not term or not text or not source.supports(term, 0.5):
            dropped += 1
            continue
        if source.from_elsewhere(f"{term} {text}"):
            continue  # the note links to the lesson that explained it
        if re.match(r"(?:check|verify|avoid|always|never)\b", term, re.I):
            continue  # advice, which belongs to the points
        if _about_another(term, text, others):
            dropped += 1  # such as "WAF: IAM controls access in the cloud"
            continue
        t = source.locate(f"{term} {text}", entry.get("lines"))
        origin = "ai" if t is not None and source.supports(text, 0.5) else "extra"
        concepts.append(Concept(term, Item(text, t, origin), str(entry.get("in_simpler_words", "")).strip()))
    # Nothing is stored until the whole answer was readable.
    for entry in answer.get("commands", []):
        if 0 < int(entry["number"]) <= len(commands):
            commands[int(entry["number"]) - 1].explanation = str(entry["what_it_does"]).strip()
    topic.points = [x for p in points for x in (p, reasons.get(p.text)) if x]
    note.examples += examples
    note.concepts += concepts
    return topic, dropped


def _rules_topic(rules: Note, start: float, end: float, part: list[Sentence]) -> Topic:
    inside = [t for t in rules.topics if start <= t.start < end]
    title = inside[0].title if inside else f"Part from {stamp(start)}"
    return Topic(title, part[0].start, part[-1].end, None, [p for t in inside for p in t.points])


# "A WAF is a firewall that…", said as a definition.
_DEFINES = re.compile(r"\b(?:is|are) (?:an?|the|when|where|how)\b|\bmeans\b|\bstands for\b|\brefers to\b", re.I)


def _about_another(term: str, definition: str, others: list[str]) -> bool:
    """Whether a definition starts with some other term and never mentions its own."""
    if set(content_stems(term)) & set(content_stems(definition)):
        return False
    start = re.sub(r"^(?:an?|the) ", "", definition, flags=re.I).lower()
    return any(o and o.lower() != term.lower() and re.match(re.escape(o.lower()) + r"\b", start) for o in others)


def _merge_concepts(concepts: list[Concept]) -> list[Concept]:
    out: dict[frozenset[str], Concept] = {}
    for concept in concepts:
        key = frozenset(content_stems(concept.term)) or frozenset([concept.term.lower()])
        out.setdefault(key, concept)
    return list(out.values())


def _course_so_far(data: LessonData) -> str:
    recent = [f"{m['title']}: {m['summary']}" for m in data.course_context[-3:] if m.get("summary")]
    return " ".join(recent)[:1200]


def _fall_back(rules: Note, reason: str) -> Note:
    rules.warnings.insert(0, f"The AI model was not used, so this note was written without AI. {reason}")
    return rules
