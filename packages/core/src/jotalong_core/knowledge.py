"""One glossary over all courses, and how its terms hang together.

Everything here is copied or compared by rules, so it needs no AI and invents nothing. Two terms are connected when the
explanation of one names the other, when a lesson compares them, or when a model said so in a note, which is labelled.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from itertools import combinations
from typing import Any

from .course import mentions, term_key
from .models import Item, Lesson, Note
from .render import address

MAX_STATEMENTS = 12  # for each term, over all lessons
MAX_COMMANDS = 6
MIN_USES = 2  # of a name that is never explained, before it is worth telling

_NUMBER = r"\d+(?:[.,]\d+)*"
_COUNTED = re.compile(rf"(?<![\w.])({_NUMBER})\s*(%|[a-z]+)", re.I)  # 5 minutes, 100 %
_NAMED = re.compile(rf"\b(port|layer|version|step|level|type|class|phase|tier|rfc)s?\s+(?:is\s+)?({_NUMBER})", re.I)
_NOT = re.compile(r"\b(?:not|never|no|cannot|without|neither|nor|\w+n['’]t)\b", re.I)
_SMALL = frozenset(
    "a an and are as at be been but by can do doe for from has have if in into is it its may more of on one only or"
    " other so some such than that the their them then these they this to use used using was way we were when which"
    " who will with you your also each every any all very just most not never no cannot".split()
)
_NUMBER_WORDS = {w: str(n) for n, w in enumerate("one two three four five six seven eight nine ten".split(), 1)}
_OPPOSITES = (
    "stateful stateless",
    "synchronous asynchronous",
    "symmetric asymmetric",
    "encrypted unencrypted",
    "mutable immutable",
    "public private",
    "inbound outbound",
    "allow deny",
    "allowed blocked",
    "always never",
    "required optional",
    "persistent ephemeral",
    "permanent temporary",
    "enabled disabled",
    "faster slower",
    "secure insecure",
    "reliable unreliable",
    "authentication authorization",
    "authorize authenticate",
    "physical logical",
    "first last",
    "before after",
    "tcp udp",
)
_PAIRS = [tuple(x.split()) for x in _OPPOSITES]
_NAMES = re.compile(r"\b(?:[A-Z][A-Z0-9]{1,5}s?|[A-Z][a-z]+[A-Z][A-Za-z]+)\b")
_NOT_NAMES = frozenset("OK AI US UK EU TV PC ID IT AM PM FAQ PDF CEO DIY TODO NOT AND OR ALL NO YES ON OFF".split())


@dataclass
class _Term:
    term: str
    explained: list[dict[str, Any]] = field(default_factory=list)
    statements: list[dict[str, Any]] = field(default_factory=list)  # also what other parts of notes say about it
    uses: list[str] = field(default_factory=list)
    used_by: list[str] = field(default_factory=list)
    related: list[str] = field(default_factory=list)
    relations: list[dict[str, str]] = field(default_factory=list)
    commands: list[dict[str, Any]] = field(default_factory=list)


def place(lesson: Lesson, t: float | None) -> dict[str, Any]:
    t = None if lesson.reading else t
    link = address(lesson.time_link).replace("{t}", str(int(t))) if lesson.time_link and t is not None else ""
    return {
        "lesson": lesson.id,
        "title": lesson.title,
        "course": lesson.course,
        "teacher": lesson.teacher,
        "t": t,
        "link": link,
    }


def build_knowledge(notes: Iterable[tuple[Lesson, Note]]) -> dict[str, Any]:
    notes = _as_watched(notes)
    terms: dict[str, _Term] = {}
    for lesson, note in notes:
        for c in note.concepts:
            if key := term_key(c.term):
                entry = terms.setdefault(key, _Term(c.term))
                told = {"text": c.definition.text, "origin": c.definition.origin, **place(lesson, c.definition.t)}
                said = (_plain(told["text"]), _who(told))
                if all((_plain(x["text"]), _who(x)) != said for x in entry.explained):
                    entry.explained.append(told)
                    entry.statements.append(told)
    meant = _Mentions(terms)
    for lesson, note in notes:
        for item in _points(note):
            if (key := _subject(item, meant.index)) and len(terms[key].statements) < MAX_STATEMENTS:
                said = {"text": item.text, "origin": item.origin, **place(lesson, item.t)}
                if all(_plain(said["text"]) != _plain(x["text"]) for x in terms[key].statements):
                    terms[key].statements.append(said)
        _connect(terms, note)
        for c in note.commands:
            for key in meant.within_code(f"{c.code} {c.said} {c.explanation}", place(lesson, c.t)):
                known = terms[key].commands
                if len(known) < MAX_COMMANDS and all(x["code"] != c.code for x in known):
                    known.append({"code": c.code, **place(lesson, c.t)})
    _foundations(terms, meant)
    return {
        "terms": {
            key: {
                "term": e.term,
                "explained": e.explained,
                "uses": e.uses,
                "used_by": e.used_by,
                "related": [k for k in e.related if k not in e.uses and k not in e.used_by],
                "relations": e.relations,
                "commands": e.commands,
                "path": path(terms, key),
                "disagree": disagreements(key, e.statements),
            }
            for key, e in sorted(terms.items(), key=lambda x: x[1].term.lower())
        },
        "unexplained": _unexplained(notes, terms),
    }


def _as_watched(notes: Iterable[tuple[Lesson, Note]]) -> list[tuple[Lesson, Note]]:
    """The course that was begun first comes first. Inside a course, its own order stays."""
    notes = list(notes)
    begun: dict[str, int] = {}
    for lesson, _ in notes:
        about = lesson.course or f"#{lesson.id}"
        begun[about] = min(lesson.id, begun.get(about, lesson.id))
    return sorted(notes, key=lambda x: begun[x[0].course or f"#{x[0].id}"])


def _plain(text: str) -> str:
    return term_key(text)


def _who(told: dict[str, Any]) -> str:
    return told["teacher"] or told["course"] or told["title"]


def _points(note: Note) -> Iterator[Item]:
    for topic in note.topics:
        yield from topic.points
    yield from note.takeaways


class _Index:
    """Finds the terms that a text names, without trying every term on every text."""

    def __init__(self, terms: Iterable[str]) -> None:
        self.by_first: dict[str, list[list[str]]] = {}
        for key in terms:
            words = key.split()
            self.by_first.setdefault(words[0], []).append(words)
        for group in self.by_first.values():
            group.sort(key=len, reverse=True)

    def at(self, words: list[str], n: int) -> str:
        """The longest term that begins at this word."""
        return next((" ".join(k) for k in self.by_first.get(words[n], ()) if words[n : n + len(k)] == k), "")

    def within(self, text_key: str) -> list[str]:
        words, n, out = text_key.split(), 0, []
        while n < len(words):
            if found := self.at(words, n):
                out.append(found)
                n += len(found.split())
            else:
                n += 1
        return list(dict.fromkeys(out))


def _subject(item: Item, index: _Index) -> str:
    """The term that a point is about, when it begins with one."""
    words = term_key(item.term or item.text).split()
    if words and words[0] in ("a", "an", "the"):
        words = words[1:]
    return index.at(words, 0) if words else ""


def _connect(terms: dict[str, _Term], note: Note) -> None:
    for table in note.comparisons:
        keys = [k for k in dict.fromkeys(term_key(t) for t in table.things) if k in terms]
        for a, b in combinations(keys, 2):
            for x, y in ((a, b), (b, a)):
                _add(terms[x].related, y)
    for r in note.relations:
        a, b = term_key(r.a), term_key(r.b)
        if a in terms and b in terms and a != b and r.origin in ("ai", "extra"):
            link = {"from": a, "relation": r.relation, "to": b}
            for x in (a, b):
                if link not in terms[x].relations:
                    terms[x].relations.append(link)


def _add(known: list[str], key: str) -> None:
    if key not in known:
        known.append(key)


def _is_name(term: str, text: str) -> bool:
    """Written with a capital in the middle of a sentence, as in "A Service is"? Then a "service" is something else."""
    return term[:1].isupper() and bool(re.search(rf"[\w,;]\s+{re.escape(term)}", text))


class _Mentions:
    """Which terms a text really means.

    The same word can mean something else in another course. So a term that is written like a name has to be written
    that way, and one ordinary word never connects two courses.
    """

    def __init__(self, terms: dict[str, _Term]) -> None:
        self.terms, self.index = terms, _Index(terms)
        self.names = {key for key, e in terms.items() if _is_name(e.term, e.explained[0]["text"])}

    def within(self, text: str, where: dict[str, Any]) -> list[str]:
        return [k for k in self.index.within(term_key(text)) if self._meant(k, text, where)]

    def within_code(self, text: str, where: dict[str, Any]) -> list[str]:
        """Code has its own capitals, so only the course counts."""
        found = self.index.within(term_key(text))
        return [k for k in found if any(_together(x, where) for x in self.terms[k].explained)]

    def _meant(self, key: str, text: str, where: dict[str, Any]) -> bool:
        e = self.terms[key]
        written = bool(re.search(rf"\b{re.escape(e.term)}", text))
        if key in self.names and not written:
            return False
        if " " in key or any(_together(x, where) for x in e.explained):
            return True
        return written and (key in self.names or e.term[1:2].isupper())


def _together(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """In one lesson, or in one course."""
    return a["lesson"] == b["lesson"] or bool(a["course"]) and a["course"] == b["course"]


def _foundations(terms: dict[str, _Term], meant: _Mentions) -> None:
    """A term rests on those that its first explanation names, unless its course only explains them later.

    Those, and what other statements about it name, are related to it.
    """
    order = {key: n for n, key in enumerate(terms)}
    for key, e in terms.items():
        first = e.explained[0]
        for told in e.statements:
            if told["origin"] == "extra":  # a model wrote this from what it knows, not from the lesson
                continue
            for other in meant.within(told["text"], told):
                if other == key or mentions(key, other):
                    continue
                theirs = terms[other]
                later = order[other] > order[key] and theirs.explained[0]["lesson"] != first["lesson"]
                later = later and _together(theirs.explained[0], first)
                if told is not first or later or key in path(terms, other):
                    _add(e.related, other)
                    _add(theirs.related, key)
                else:
                    _add(e.uses, other)
                    _add(theirs.used_by, key)


def path(terms: dict[str, _Term], key: str) -> list[str]:
    """What to learn before a term, in an order where each step only needs the ones above it. The term is last."""
    done: list[str] = []
    seen: set[str] = set()
    waiting = [(key, False)]
    while waiting:
        now, ready = waiting.pop()
        if ready:
            done.append(now)
        elif now not in seen:
            seen.add(now)
            waiting.append((now, True))
            waiting += [(k, False) for k in reversed(terms[now].uses) if k not in seen]
    return done


def _content(text: str, leave: set[str]) -> set[str]:
    return {w for w in term_key(text).split() if w not in _SMALL and w not in leave and not w.isdigit() and len(w) > 1}


def _numbers(text: str) -> dict[str, dict[str, str]]:
    """What is counted in a text, with the words for it: {"day": {"30": "30 days"}, "port": {"22": "port 22"}}."""
    text = re.sub(r"\b(" + "|".join(_NUMBER_WORDS) + r")\b", lambda m: _NUMBER_WORDS[m[0].lower()], text, flags=re.I)
    out: dict[str, dict[str, str]] = {}
    found = [(n, w, f"{n} {w}") for n, w in _COUNTED.findall(text)]
    found += [(n, w, f"{w} {n}") for w, n in _NAMED.findall(text)]
    for number, what, said in found:
        name = term_key(what) or what
        if name not in _SMALL:
            out.setdefault(name, {})[number.replace(",", "")] = said
    return out


def disagreements(key: str, statements: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Pairs of statements from different lessons that say nearly the same, but not quite.

    A rule cannot tell which one is right, or whether both are, in their own situation. So this only points at the
    difference: another number of the same thing, a "not" in one of them, or two opposite words.
    """
    own = set(key.split())
    out = []
    for a, b in combinations([s for s in statements if s["origin"] != "extra"], 2):
        if a["lesson"] == b["lesson"]:
            continue
        if what := _differs(a["text"], b["text"], own):
            out.append({"what": what, "a": a, "b": b})
    return out[:4]


def _differs(a: str, b: str, own: set[str]) -> str:
    first, second = _content(a, own), _content(b, own)
    shared = first & second
    least = min(len(first), len(second))
    if not least:
        return ""
    for x, y in _PAIRS:
        for one, other in ((x, y), (y, x)):
            if one in first and one not in second and other in second and other not in first:
                rest = min(len(first - {one}), len(second - {other}))
                if len(shared) >= max(1, 0.4 * rest):
                    return f"“{one}” and “{other}”"
    mine, theirs = _numbers(a), _numbers(b)
    for name in mine.keys() & theirs.keys():
        if mine[name].keys().isdisjoint(theirs[name]) and len(shared - {name}) >= max(1, 0.4 * (least - 1)):
            return f"“{', '.join(mine[name].values())}” and “{', '.join(theirs[name].values())}”"
    if len(shared) >= max(2, 0.6 * least) and bool(_NOT.search(a)) != bool(_NOT.search(b)):
        return "one says “not”, the other does not"
    return ""


def _unexplained(notes: list[tuple[Lesson, Note]], terms: dict[str, _Term]) -> list[dict[str, Any]]:
    """Names that the lessons use again and again but never explain. Those are gaps worth filling."""
    initials = {"".join(w[0] for w in key.split()) for key in terms if " " in key}
    inside = {w for key in terms for w in key.split()}
    found: dict[str, dict[str, Any]] = {}
    begun: set[str] = set()  # "NodePort opens a port on every node" explains it well enough
    for lesson, note in notes:
        said = [c.definition for c in note.concepts] + list(_points(note))
        for item in said:
            if item.origin == "extra" or item.text.isupper():
                continue
            begun.add(re.sub(r"^an? ", "", term_key(item.term or item.text)).partition(" ")[0])
            for name in set(_NAMES.findall(item.text)):
                key = term_key(name)
                if name.rstrip("s") in _NOT_NAMES or not key or key in inside or key in initials or key in terms:
                    continue
                entry = found.setdefault(key, {"term": name, "uses": 0, "places": []})
                entry["uses"] += 1
                if all(p["lesson"] != lesson.id for p in entry["places"]):
                    entry["places"].append(place(lesson, item.t))
    often = [e for key, e in found.items() if e["uses"] >= MIN_USES and key not in begun]
    return sorted(often, key=lambda e: (-len(e["places"]), -e["uses"], e["term"]))[:20]
