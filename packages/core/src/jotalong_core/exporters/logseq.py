"""Logseq file graphs (the 0.10 line). Database graphs have no files to write to."""

from __future__ import annotations

import re
from pathlib import Path

from .base import Bundle, FileExporter, fill_template, note_template, plain_callouts


class LogseqExporter(FileExporter):
    name = "logseq"
    label = "Logseq"

    def root(self) -> Path:
        return Path(self.settings["logseq_graph"]).expanduser()

    def check(self) -> tuple[bool, str]:
        if not self.settings["logseq_graph"]:
            return False, "Choose your Logseq graph folder in settings."
        if not (self.root() / "logseq" / "config.edn").is_file():
            return False, "That folder is not a Logseq file graph. Database graphs are not supported yet."
        return super().check()

    def note_path(self, bundle: Bundle) -> Path:
        # Logseq keeps pages flat and shows "a___b" as the page b inside a.
        parts = fill_template(note_template(self.settings["path_template"]), bundle.lesson)
        return self.root() / "pages" / ("___".join(parts) + ".md")

    def attachments(self, bundle: Bundle) -> Path:
        return self.root() / "assets"

    def image(self, caption: str, file: Path, note: Path) -> str:
        size = self.size(file)
        return f"![{caption}](../assets/{file.name})" + (f"{{:height {size[1]}, :width {size[0]}}}" if size else "")

    def body(self, text: str) -> str:
        return outline(plain_callouts(text))

    def end_line(self, note_id: str) -> str:
        return f"- {super().end_line(note_id)}"


def outline(text: str) -> str:
    """Rewrite Markdown as nested bullets, because everything in Logseq is a block."""
    out: list[str] = []
    level = 0
    for lines in _chunks(text.strip()):
        if heading := re.match(r"(#+) ", lines[0]):
            level = len(heading.group(1)) - 1
            _block(out, level, lines)
            level += 1
        elif re.match(r"\s*- ", lines[0]):
            for line in lines:
                spaces = len(line) - len(line.lstrip())
                _block(out, level + spaces // 4, [re.sub(r"^\s*- ", "", line)])
        else:
            _block(out, level, lines)
    return "\n".join(out)


def _chunks(text: str) -> list[list[str]]:
    """Paragraphs, lists and headings. An empty line inside code does not end a chunk."""
    out: list[list[str]] = [[]]
    fence = ""
    for line in text.split("\n"):
        ticks = re.match(r"\s*(`{3,})", line)
        if ticks and not fence:
            fence = ticks[1]
        elif fence and line.strip() == fence:
            fence = ""
        if line.strip() or fence:
            out[-1].append(line)
        elif out[-1]:
            out.append([])
    return [chunk for chunk in out if chunk]


def _block(out: list[str], level: int, lines: list[str]) -> None:
    tabs = "\t" * level
    out.append(f"{tabs}- {lines[0]}")
    out.extend(f"{tabs}  {line}" for line in lines[1:])
