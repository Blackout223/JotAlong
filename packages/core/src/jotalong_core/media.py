"""Screenshots: checking, duplicate detection and text layout. OCR itself is a plugin."""

from __future__ import annotations

import io
import statistics
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from .models import OcrLine

MAX_PIXELS = 4096 * 2304
GRID_W, GRID_H = 48, 27


def open_image(data: bytes) -> Image.Image:
    """Decode an uploaded JPEG or PNG. Raises ValueError for anything else."""
    try:
        image = Image.open(io.BytesIO(data), formats=("JPEG", "PNG"))
        if image.width * image.height > MAX_PIXELS:
            raise ValueError("image is too large")
        return image.convert("RGB")
    except (OSError, SyntaxError, Image.DecompressionBombError) as error:
        raise ValueError("not a readable image") from error


def signature(image: Image.Image) -> str:
    """A tiny grey copy of the picture. Unlike a perceptual hash it still tells two sparse slides apart."""
    return image.convert("L").resize((GRID_W, GRID_H), Image.Resampling.BOX).tobytes().hex()


def changed(a: str, b: str) -> float:
    """Share of the picture that differs between two signatures, 0 to 1."""
    x, y = bytes.fromhex(a), bytes.fromhex(b)
    return sum(abs(p - q) > 10 for p, q in zip(x, y, strict=True)) / len(x)


def is_blank(image: Image.Image) -> bool:
    """True for a flat picture. Protected players deliver black frames, which are useless as notes."""
    low, high = image.convert("L").resize((64, 36), Image.Resampling.BOX).getextrema()
    return high - low < 8


def text_metrics(lines: list[OcrLine]) -> tuple[float, float]:
    """Width of one character, and of the margin around a line's box.

    Dividing a box by its length counts the margin as text, and that error grows with indentation.
    How much wider a longer line is does not depend on the margin.
    """
    sized = [(len(x.text), x.w) for x in lines if x.text.strip()]
    if not sized:
        return 1, 0
    plain = statistics.median([w / n for n, w in sized if n >= 8] or [w / n for n, w in sized])
    slopes = [(w2 - w1) / (n2 - n1) for n1, w1 in sized for n2, w2 in sized if n2 - n1 >= 4]
    char = statistics.median(slopes) if len(slopes) >= 6 else plain
    if not 0.8 * plain <= char <= 1.05 * plain:  # mixed text sizes, so the lines say nothing about each other
        char = plain
    return char or 1, statistics.median(w - n * char for n, w in sized)


@dataclass
class ScreenRow:
    text: str
    y: float  # its middle
    conf: float  # of its least certain part
    parts: list[tuple[float, str]]  # where each piece of text begins, in characters from the left


def side_by_side(parts: list[tuple[float, str]]) -> str:
    text = ""
    for column, part in parts:
        text += " " * max(round(column) - len(text), 1 if text else 0) + part
    return text


def layout_text(lines: list[OcrLine]) -> list[str]:
    return [row.text for row in layout_rows(lines)]


def layout_rows(lines: list[OcrLine]) -> list[ScreenRow]:
    """Text lines top to bottom, with indentation rebuilt from each line's horizontal position.

    OCR returns boxes, not spaces. YAML and Python are meaningless without their indentation.
    """
    lines = sorted((x for x in lines if x.text.strip()), key=lambda x: x.y + x.h / 2)
    if not lines:
        return []
    char, _ = text_metrics(lines)
    left = min(x.x for x in lines)
    rows: list[list[OcrLine]] = []
    for line in lines:
        if rows and abs(line.y + line.h / 2 - rows[-1][0].y - rows[-1][0].h / 2) < min(line.h, rows[-1][0].h) / 2:
            rows[-1].append(line)
        else:
            rows.append([line])
    out = []
    for row in rows:
        parts = [((x.x - left) / char, x.text.strip()) for x in sorted(row, key=lambda x: x.x)]
        middle = statistics.mean(x.y + x.h / 2 for x in row)
        out.append(ScreenRow(side_by_side(parts), middle, min(x.conf for x in row), parts))
    return out


def screen_title(lines: list[OcrLine]) -> str:
    """The heading of a slide: clearly taller than the other text and near the top."""
    usable = [x for x in lines if x.conf >= 0.6 and len(x.text.strip()) >= 3]
    if len(usable) < 2:
        return ""
    typical = statistics.median(x.h for x in usable)
    bottom = max(x.y + x.h for x in usable)
    top = [x for x in usable if x.y < bottom * 0.4 and x.h >= typical * 1.3]
    if not top:
        return ""
    title = max(top, key=lambda x: x.h).text.strip()
    letters = sum(ch.isalpha() or ch.isspace() for ch in title) / len(title)
    return title if letters > 0.75 and len(title.split()) <= 10 else ""


SIZES = {"small": (420, 240), "medium": (640, 360), "original": (0, 0)}


def shown_size(path: Path, choice: str) -> tuple[int, int] | None:
    """Width and height for a picture in a note, so that it does not push the text away. None leaves it as it is."""
    most_wide, most_high = SIZES.get(choice, SIZES["small"])
    try:
        with Image.open(path) as image:
            wide, high = image.size
    except OSError:
        return None
    share = min(most_wide / wide, most_high / high)
    return (round(wide * share), round(high * share)) if 0 < share < 1 else None
