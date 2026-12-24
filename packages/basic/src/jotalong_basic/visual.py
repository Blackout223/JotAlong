"""What a screenshot shows, judged from where its text sits. No model looks at the picture."""

from __future__ import annotations

from jotalong_core.models import Frame, OcrLine, Visual

from .extract import find_snippets, is_prompt, screen_command
from .slides import is_page, read_slide

MAX_LABELS = 24


def look_at(frame: Frame) -> Visual:
    lines = [x for x in frame.lines if x.conf >= 0.5 and x.text.strip()]
    kind = _kind(frame, lines)
    labels = []
    if kind == "diagram":
        ordered = sorted(lines, key=lambda x: (round(x.y / (x.h or 1) / 2), x.x))
        labels = list(dict.fromkeys(x.text.strip() for x in ordered if len(x.text.strip()) > 1))[:MAX_LABELS]
    return Visual(frame.id, frame.t, kind, labels)


def _kind(frame: Frame, lines: list[OcrLine]) -> str:
    typed = [x for x in lines if screen_command(x.text)]
    if any(is_prompt(x.text) for x in typed) or len(typed) >= 2:
        return "terminal"
    if find_snippets([frame]):
        return "code"
    slide = read_slide(frame)
    if slide and slide.marked:
        return "slide"  # also when it shows a web page next to its points
    if len(lines) < 2 or is_page(lines):
        return "picture"
    if slide:
        return "slide"
    return "diagram" if _is_diagram(lines) else "slide"


def _is_diagram(lines: list[OcrLine]) -> bool:
    """Short labels spread over the picture. Slides line their text up, and tables line up their columns."""
    if len(lines) < 4 or sum(len(x.text.split()) <= 4 for x in lines) < 0.75 * len(lines):
        return False
    height = sorted(x.h for x in lines)[len(lines) // 2]
    edges: list[list[OcrLine]] = []
    for line in sorted(lines, key=lambda x: x.x):
        if edges and line.x - edges[-1][-1].x <= height:
            edges[-1].append(line)
        else:
            edges.append([line])
    beside = sum(
        any(o is not x and abs((o.y + o.h / 2) - (x.y + x.h / 2)) < height * 0.6 for o in lines) for x in lines
    )
    in_columns = sum(len(e) for e in edges if len(e) >= 3)
    return len(edges) >= 3 and beside >= 2 and in_columns < 0.7 * len(lines)
