"""Screenshots: checking, duplicate detection and text layout. OCR itself is a plugin."""

from __future__ import annotations

import io
import re
import statistics

from PIL import Image

from .models import OcrLine

MAX_PIXELS = 4096 * 2304
GRID_W, GRID_H = 48, 27

# In some terminal fonts "-l app=web" is read as "-1 app=web". No tool takes -1 before a key=value pair.
ONE_FOR_L = re.compile(r"(?<=\s)-1(?=\s+[A-Za-z][\w./-]*=\S)")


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


def layout_text(lines: list[OcrLine]) -> list[str]:
    """Text lines top to bottom, with indentation rebuilt from each line's horizontal position.

    OCR returns boxes, not spaces. YAML and Python are meaningless without their indentation.
    """
    lines = sorted((x for x in lines if x.text.strip()), key=lambda x: x.y + x.h / 2)
    if not lines:
        return []
    widths = [x.w / len(x.text) for x in lines if len(x.text) >= 8] or [x.w / len(x.text) for x in lines]
    char = statistics.median(widths) or 1
    left = min(x.x for x in lines)
    rows: list[list[OcrLine]] = []
    for line in lines:
        if rows and abs(line.y + line.h / 2 - rows[-1][0].y - rows[-1][0].h / 2) < min(line.h, rows[-1][0].h) / 2:
            rows[-1].append(line)
        else:
            rows.append([line])
    out = []
    for row in rows:
        text = ""
        for part in sorted(row, key=lambda x: x.x):
            column = round((part.x - left) / char)
            text += " " * max(column - len(text), 1 if text else 0) + part.text.strip()
        out.append(ONE_FOR_L.sub("-l", text))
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
