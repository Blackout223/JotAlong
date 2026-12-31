"""What a kind of document and a file format are. Plugins use the same classes."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from typing import Any, Protocol

from ..course import Guide, build_guide
from ..models import Lesson, LessonData, Note
from ..render import esc, stamp_link


@dataclass
class Chapter:
    """One part of a document. The person can edit and renew each by itself."""

    key: str  # stays the same when the chapter is written again, for example "lesson:12"
    title: str
    text: str  # Markdown without the title. Its own headings start at ###


@dataclass
class Course:
    """What a kind of document can be made from."""

    name: str
    notes: list[tuple[Lesson, Note]]  # in the order of the course
    times: bool = False  # show times in the video
    edited: dict[int, str] = field(default_factory=dict)  # notes that the person changed, as Markdown
    read: Callable[[int], LessonData] | None = None  # transcript, screenshots and marks of a lesson
    ai: dict[str, Any] | None = None  # what a model added to the course guide

    @cached_property
    def guide(self) -> Guide:
        """The notes joined: every term, command and file once, with the lessons it is from."""
        made = build_guide(self.name, self.notes)
        if self.ai:
            made.restore_ai(self.ai)
        return made

    def link(self, lesson: Lesson | int, t: float | None = None) -> str:
        """A lesson as a link, with the time when this document shows times."""
        if isinstance(lesson, int):
            lesson = next(x for x, _ in self.notes if x.id == lesson)
        name = f"{lesson.number}. {esc(lesson.title)}" if lesson.number is not None else esc(lesson.title)
        when = f" at {stamp_link(lesson, t)}" if self.times and t is not None and not lesson.reading else ""
        return f"[{name}](lesson:{lesson.id}){when}"


def _heading(title: str) -> str:
    """A number at the start of a heading is no list, so it needs no escape."""
    return re.sub(r"^\\(?=\d)", "", esc(title))


class DocumentKind(Protocol):
    name: str
    label: str
    description: str

    def __init__(self, settings: dict[str, Any]) -> None: ...

    def build(self, course: Course) -> list[Chapter]:
        """The chapters. The same notes must give the same text, because that is how changes are noticed."""
        ...


@dataclass
class Finished:
    """A document as it goes into a file."""

    title: str
    chapters: list[Chapter]
    pictures: dict[int, Path]  # by the number in ![](frame:12)
    lessons: dict[int, Lesson]
    files: dict[str, str] = field(default_factory=dict)  # further files, by name, such as the scripts of the course

    @property
    def markdown(self) -> str:
        parts = [f"# {esc(self.title)}"]
        for chapter in self.chapters:
            parts += [f"## {_heading(chapter.title)}"] if chapter.title else []
            parts.append(chapter.text.strip())
        return "\n\n".join(x for x in parts if x) + "\n"


class DocumentFormat(Protocol):
    name: str
    label: str
    suffix: str  # with the dot

    def __init__(self, settings: dict[str, Any]) -> None: ...

    @staticmethod
    def available() -> tuple[bool, str]: ...

    def write(self, document: Finished, target: Path) -> None:
        """Write one file. Raise ExportError with a message for the person when that is not possible."""
        ...
