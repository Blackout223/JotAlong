"""Small text tools: word stems, key phrases, sentence cleaning. No dependencies, no models."""

from __future__ import annotations

import math
import re
from collections import Counter
from functools import cache

from jotalong_core.timeline import Sentence

from .vocabulary import CASED_TOOLS, COMMANDS, STOPWORDS, TOOLS

_WORD = re.compile(r"[A-Za-z][\w'’+#-]*(?:\.[A-Za-z]\w*)*|\d+(?:\.\d+)?")


def words(text: str) -> list[str]:
    return [w.replace("’", "'") for w in _WORD.findall(text)]


@cache
def stem(word: str) -> str:
    """Light suffix stripping, enough to match "policies" with "policy"."""
    w = word.lower().removesuffix("'s")
    for suffix, new, keep in (("ies", "y", 3), ("sses", "ss", 2), ("ing", "", 4), ("ed", "", 4), ("es", "e", 3)):
        if w.endswith(suffix) and len(w) - len(suffix) >= keep:
            w = w[: -len(suffix)] + new
            break
    else:
        if w.endswith("s") and not w.endswith(("ss", "us", "is")) and len(w) > 3:
            w = w[:-1]
    if len(w) > 4 and w[-1] == w[-2] and w[-1] not in "lsz":
        w = w[:-1]
    return w.rstrip("e") if len(w) > 4 else w


def content_stems(text: str) -> list[str]:
    return [stem(w) for w in words(text) if w.lower() not in STOPWORDS and (len(w) > 2 or w.isupper())]


_LEAD = re.compile(
    r"^(?:(?:hi|hey|hello|so|okay|ok|now|alright|all right|well|and|but|um+|uh+|yeah|yes|right|then|also|basically"
    r"|actually|again|you know|i mean|you see|as you can see|like i said|as i said|of course|guys)\b[\s,]*)+",
    re.I,
)
_FILLER = re.compile(
    r",?\s*\b(?:um+|uh+|you know|i mean|kind of|sort of|basically|literally|or whatever)\b,?(?=\s|[.?!]|$)", re.I
)


# "..., okay." and "..., right?" at the end only ask for agreement. "On the right" does not.
_TAIL = re.compile(
    r"(?:,| (?=okay|ok|yeah|cool|alright))\s*(?:okay|ok|yeah|cool|alright|all right|right|you know)(?=[.?!]?$)", re.I
)
_DETOUR = re.compile(r"\b(?:just )?go(?:ing)? ahead and (?:just |actually )?|\bactually (?=\w)", re.I)
_RESTART = re.compile(r"\b([a-z']+ [a-z']+)(?: \1\b)+", re.I)  # "we have we have"


def clean_sentence(text: str) -> str:
    """Remove spoken filler. Never changes any other word."""
    text = _LEAD.sub("", _TAIL.sub("", _FILLER.sub("", text))).strip(" ,")
    text = _RESTART.sub(r"\1", _DETOUR.sub("", text))
    text = re.sub(r"\b(\w+)( \1\b)+", lambda m: m.group(0) if m.group(1).isdigit() else m.group(1), text)
    text = re.sub(r"\s+([,.?!])", r"\1", re.sub(r"\s+", " ", text))
    first = text.split(" ", 1)[0]
    if first in COMMANDS or not first[:1].islower() or re.search(r"[.\d/_]\w|[A-Z]", first):
        return text  # a program or a name such as maxUnavailable keeps its spelling
    return text[0].upper() + text[1:]


_DETERMINERS = {"a", "an", "the", "this", "that", "these", "those", "our", "your", "its", "their", "my", "one"}


def key_phrases(sentences: list[Sentence], limit: int = 12) -> list[str]:
    """Phrases of one to three words that the lesson keeps coming back to, best first."""
    counts: Counter[tuple[str, ...]] = Counter()
    shown: dict[tuple[str, ...], Counter[str]] = {}
    spread: dict[tuple[str, ...], set[int]] = {}
    verbs: Counter[tuple[str, ...]] = Counter()
    for n, sentence in enumerate(sentences):
        run: list[str] = []
        for token in [*re.findall(r"[A-Za-z][\w'’+#./-]*|[^\sA-Za-z]", sentence.text), "."]:
            token = token.rstrip("./'’-")
            good = len(token) > 1 and token[0].isalpha() and token.lower().replace("’", "'") not in STOPWORDS
            if good and not token.lower().endswith(("ly", "n't")):
                run.append(token)
                continue
            if run and token.lower() in _DETERMINERS and run[-1].islower():
                verbs[(stem(run[-1]),)] += 1  # "keeps the", "reaches our"
            for size in (1, 2, 3):
                for i in range(len(run) - size + 1):
                    part = run[i : i + size]
                    key = tuple(stem(w) for w in part)
                    if len(set(key)) == size:
                        counts[key] += 1
                        shown.setdefault(key, Counter())[" ".join(part)] += 1
                        spread.setdefault(key, set()).add(n)
            run = []

    def score(key: tuple[str, ...]) -> float:
        text = shown[key].most_common(1)[0][0]
        name = 1.5 if any(c.isupper() for c in text[1:]) or text.lower() in _tool_index() else 1.0
        verb = 0.5 if len(key) == 1 and re.search(r"(?:ing|ed)$", text) else 1.0
        return len(spread[key]) * (1 + 0.6 * (len(key) - 1)) * name * verb

    usable = (k for k in counts if len(spread[k]) >= 2 and verbs[k] * 2 < counts[k])
    ranked = sorted(usable, key=lambda k: (-score(k), k))
    chosen: list[tuple[str, ...]] = []
    for key in ranked:
        inside = [c for c in chosen if set(key) <= set(c)]
        if any(counts[key] <= counts[c] * 2 for c in inside):
            continue  # "security" adds nothing next to "security group"
        chosen.append(key)
        if len(chosen) == limit:
            break
    return [shown[k].most_common(1)[0][0] for k in chosen]


@cache
def _tool_index() -> dict[str, str]:
    index = {}
    for entry in TOOLS.replace("\n", "").split(";"):
        names = [n.strip() for n in entry.split("|") if n.strip()]
        for name in names:
            index[name.lower()] = names[0]
    return index


@cache
def _tool_patterns() -> tuple[re.Pattern[str], re.Pattern[str]]:
    names = sorted(_tool_index(), key=len, reverse=True)
    edge = r"(?<![\w.-])(?:{})(?![\w+#-])"
    return (
        re.compile(edge.format("|".join(map(re.escape, names))), re.I),
        # Not at the start of a sentence, where every word is capitalised.
        re.compile(r"(?<=[a-z,] )(?:{})\b".format("|".join(CASED_TOOLS.split(";")))),
    )


_URL = re.compile(r"\bhttps?:/?/?\S+", re.I)


def find_tools(text: str) -> list[str]:
    """Known products and technologies, most mentioned first."""
    loose, cased = _tool_patterns()
    text = _URL.sub(" ", text)  # "https://" does not mean that the lesson is about HTTPS
    index = _tool_index()
    found = Counter(index[m.group(0).lower()] for m in loose.finditer(text))
    found.update(m.group(0) for m in cased.finditer(text))
    return [name for name, _ in found.most_common()]


def similarity(a: str, b: str) -> float:
    """Overlap of meaningful words, 0 to 1."""
    x, y = set(content_stems(a)), set(content_stems(b))
    return len(x & y) / math.sqrt(len(x) * len(y)) if x and y else 0.0


def central(sentences: list[Sentence]) -> list[float]:
    """How much each sentence shares with the rest of its lesson (TextRank), scaled to 0..1."""
    bags = [Counter(content_stems(s.text)) for s in sentences]
    n = len(bags)
    seen = Counter(w for b in bags for w in b)
    idf = {w: math.log(1 + n / c) for w, c in seen.items()}
    norm = [math.sqrt(sum((c * idf[w]) ** 2 for w, c in b.items())) or 1 for b in bags]
    holders: dict[str, list[int]] = {}
    for i, bag in enumerate(bags):
        for w in bag:
            holders.setdefault(w, []).append(i)
    links: list[Counter[int]] = [Counter() for _ in range(n)]
    for w, where in holders.items():
        if len(where) > 200:
            continue  # a word used everywhere says nothing, and would make this quadratic
        for i in where:
            for j in where:
                if i != j:
                    links[i][j] += bags[i][w] * bags[j][w] * idf[w] ** 2 / (norm[i] * norm[j])
    totals = [sum(x.values()) or 1 for x in links]
    rank = [1.0] * n
    for _ in range(20):
        rank = [0.15 + 0.85 * sum(rank[j] * v / totals[j] for j, v in links[i].items()) for i in range(n)]
    high = max(rank, default=1) or 1
    return [r / high for r in rank]
