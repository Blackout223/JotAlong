"""Read the points of a slide. An instructor's slides are already notes, so they lead the note."""

from __future__ import annotations

import re
import statistics
from collections.abc import Iterable
from dataclasses import dataclass, field

from jotalong_core.media import screen_title
from jotalong_core.models import Concept, Frame, Item, OcrLine
from jotalong_core.timeline import Sentence

from .text import content_stems, similarity, words
from .vocabulary import STOPWORDS

MAX_POINTS = 14

# "-Often" is a bullet. "-f" and "--force" are options, and "- name: web" is YAML, which is_code sorts out.
_BULLET = re.compile(r"^\s*(?:[\ue000-\uf8ff■▪□●•◦○‣⁃►▶➢➤✓✔*·»]\s*|[-–—]\s*(?=[A-Z0-9\"'“])|[-–—]\s+)(?=\S*\w)")
_DASH = re.compile(r"^\s*[-–—]")
_GLUED = re.compile(r"\b(the|an?|your|this)(?=[A-Z]{2,}\b)")  # "Check theURL": a gap that was not read
_SMALL_PRINT = re.compile(
    r"©|\(c\) ?\d{4}|copyright|all rights reserved|^\W*(?:https?:|www\.)|^\W*\d+\W*$"
    r"|^(?:lesson|module|chapter|part|section|unit|lecture|slide|page) \d+$",
    re.I,
)
# Words on buttons and in forms. Two of them make a web page or an app, not a slide.
_PAGE = re.compile(
    r"^\W*(?:log ?in|log ?out|sign ?(?:in|up|out)|webmail login|e-?mail(?: address)?|user ?name|password|remember me"
    r"|search|forgot (?:your )?password\??|home|menu|settings|inbox|spam|sent|drafts|trash|reply|forward|compose|cancel"
    r"|submit|see how|learn more|read more|get started|contact(?: us)?|about(?: us)?|products|pricing|support"
    r"|downloads?|subscribe|unsubscribe|accept(?: all)?|file|edit|view|help|tools|window)\W*$",
    re.I,
)
_GENERIC = frozenset(
    """overview summary agenda introduction intro conclusion recap example examples question questions objectives
objective topics topic contents goals demo lab review resources references notes tips steps welcome thanks""".split()
)
_ORDERS = frozenset(
    """add allow apply ask avoid be block build change check choose click configure create define delete deploy disable
do don't enable enter find follow get give go identify install keep learn limit look make monitor never open pick
protect read remember remove run scan select set start stop test try turn update use verify watch write""".split()
)
_EXPLAINED = re.compile(
    r"^(?P<term>[A-Z][\w-]*(?: [\w-]+){0,3}) ?\([\w /-]{2,40}\)(?: (?:is|are|means) |: ?| [-–—] )\S"
)


@dataclass
class Slide:
    title: str
    t: float
    points: list[tuple[int, str]] = field(default_factory=list)  # (level, text)
    marked: bool = False  # the points had bullets


def is_page(lines: Iterable[OcrLine]) -> bool:
    """Is this a web page or an app rather than a slide?"""
    return sum(bool(_PAGE.match(x.text)) for x in lines) >= 2


def read_slide(frame: Frame) -> Slide | None:
    """The title and points of a slide, or nothing when the picture is something else."""
    lines = [x for x in frame.lines if x.conf >= 0.5 and x.text.strip() and not _SMALL_PRINT.search(x.text.strip())]
    lines.sort(key=lambda x: (x.y + x.h / 2, x.x))
    marked = [x for x in lines if _BULLET.match(x.text) and words(x.text)]
    if len(marked) < 2:
        marked = []
    title = _title(lines, marked)
    if not title:
        return None
    below = [x for x in lines if x.y >= title.y + title.h * 0.8]
    body = _column(marked, below) if marked else _plain_body(below)
    points = _levels(body, marked) if body else []
    return Slide(title.text.strip(), frame.t, points[:MAX_POINTS], bool(marked)) if points else None


def _title(lines: list[OcrLine], marked: list[OcrLine]) -> OcrLine | None:
    """The largest line above the points."""
    if marked:
        height = statistics.median(x.h for x in marked)
        above = [x for x in lines if x.y + x.h <= marked[0].y + marked[0].h * 0.3 and x.h >= 1.15 * height]
        found = max(above, key=lambda x: x.h, default=None)
    else:
        text = "" if is_page(lines) else screen_title(lines)
        found = next((x for x in lines if x.text.strip() == text), None)
    good = found and len(found.text.split()) <= 12 and sum(c.isalpha() for c in found.text) >= 3
    return found if good else None


def _starts(line: OcrLine) -> float:
    """Where the words of a line start, after its bullet."""
    return line.x + (line.h * 0.9 if _BULLET.match(line.text) else 0)


def _column(marked: list[OcrLine], below: list[OcrLine]) -> list[OcrLine]:
    """The lines with bullets, and those that line up with them. Text recognition overlooks many a bullet."""
    height = statistics.median(x.h for x in marked)
    left = min(x.x for x in marked) - 3 * height
    right = max(_starts(x) for x in marked) + 0.8 * height
    return [
        x
        for x in below
        if x in marked
        or left <= x.x <= right
        and 0.6 * height <= x.h <= 1.7 * height
        and not _PAGE.match(x.text)
        and x.y <= marked[-1].y + 5 * height
    ]


def _plain_body(below: list[OcrLine]) -> list[OcrLine]:
    """Points without bullets: short lines under a larger title, in one column."""
    if len(below) < 2:
        return []
    left, height = min(x.x for x in below), statistics.median(x.h for x in below)
    aligned = all(x.x - left <= height * 2.5 for x in below)
    short = all(2 <= len(x.text.split()) <= 14 or len(x.text.strip()) >= 6 for x in below)
    texts = " ".join(x.text for x in below)
    return below if aligned and short and not re.search(r"[{}=$|]|\w\(", texts) else []


def _levels(body: list[OcrLine], marked: list[OcrLine]) -> list[tuple[int, str]]:
    """Points with their depth. A line without a bullet that goes on in lower case belongs to the one above."""
    edges: list[tuple[float, float]] = []  # left edge and height of each depth
    for line in sorted(marked or body, key=lambda x: x.x):
        if not edges or line.x - edges[-1][0] > line.h * 0.7:
            edges.append((line.x, line.h))
    first = min(body, key=lambda x: x.x)
    if first.x < edges[0][0] - first.h * 0.6:
        edges.insert(0, (first.x, first.h))  # none of the bullets of this depth was read

    # Some slides put "■" and "–" at the same left edge. Then the dash alone says that a point sits deeper.
    by_dash = len(edges) == 1 and not _DASH.match(body[0].text)

    def depth(line: OcrLine) -> int:
        """Without its bullet, a line starts where the bullet was or where the words are."""
        if by_dash:
            return int(bool(_DASH.match(line.text)))
        away = [
            (min(abs(line.x - x), abs(line.x - x - 0.9 * h)) + 1.5 * abs(line.h - h)) / line.h
            + 0.3 * (line.x < x - 0.15 * h)  # no line starts left of its own depth
            for x, h in edges
        ]
        return min(away.index(min(away)), 2)

    out: list[tuple[int, str]] = []
    full = max(x.x + x.w for x in body)
    end = 0.0  # how far the line above went: only a full line goes on below
    for line in body:
        text = _GLUED.sub(r"\1 ", _BULLET.sub("", line.text).strip())
        if not any(c.isalpha() for c in text):
            continue
        goes_on = end > 0.7 * full and re.match(r"[a-z]+(?![\w.])", text)
        end = line.x + line.w
        if line not in marked and out and goes_on:
            out[-1] = (out[-1][0], f"{out[-1][1]} {text}")
            continue
        out.append((min(depth(line), out[-1][0] + 1) if out else 0, text))
    return out


def read_slides(frames: list[Frame]) -> list[Slide]:
    """Each slide once. A slide is often captured several times while its points appear."""
    out: list[Slide] = []
    for frame in sorted(frames, key=lambda f: f.t):
        slide = read_slide(frame)
        if not slide:
            continue
        old = next((s for s in out if s.title.lower() == slide.title.lower()), None)
        if not old:
            out.append(slide)
            continue
        fresh = [p for p in slide.points if not any(_same(p[1], q[1]) for q in old.points)]
        if len(fresh) == len(slide.points):
            old.points += fresh  # a second slide under the same title
        elif len(slide.points) > len(old.points):
            old.points = slide.points
        old.points = old.points[:MAX_POINTS]
        old.marked |= slide.marked
    return out


def _same(a: str, b: str) -> bool:
    return a.lower() == b.lower() or similarity(a, b) > 0.8


def _is_term(text: str) -> bool:
    """Could this heading or bullet be the name of something?"""
    found = [w.lower() for w in words(text)]
    return (
        0 < len(found) <= 3
        and re.fullmatch(r"[A-Za-z][\w /&-]*", text) is not None
        and found[0] not in _ORDERS
        and not any(w in STOPWORDS or w in _GENERIC for w in found)
    )


def slide_concepts(slides: list[Slide], sentences: list[Sentence]) -> tuple[list[Concept], list[Concept]]:
    """Terms that a slide explains: those from its points, and those from its title.

    Only terms that the instructor also says count, so that a menu or a picture never becomes a concept.
    """
    said = [set(content_stems(s.text)) for s in sentences]

    def spoken(term: str, times: int) -> bool:
        bag = set(content_stems(term))
        return bool(bag) and sum(bag <= s for s in said) >= times

    points, titles = [], []
    for slide in slides:
        for n, (level, text) in enumerate(slide.points):
            under = []
            for deeper, child in slide.points[n + 1 :]:
                if deeper <= level:
                    break
                if deeper == level + 1:
                    under.append(child)
            if match := _EXPLAINED.match(text):
                if spoken(match["term"], 1):
                    points.append(Concept(match["term"], Item(text, slide.t, "screen")))
            elif under and len(under[0].split()) >= 3 and _is_term(text) and spoken(text, 1):
                points.append(Concept(text, Item(_joined(under[:2]), slide.t, "screen")))
        if len(slide.points) >= 2 and _is_term(slide.title) and spoken(slide.title, 2):
            first = [text for _, text in slide.points[:2]]
            if slide.marked and len(first[0].split()) >= 3 and not first[0].endswith("?"):
                titles.append(Concept(slide.title, Item(_joined(first), slide.t, "screen")))
    return points, titles


def _joined(parts: list[str]) -> str:
    """Two points in one line. Their words stay as they are."""
    return ". ".join(p if p.endswith("etc.") else p.rstrip(".;") for p in parts)
