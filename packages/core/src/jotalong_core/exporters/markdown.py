"""Plain Markdown files, readable in any editor. This is the default destination."""

from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import quote

from ..config import default_notes_dir
from .base import FileExporter, folds, plain_callouts


class MarkdownExporter(FileExporter):
    name = "markdown"
    label = "Markdown folder"

    def root(self) -> Path:
        chosen = self.settings["notes_dir"]
        return Path(chosen).expanduser() if chosen else default_notes_dir()

    def image(self, caption: str, file: Path, note: Path) -> str:
        return f"![{caption}]({quote(Path(os.path.relpath(file, note.parent)).as_posix())})"

    def lesson_link(self, text: str, name: str, target: Path | None, note: Path) -> str:
        return f"[{text}]({quote(Path(os.path.relpath(target, note.parent)).as_posix())})" if target else text

    def body(self, text: str) -> str:
        return plain_callouts(folds(text))
