"""Settings and file locations. Settings are one readable JSON file; the access token is separate."""

from __future__ import annotations

import json
import os
import secrets
import threading
from pathlib import Path
from typing import Any

from platformdirs import user_data_dir, user_documents_dir

from .plugins import HIDDEN, fields_of, load

DEFAULTS: dict[str, Any] = {
    "engine": "rules",
    "language": "en",
    "notes_scope": "watched",  # watched | full
    "auto_generate": True,
    "paused": False,  # a pause lasts until the person ends it, also when the computer starts again
    "course_guides": False,  # add a guide to the notes app for every course with two or more notes
    "idle_minutes": 3,
    "speech": "auto",  # auto | off | plugin name. Only used when a video has no captions.
    "whisper_model": "base",
    "vosk_model": "",
    "ocr": "auto",
    "capture_frames": True,
    "screenshot_changes": "normal",  # few | normal | many. How much of the picture must change for a new screenshot.
    "screenshot_gap": 0,  # seconds of video between two automatic screenshots
    "max_screenshots": 8,
    "destination": "markdown",
    "notes_dir": "",  # empty means Documents/JotAlong
    "obsidian_vault": "",
    "logseq_graph": "",
    "joplin_url": "http://127.0.0.1:41184",
    "joplin_token": "",
    "link_own_notes": True,  # Obsidian: list the person's own notes about the terms of a lesson
    "path_template": "Courses/{course}/{lesson} - {title}",
    "attachments_template": "Courses/{course}/Attachments",
    "template": "study",
    "note_length": "short",  # short | full
    "timestamps": False,
    "screenshot_size": "small",  # small | medium | original. How large they look in the notes app.
    "provider": "ollama",
    "provider_url": "http://127.0.0.1:11434",
    "provider_key": "",
    "model": "qwen3.5:4b",
    "vision_model": "",  # empty turns screenshot descriptions off
    "search_model": "",  # finds parts by their meaning. Empty means by words only.
    "allow_external": False,
    "plugin_settings": {},  # what plugins added, by "group.name". See plugins.py
    "plugin_secrets": {},
}
OLD_NAMES = ("LessonCairn", "AutoNotes")  # what the app was called in December 2026, newest first
PATHS = {"notes_dir", "obsidian_vault", "logseq_graph", "path_template", "attachments_template"}
FORMAT = "format"  # in the settings file: the version of JotAlong that it follows, as 5 for 0.5.0 and 6 for 0.5.1
SECRET_KEYS = {"joplin_token", "provider_key", "plugin_secrets"}
OF_PLUGINS = {"plugin_settings", "plugin_secrets"}  # not shown with the others, and changed with update_plugin


def data_dir() -> Path:
    path = Path(os.environ.get("JOTALONG_HOME") or user_data_dir("JotAlong", appauthor=False))
    if not path.exists() and "JOTALONG_HOME" not in os.environ:
        for name in OLD_NAMES:
            old = Path(user_data_dir(name, appauthor=False))
            if old.is_dir():
                path.parent.mkdir(parents=True, exist_ok=True)
                try:
                    old.rename(path)
                except OSError:  # the old version is still running
                    return old
                break
    path.mkdir(parents=True, exist_ok=True)
    return path


def _write_private(path: Path, text: str) -> None:
    tmp = path.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    tmp.replace(path)


class Config:
    def __init__(self, home: Path, overrides: dict[str, Any] | None = None) -> None:
        self.home = home
        self.path = home / "settings.json"
        self._lock = threading.Lock()
        self._base = {**DEFAULTS, **(overrides or {})}
        self._values: dict[str, Any] = {}
        if self.path.exists():
            try:
                stored = json.loads(self.path.read_text("utf-8"))
                self._values = {k: v for k, v in stored.items() if k in DEFAULTS}
                # A save stores all settings, so an old default in the file says nothing about what the person chose.
                if stored.get(FORMAT, 0) < 5:
                    self._values.pop("timestamps", None)
                if stored.get(FORMAT, 0) < 6:
                    self._values.pop("course_guides", None)
            except (ValueError, AttributeError):
                self.path.replace(self.path.with_suffix(".broken.json"))

    def all(self) -> dict[str, Any]:
        return {**self._base, **self._values}

    def __getitem__(self, key: str) -> Any:
        return self.all()[key]

    def public(self) -> dict[str, Any]:
        shown = {k: v for k, v in self.all().items() if k not in OF_PLUGINS}
        return {k: (HIDDEN if v else "") if k in SECRET_KEYS else v for k, v in shown.items()}

    def update(self, changes: dict[str, Any]) -> None:
        for key, value in changes.items():
            if key not in DEFAULTS or key in OF_PLUGINS:
                raise ValueError(f"unknown setting: {key}")
            if key == "note_length" and value not in ("short", "full"):
                raise ValueError("note_length must be short or full")
            if key == "screenshot_size" and value not in ("small", "medium", "original"):
                raise ValueError("screenshot_size must be small, medium or original")
            if key == "screenshot_changes" and value not in ("few", "normal", "many"):
                raise ValueError("screenshot_changes must be few, normal or many")
            if key == "screenshot_gap" and type(value) is int and not 0 <= value <= 600:
                raise ValueError("screenshot_gap must be between 0 and 600 seconds")
            if type(value) is not type(DEFAULTS[key]):
                raise ValueError(f"{key} must be {type(DEFAULTS[key]).__name__}")
        # "Copy as path" in Windows puts quotes around a path.
        changes = {k: v.strip().strip("\"'").strip() if k in PATHS else v for k, v in changes.items()}
        self._save({k: v for k, v in changes.items() if not (k in SECRET_KEYS and v == HIDDEN)})

    def _save(self, changes: dict[str, Any]) -> None:
        with self._lock:
            self._values.update(changes)
            _write_private(self.path, json.dumps({**self._values, FORMAT: 6}, indent=2, ensure_ascii=False))

    def update_plugin(self, group: str, name: str, changes: dict[str, Any]) -> None:
        """Change what a plugin added to the settings. A hidden secret that comes back unchanged stays as it is."""
        fields = {f.key: f for f in fields_of(load(group).get(name))}
        parts = {part: dict(self[part].get(f"{group}.{name}", {})) for part in OF_PLUGINS}
        for key, value in changes.items():
            if key not in fields:
                raise ValueError(f"unknown setting: {key}")
            if problem := fields[key].problem(value):
                raise ValueError(problem)
            if not (fields[key].secret and value == HIDDEN):
                parts["plugin_secrets" if fields[key].secret else "plugin_settings"][key] = value
        self._save({part: {**self[part], f"{group}.{name}": values} for part, values in parts.items()})

    @property
    def notes_dir(self) -> Path:
        return Path(self["notes_dir"]).expanduser() if self["notes_dir"] else default_notes_dir()


def default_notes_dir() -> Path:
    new, *old = (Path(user_documents_dir()) / name for name in ("JotAlong", *OLD_NAMES))
    if new.exists():
        return new
    return next((x for x in old if x.is_dir()), new)  # notes stay where the person knows them


def access_token(home: Path) -> str:
    path = home / "token"
    if not path.exists():
        _write_private(path, secrets.token_urlsafe(32))
    return path.read_text("utf-8").strip()
