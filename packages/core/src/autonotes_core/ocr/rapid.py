"""RapidOCR: runs on the CPU, and its recognition files ship inside the pip package."""

from __future__ import annotations

import importlib.util
import re
from functools import cache
from typing import Any

from PIL import Image

from ..media import text_metrics
from ..models import OcrLine


@cache
def _engine() -> Any:
    from rapidocr import RapidOCR

    return RapidOCR(params={"Global.log_level": "error"})


def _restore_dashes(image_path: str, lines: list[OcrLine]) -> list[OcrLine]:
    """Put back the "- " in front of list items.

    The text detector overlooks a lone dash, and a YAML list without its dashes is wrong.
    Look at the pixels just left of each line for one short horizontal stroke.
    """
    with Image.open(image_path) as source:
        gray = source.convert("L")
    char, _ = text_metrics(lines)
    for line in lines:
        if len(line.text) < 4 or line.text.startswith(("-", "$")):
            continue
        # The box has a margin, so the first letter starts slightly inside it.
        area = (max(0, int(line.x - 2.1 * char)), int(line.y), int(line.x + 0.1 * char), int(line.y + line.h))
        if area[2] - area[0] < char:
            continue
        crop = gray.crop(area)
        paper = crop.histogram().index(max(crop.histogram()))
        ink = crop.point([255 if abs(v - paper) > 60 else 0 for v in range(256)]).getbbox()
        if not ink:
            continue
        width, height = ink[2] - ink[0], ink[3] - ink[1]
        middle = (ink[1] + ink[3]) / 2 / crop.height
        if 0.25 * char <= width <= 1.1 * char and width >= 2 * height and 0.35 < middle < 0.75:
            line.text, line.x, line.w = f"- {line.text}", line.x - 2 * char, line.w + 2 * char
    return lines


def _restore_colon_spaces(lines: list[OcrLine]) -> list[OcrLine]:
    """Put back the space in "app: web" when the box is one character wider than the text that was read."""
    char, margin = text_metrics(lines)
    for line in lines:
        if re.match(r"(?:- )?[\w-]+:[A-Za-z]", line.text) and (line.w - margin) / char - len(line.text) > 0.6:
            line.text = line.text.replace(":", ": ", 1)
    return lines


class RapidOcr:
    name = "rapidocr"
    preference = 1  # reads code and terminals more accurately than Tesseract

    @staticmethod
    def available() -> tuple[bool, str]:
        ok = all(importlib.util.find_spec(m) for m in ("rapidocr", "onnxruntime"))
        return ok, "" if ok else "Install the ocr extra to read text on screen."

    def read(self, image_path: str) -> list[OcrLine]:
        result = _engine()(image_path)
        if result is None or result.boxes is None:
            return []
        lines = []
        for box, text, score in zip(result.boxes, result.txts, result.scores, strict=True):
            xs, ys = [float(p[0]) for p in box], [float(p[1]) for p in box]
            lines.append(OcrLine(text, min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys), round(float(score), 3)))
        return _restore_dashes(image_path, _restore_colon_spaces(lines))
