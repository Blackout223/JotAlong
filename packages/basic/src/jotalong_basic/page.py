"""What only a web page has: headings that name its parts, code to copy exactly, and lists of terms."""

from __future__ import annotations

import re

from jotalong_core.course import term_key
from jotalong_core.models import Block, Code, Concept, Item
from jotalong_core.timeline import Sentence

from .extract import _PROOF, MAX_OUTPUT, _command, _dedent, _squash
from .text import clean_sentence

Span = tuple[int, int, str, float]  # first sentence, the one after the last, the heading, and where it begins

# Only what stands in front of a typed command. A lone # or > is too often a comment or a quote.
_PROMPT = re.compile(
    r"^\s*(?:(?:\(\w[\w.-]*\)\s*)?\[?[\w.-]+[@㉿][\w.-]+(?:[: ]?[~/][^\s$#%]*| [\w.-]+)?\]?:?\s?[$#%]|└─[$#]|\$|[❯➜]"
    r"|PS(?: [A-Z]:[^>]*)?>|[A-Z]:\\[^>]*>|(?:msf\d?|meterpreter|mysql|sqlite|ftp|smb)\b[^>]{0,60}>)\s*(?=\S)"
)
_ABOVE_PROMPT = re.compile(r"^\s*┌──")
_TERM = re.compile(r"([A-Z0-9][^:.!?]{1,45}?)\s*(?::|\s[-–—])\s+(\S.{15,})", re.S)
_NO_TERM = re.compile(
    r"(?:note|tip|hint|warning|example|step|task|question|answer|important|remember|source|figure|image)s?\b", re.I
)


def spans(sentences: list[Sentence], page: list[Block]) -> list[Span]:
    """The parts between the headings of a page. Of headings without words between them, the last one names the part."""
    starts: dict[int, tuple[str, float]] = {}
    for block in page:
        if block.kind == "heading":
            first = next((i for i, s in enumerate(sentences) if s.start >= block.t), None)
            if first is not None:
                starts[first] = (block.text, starts[first][1] if first in starts else block.t)
    if not starts:
        return []
    if 0 not in starts:
        starts[0] = ("Introduction", 0.0)
    order = sorted(starts)
    return [(a, b, *starts[a]) for a, b in zip(order, [*order[1:], len(sentences)], strict=True)]


def page_code(page: list[Block]) -> tuple[list[Code], list[Code]]:
    """Commands with what they printed, and all other code, both exactly as the page has them."""
    commands: list[Code] = []
    snippets: list[Code] = []
    for block in page:
        if block.kind != "code":
            continue
        lines = block.text.strip("\n").split("\n")
        filled = [x for x in lines if x.strip() and not x.strip().startswith("#")]
        if any(_PROMPT.match(x) for x in lines):
            commands += _typed(lines, block.t)
        elif filled and all(_command(x.strip()) for x in filled) and not block.text.rstrip().endswith("\\"):
            commands += [Code(x.strip(), "bash", block.t, "page") for x in filled]
        else:
            lang = block.lang or next((k for k, proof in _PROOF.items() if proof.search(block.text)), "")
            snippets.append(Code("\n".join(x.rstrip() for x in lines), lang, block.t, "page"))
    seen = {_squash(c.code) for c in commands}
    for block in page:
        for code in re.findall(r"`([^`\n]+)`", block.text) if block.kind in ("text", "item") else []:
            flat = _squash(code)
            if len(code.split()) > 1 and (text := _command(code.strip())) and not any(flat in s for s in seen):
                seen.add(flat)
                commands.append(Code(text, "bash", block.t, "page"))
    unique: dict[str, Code] = {}
    for command in commands:
        unique.setdefault(_squash(command.code), command)
    return sorted(unique.values(), key=lambda c: c.t or 0)[:40], snippets[:20]


def around(t: float | None, sentences: list[Sentence], page: list[Block]) -> list[Sentence]:
    """The sentences under the same heading."""
    edges = [b.t for b in page if b.kind == "heading"]
    start = max((x for x in edges if x <= (t or 0)), default=0.0)
    end = min((x for x in edges if x > (t or 0)), default=float("inf"))
    return [s for s in sentences if start <= s.start < end]


def _typed(lines: list[str], t: float) -> list[Code]:
    out: list[Code] = []
    printed: list[str] = []

    def close() -> None:
        while printed and not printed[-1].strip():
            printed.pop()
        while printed and not printed[0].strip():
            printed.pop(0)
        if out and printed:
            out[-1].output = _dedent(printed[:MAX_OUTPUT])
            if len(printed) > MAX_OUTPUT:
                out[-1].output += f"\n... {len(printed) - MAX_OUTPUT} more lines on the page"
        printed.clear()

    goes_on = False
    for line in lines:
        if goes_on:
            out[-1].code += "\n" + line.rstrip()
        elif match := _PROMPT.match(line):
            close()
            out.append(Code(line[match.end() :].rstrip(), "bash", t, "page"))
        else:
            if not _ABOVE_PROMPT.match(line):
                printed.append(line)
            continue
        goes_on = line.rstrip().endswith("\\")
    close()
    return out


def page_terms(page: list[Block]) -> tuple[list[Concept], set[str]]:
    """Items such as "Payload: the code that runs", as definitions, with the sentences that they use up."""
    concepts: dict[str, Concept] = {}
    used: set[str] = set()
    for block in page:
        match = _TERM.fullmatch(block.text.strip()) if block.kind == "item" else None
        if not match:
            continue
        term, meaning = match[1].strip("`* "), match[2].strip()
        if len(term.split()) > 5 or len(meaning.split()) < 4 or _NO_TERM.match(term) or term_key(term) in concepts:
            continue
        concepts[term_key(term)] = Concept(term, Item(meaning[0].upper() + meaning[1:], block.t))
        used |= {block.text.strip(), clean_sentence(block.text)}
    return list(concepts.values()), used
