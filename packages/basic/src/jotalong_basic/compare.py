"""Find things that a lesson treats as alternatives, so that a note can put them next to each other."""

from __future__ import annotations

import re
from collections.abc import Iterable

from jotalong_core.course import mentions, term_key
from jotalong_core.models import Comparison, Concept

MAX_THINGS = 4
MAX_TABLES = 2
_AGAINST = r"(?:versus|vs|v s|compared (?:to|with)|rather than|instead of|unlike|or|and|differ from|different from)"
_DIFFERENCE = r"(?:differences?|distinction|choos\w+|compar\w+|choice) (?:\w+ ){0,3}?between"
_LISTED = re.compile(r"\b(?:types|kinds|options|modes|ways|forms) (?:of|to|for) ", re.I)
# Two terms that end in one of these have little in common, such as "security group" and "node group".
_WIDE = frozenset("group name file system server tool service node page controller manager type part thing".split())


def _contrasted(a: str, b: str, text: str) -> bool:
    """Whether a sentence weighs two terms against each other. All three are keys, see term_key."""
    pair = rf"(?:{re.escape(a)} {{0}} (?:an? |the )?{re.escape(b)}|{re.escape(b)} {{0}} (?:an? |the )?{re.escape(a)})"
    close = r"(?:versus|vs|v s|compared to|compared with|rather than|instead of)"
    return bool(
        re.search(rf"\b{pair.replace('{0}', close)}\b", text)
        or re.search(rf"\b{_DIFFERENCE} (?:an? |the )?{pair.replace('{0}', _AGAINST)}\b", text)
    )


def find_comparisons(title: str, sentences: Iterable[str], concepts: list[Concept]) -> list[Comparison]:
    """Groups of two to four concepts: those that a sentence contrasts, and those that are kinds of one thing."""
    named = {k: c.term for c in concepts if (k := term_key(c.term)) and len(c.definition.text.split()) > 3}
    sentences = list(sentences)
    texts = [term_key(t) for t in (title, *sentences)]
    texts = [t for t in texts if sum(mentions(k, t) for k in named) > 1]
    groups: list[list[str]] = []
    keys = list(named)
    for i, a in enumerate(keys):
        for b in keys[i + 1 :]:
            if mentions(a, b) or mentions(b, a) or not any(_contrasted(a, b, t) for t in texts):
                continue
            home = next((g for g in groups if a in g or b in g), None)
            if home is None:
                groups.append([a, b])
            else:
                home += [k for k in (a, b) if k not in home]
    for text in (title, *sentences):
        # "There are three types of service: ClusterIP, NodePort and LoadBalancer."
        if listed := _LISTED.search(text):
            rest = term_key(text[listed.end() :])
            group = [k for k in keys if mentions(k, rest) and not rest.startswith(k)]
            if len(group) > 1 and not any(k in g for g in groups for k in group):
                groups.append(group)
    kinds: dict[str, list[str]] = {}
    for key in keys:
        first, _, last = key.rpartition(" ")
        if first and last not in _WIDE and not any(key in g for g in groups):
            kinds.setdefault(last, []).append(key)
    groups += [g for g in kinds.values() if len(g) > 1]
    about = [term_key(title), *(term_key(s) for s in sentences)]
    # What the lesson is named after comes first, then what it talks about most.
    groups.sort(key=lambda g: [-sum(mentions(k, t) for k in g for t in part) for part in (about[:1], about)])
    return [Comparison([named[k] for k in sorted(g, key=keys.index)]) for g in groups if len(g) <= MAX_THINGS][
        :MAX_TABLES
    ]
