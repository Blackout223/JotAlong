"""Turn raw captions from any source into one clean, de-duplicated list of timed sentences."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, replace
from difflib import SequenceMatcher
from itertools import pairwise

from .models import Block, Cue
from .punctuate import sentence_ends

# Better sources first. A lower source only fills the gaps that a better one leaves.
SOURCE_ORDER = ["import", "track", "dom", "speech"]

_TAG = re.compile(r"<[^>]+>")
_NOISE = re.compile(r"[\[(](?:music|applause|laughter|silence|inaudible|blank_audio)[\])]|♪[^♪]*♪?|♪", re.I)
_SPACE = re.compile(r"\s+")
_ABBREV = re.compile(r"\b(?:e\.g|i\.e|etc|vs|mr|mrs|dr|no|fig)\.$", re.I)


def clean_text(text: str) -> str:
    text = html.unescape(_TAG.sub("", text)).replace("\u200b", "")
    text = _NOISE.sub(" ", text)
    text = re.sub(r"^\s*(?:>>+|-)\s*", "", text)
    return _SPACE.sub(" ", text).strip()


def _words(text: str) -> list[str]:
    """The words as they compare, one for each word of the text."""
    return [re.sub(r"^[^\w'./+-]+|[^\w'./+-]+$", "", w) or w for w in text.lower().split()]


def _overlap(a: list[str], b: list[str]) -> int:
    """Length of the longest suffix of a that is also a prefix of b."""
    for n in range(min(len(a), len(b)), 0, -1):
        if a[-n:] == b[:n]:
            return n
    return 0


def merge_rolling(cues: list[Cue]) -> list[Cue]:
    """Undo rolling captions, where each cue repeats the end of the one before it."""
    out: list[Cue] = []
    for cue in sorted(cues, key=lambda c: (c.start, c.end)):
        text = clean_text(cue.text)
        if not text:
            continue
        cue = Cue(cue.start, max(cue.end, cue.start + 0.1), text, cue.source)
        if out and cue.start - out[-1].end < 3:
            prev, prev_words, words = out[-1], _words(out[-1].text), _words(text)
            if words and words == prev_words:
                prev.end = max(prev.end, cue.end)
                continue
            growing = cue.start < prev.end - 0.05
            if growing and len(words) > len(prev_words) and words[: len(prev_words)] == prev_words:
                prev.text, prev.end = text, max(prev.end, cue.end)
                continue
            if len(words) < len(prev_words) and prev_words[-len(words) :] == words and len(words) > 1:
                prev.end = max(prev.end, cue.end)
                continue
            shared = _overlap(prev_words, words)
            # Two words can match by chance, unless they are all that the previous line added.
            if shared >= 3 or shared and shared == len(prev_words):
                rest = text.split()[shared:]
                if not rest:
                    continue
                cue.text = " ".join(rest)
        out.append(cue)
    return out


def drop_replays(cues: list[Cue], window: float = 4.0) -> list[Cue]:
    """Drop a cue heard again at the same video position, which happens after rewinding."""
    out: list[Cue] = []
    for cue in cues:
        near = (c for c in reversed(out[-12:]) if abs(c.start - cue.start) <= window)
        if any(SequenceMatcher(None, c.text.lower(), cue.text.lower()).ratio() > 0.9 for c in near):
            continue
        out.append(cue)
    return out


PER_WORD = 0.4  # seconds. A page is given the time that reading it aloud would take


def page_cues(blocks: list[Block]) -> list[Cue]:
    """The words of a web page as if somebody said them. Headings and code are not sentences, so they stay out."""
    out = []
    for block in blocks:
        text = _SPACE.sub(" ", block.text).strip()
        if block.kind in ("text", "item") and text:
            text += "" if text.rstrip("\"')*`")[-1:] in (*".?!:", "") else "."
            out.append(Cue(block.t, block.t + len(text.split()) * PER_WORD, text, "page"))
    return out


def merge_sources(cues: list[Cue]) -> list[Cue]:
    """Combine sources so each moment of the video is covered once, by the best source."""
    if any(c.source == "page" for c in cues):
        return cues  # exact text, in which <script> is a word and a repeated line is meant
    result: list[Cue] = []
    for source in SOURCE_ORDER:
        own = drop_replays(merge_rolling([c for c in cues if c.source == source]))
        # A few words that claim to last for minutes must not hide what another source heard meanwhile.
        covered = merge_ranges([(c.start, min(c.end, c.start + 8 + len(c.text.split()))) for c in result], gap=2.5)
        result += [c for c in own if not any(a <= (c.start + c.end) / 2 <= b for a, b in covered)]
        result.sort(key=lambda c: c.start)
    return result


def merge_ranges(ranges: list[tuple[float, float]], gap: float = 0.0) -> list[tuple[float, float]]:
    out: list[list[float]] = []
    for a, b in sorted((float(a), float(b)) for a, b in ranges if b > a):
        if out and a <= out[-1][1] + gap:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [(a, b) for a, b in out]


def without_words(
    cues: list[Cue], watched: list[tuple[float, float]], duration: float | None, least: float = 60.0
) -> list[tuple[float, float]]:
    """Long stretches that were played, but without any words. If it is unknown what was played, that is all."""
    played = merge_ranges(watched, gap=5) or ([(0.0, duration)] if duration else [])
    heard = merge_ranges([(c.start, c.end) for c in cues], gap=least)
    out = []
    for start, end in played:
        for a, b in [*heard, (end, end)]:
            if min(a, end) - start >= least:
                out.append((start, min(a, end)))
            start = max(start, b)
    return out


def only_watched(cues: list[Cue], watched: list[tuple[float, float]], pad: float = 5.0) -> list[Cue]:
    if not watched:
        return cues
    spans = merge_ranges([(a - pad, b + pad) for a, b in watched])
    return [c for c in cues if any(a <= (c.start + c.end) / 2 <= b for a, b in spans)]


@dataclass
class Sentence:
    text: str
    start: float
    end: float


def _ends_sentence(word: str) -> bool:
    bare = word.rstrip("\"')")
    return bare.endswith((".", "?", "!")) and not _ABBREV.search(bare)


def is_punctuated(cues: list[Cue]) -> bool:
    words = [w for c in cues for w in c.text.split()]
    return sum(w.rstrip("\"')").endswith((".", "?", "!")) for w in words) > len(words) / 60


def to_sentences(cues: list[Cue]) -> list[Sentence]:
    """Join cues into sentences. Captions without punctuation are split by `punctuate`."""
    if any(c.source == "page" for c in cues):  # a sentence never goes on in the next paragraph
        return [s for c in cues for s in to_sentences([replace(c, source="import")])]
    words: list[tuple[str, float, float]] = []
    for cue in cues:
        parts = cue.text.split()
        step = (cue.end - cue.start) / max(len(parts), 1)
        words += [(w, cue.start + i * step, cue.start + (i + 1) * step) for i, w in enumerate(parts)]
    if not words:
        return []
    punctuated = is_punctuated(cues)
    if punctuated:
        ends = {i for i, w in enumerate(words) if _ends_sentence(w[0])}
    else:
        pauses = [max(0.0, after[1] - word[2]) for word, after in pairwise(words)] + [0.0]
        ends = sentence_ends([w[0] for w in words], pauses)

    out: list[Sentence] = []
    current: list[tuple[str, float, float]] = []

    def flush() -> None:
        if not current:
            return
        text = " ".join(w[0] for w in current)
        text = text[0].upper() + text[1:] if text[0].islower() and "." not in current[0][0] else text
        if not punctuated:
            text = re.sub(r"\bi(?=$|\s|'(?:m|ll|ve|d)\b)", "I", text)
            text += "" if text[-1] in ".?!:" else "."
        out.append(Sentence(text, current[0][1], current[-1][2]))
        current.clear()

    for i, (word, start, end) in enumerate(words):
        if current and start - current[-1][2] > 4:
            flush()
        current.append((word, start, end))
        if i in ends or len(current) >= 70:
            flush()
    flush()
    return out


_STAMP = re.compile(r"(?:(\d+):)?(\d{1,2}):(\d{2})[.,](\d{1,3})")


def parse_subtitles(content: str) -> list[Cue]:
    """Read WebVTT or SRT."""

    def seconds(match: re.Match[str]) -> float:
        h, m, s, ms = match.groups()
        return int(h or 0) * 3600 + int(m) * 60 + int(s) + int(ms.ljust(3, "0")) / 1000

    cues = []
    for block in re.split(r"\n\s*\n", content.replace("\r\n", "\n").lstrip("\ufeff")):
        lines = block.strip().split("\n")
        for i, line in enumerate(lines):
            stamps = list(_STAMP.finditer(line)) if "-->" in line else []
            if len(stamps) >= 2:
                text = " ".join(lines[i + 1 :])
                if clean_text(text):
                    cues.append(Cue(seconds(stamps[0]), seconds(stamps[1]), text, "import"))
                break
    return cues


def stamp(t: float | None) -> str:
    t = int(t or 0)
    h, m, s = t // 3600, t % 3600 // 60, t % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"
