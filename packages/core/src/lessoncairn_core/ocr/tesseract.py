"""Tesseract, when the person has it installed on their system."""

from __future__ import annotations

import csv
import io
import os
import shutil
import subprocess

from PIL import Image, ImageOps

from ..models import OcrLine


class TesseractOcr:
    name = "tesseract"

    @staticmethod
    def available() -> tuple[bool, str]:
        ok = shutil.which("tesseract") is not None
        return ok, "" if ok else "Tesseract is not installed."

    def read(self, image_path: str) -> list[OcrLine]:
        with Image.open(image_path) as source:
            gray = source.convert("L")
        scale = 2 if gray.width < 2000 else 1
        # Tesseract expects dark text on light paper. Terminals are the other way round.
        if sum(gray.resize((32, 18)).tobytes()) / (32 * 18) < 110:
            gray = ImageOps.invert(gray)
        buffer = io.BytesIO()
        gray.resize((gray.width * scale, gray.height * scale), Image.Resampling.LANCZOS).save(buffer, "PNG")
        done = subprocess.run(
            ["tesseract", "stdin", "stdout", "--psm", "11", "tsv"],
            input=buffer.getvalue(),
            capture_output=True,
            timeout=60,
            check=True,
            env={**os.environ, "OMP_THREAD_LIMIT": "1"},  # its threads fight each other on a busy computer
        )
        rows = csv.DictReader(
            io.StringIO(done.stdout.decode("utf-8", "replace")), delimiter="\t", quoting=csv.QUOTE_NONE
        )
        words = [r for r in rows if r["text"] and r["text"].strip() and float(r["conf"]) > 30]
        return _group(
            [
                OcrLine(
                    r["text"], *(int(r[k]) / scale for k in ("left", "top", "width", "height")), float(r["conf"]) / 100
                )
                for r in words
            ]
        )


def _group(words: list[OcrLine]) -> list[OcrLine]:
    """Join words that sit on one baseline and are close together."""
    lines: list[list[OcrLine]] = []
    for word in sorted(words, key=lambda w: (w.y + w.h / 2, w.x)):
        middle = word.y + word.h / 2
        for line in lines:
            height = max(w.h for w in line)
            if abs(middle - sum(w.y + w.h / 2 for w in line) / len(line)) < height * 0.5:
                line.append(word)
                break
        else:
            lines.append([word])
    out = []
    for line in lines:
        line.sort(key=lambda w: w.x)
        part = [line[0]]
        for word in line[1:]:
            if word.x - (part[-1].x + part[-1].w) > 3 * max(w.h for w in line):
                out.append(_join(part))
                part = []
            part.append(word)
        out.append(_join(part))
    return out


def _join(words: list[OcrLine]) -> OcrLine:
    x, y = min(w.x for w in words), min(w.y for w in words)
    text = words[0].text
    for before, word in zip(words, words[1:], strict=False):
        # Tesseract splits "file.yaml" after the dot. A real space is wider than that.
        near = word.x - (before.x + before.w) < 0.6 * before.w / len(before.text)
        text += word.text if near else f" {word.text}"
    return OcrLine(
        text,
        x,
        y,
        max(w.x + w.w for w in words) - x,
        max(w.y + w.h for w in words) - y,
        round(sum(w.conf for w in words) / len(words), 3),
    )
