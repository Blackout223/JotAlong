"""Plugin lookup through Python entry points.

A plugin is an installed package that declares an entry point in one of the groups below.
Nothing in LessonCairn has to change to add one. See docs/development/plugins.md.
"""

from __future__ import annotations

import logging
from functools import cache
from importlib.metadata import entry_points
from typing import Any, Protocol

from .models import Cue, LessonData, Note, OcrLine

log = logging.getLogger(__name__)

GROUPS = ("engines", "providers", "transcribers", "ocr", "exporters")


class Engine(Protocol):
    """An engine may also have `course(guide: Guide) -> None`, to add to a guide that the rules have built."""

    name: str
    label: str
    uses_ai: bool

    def __init__(self, settings: dict[str, Any]) -> None: ...
    def generate(self, data: LessonData, progress: Any = None) -> Note: ...


class Transcriber(Protocol):
    name: str

    def __init__(self, settings: dict[str, Any]) -> None: ...
    @staticmethod
    def available() -> tuple[bool, str]: ...
    def transcribe(self, wav_path: str, language: str) -> list[Cue]: ...


class Ocr(Protocol):
    name: str

    @staticmethod
    def available() -> tuple[bool, str]: ...
    def read(self, image_path: str) -> list[OcrLine]: ...


@cache
def load(group: str) -> dict[str, Any]:
    """Return {name: class} for a group. A broken plugin is logged and skipped."""
    if group not in GROUPS:
        raise ValueError(f"unknown plugin group: {group}")
    found = {}
    for ep in entry_points(group=f"lessoncairn.{group}"):
        try:
            found[ep.name] = ep.load()
        except Exception as error:  # noqa: BLE001 - a plugin may fail in any way
            log.warning("plugin %s in %s did not load: %s", ep.name, group, type(error).__name__)
    return found


def pick(group: str, wanted: str) -> Any | None:
    """Class for a setting value: a plugin name, "auto" for the first usable one, or "off"."""
    if wanted == "off":
        return None
    plugins = load(group)
    if wanted != "auto":
        cls = plugins.get(wanted)
        return cls if cls and cls.available()[0] else None
    usable = [c for _, c in sorted(plugins.items()) if c.available()[0]]
    return max(usable, key=lambda c: getattr(c, "preference", 0), default=None)
