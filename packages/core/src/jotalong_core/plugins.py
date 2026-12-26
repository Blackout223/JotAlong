"""Plugin lookup through Python entry points.

A plugin is an installed package that declares an entry point in one of the groups below.
Nothing in JotAlong has to change to add one. See docs/development/plugins.md.
"""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import sys
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from functools import cache
from importlib import invalidate_caches
from importlib.metadata import distributions, entry_points
from pathlib import Path
from typing import Any, Protocol

from .models import Cue, LessonData, Note, OcrLine

log = logging.getLogger(__name__)
broken: dict[tuple[str, str], str] = {}  # why a plugin did not load, by group and name

HIDDEN = "••••••"  # stands for a secret that is there and not shown
GROUPS = ("engines", "providers", "transcribers", "ocr", "exporters", "documents", "formats")


@dataclass
class Setting:
    """One field that a plugin adds to the settings page, listed in its `settings_fields`.

    The type of `default` decides what is shown: text, a whole number, or a tick box for True and False.
    """

    key: str
    label: str
    default: str | int | bool = ""
    help: str = ""
    choices: list[str] = field(default_factory=list)  # a list to choose from, for text
    secret: bool = False  # hidden on the page, and never part of a backup

    def problem(self, value: Any) -> str:
        """Why this value cannot be used, or nothing."""
        if type(value) is not type(self.default):
            kind = {str: "text", int: "a whole number", bool: "true or false"}[type(self.default)]
            return f"{self.label} must be {kind}."
        if self.choices and value not in self.choices:
            return f"{self.label} must be one of: {', '.join(self.choices)}."
        return ""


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


class PluginError(Exception):
    """A plugin could not be added or removed. The text is for the person."""


def use_folder(home: Path) -> Path:
    """Plugins that a person added are in the data folder, so an update of JotAlong does not remove them.

    The folder comes last, so that nothing in it can stand in for a part of JotAlong or of what it uses.
    """
    folder = home.resolve() / "plugins"
    if str(folder) not in sys.path:
        sys.path.append(str(folder))
        load.cache_clear()
    return folder


def _uv(folder: Path, *words: str) -> None:
    program = os.environ.get("UV") or shutil.which("uv")
    if not program:
        raise PluginError(
            "This needs uv, which the start file of JotAlong installs. Use the start file for this command."
        )
    # UV_... settings of the project must not decide where a plugin goes.
    command = [program, "pip", words[0], "--quiet", "--python", sys.executable, "--target", str(folder), *words[1:]]
    done = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    if done.returncode:
        raise PluginError(done.stderr.strip() or "uv could not do this.")
    for name, module in list(sys.modules.items()):  # the next look must see the files of now
        if str(getattr(module, "__file__", None) or "").startswith(str(folder)):
            del sys.modules[name]
    invalidate_caches()
    load.cache_clear()


def added(folder: Path) -> dict[str, str]:
    """The packages in the folder that are plugins, with their versions."""
    return {
        d.name: d.version
        for d in distributions(path=[str(folder)])
        if any(e.group.removeprefix("jotalong.") in GROUPS for e in d.entry_points)
    }


def _packages(folder: Path) -> set[str]:
    return {d.name for d in distributions(path=[str(folder)])}


def add(folder: Path, wanted: str) -> list[str]:
    """Install a package from a folder, a file, an address or by its name. Gives the plugins that are new or newer."""
    before, packages = added(folder), _packages(folder)
    local = Path(wanted).expanduser()
    _uv(folder, "install", "--upgrade", *(["--reinstall", str(local.resolve())] if local.exists() else [wanted]))
    after = added(folder)
    if new := [n for n in after if after[n] != before.get(n)]:
        return new
    if extra := _packages(folder) - packages:  # nothing that JotAlong can use, so it does not stay
        _uv(folder, "uninstall", *sorted(extra))
        raise PluginError(f"{wanted} is no plugin for JotAlong, so it was not added.")
    return list(after) if local.exists() else []


def remove(folder: Path, name: str) -> None:
    if name not in added(folder):
        raise PluginError(f"There is no plugin called {name} that you added.")
    _uv(folder, "uninstall", name)


@cache
def load(group: str) -> dict[str, Any]:
    """Return {name: class} for a group. A broken plugin is logged and skipped."""
    if group not in GROUPS:
        raise ValueError(f"unknown plugin group: {group}")
    found = {}
    for ep in entry_points(group=f"jotalong.{group}"):
        try:
            found[ep.name] = ep.load()
            broken.pop((group, ep.name), None)
        except Exception as error:  # noqa: BLE001 - a plugin may fail in any way
            broken[group, ep.name] = f"{type(error).__name__}: {error}"
            log.warning("plugin %s in %s did not load. %s", ep.name, group, broken[group, ep.name])
    return found


def fields_of(cls: Any) -> list[Setting]:
    return list(getattr(cls, "settings_fields", []))


def settings_for(group: str, name: str, settings: Mapping[str, Any]) -> dict[str, Any]:
    """The settings that a plugin is made with: all of JotAlong's, and its own under "own"."""
    everything = dict(settings)
    stored = {
        **everything.get("plugin_settings", {}).get(f"{group}.{name}", {}),
        **everything.get("plugin_secrets", {}).get(f"{group}.{name}", {}),
    }
    own = {}
    for one in fields_of(load(group).get(name)):
        value = stored.get(one.key, one.default)
        own[one.key] = one.default if one.problem(value) else value
    return {**everything, "own": own}


def create(group: str, name: str, settings: Mapping[str, Any], *more: Any) -> Any:
    return _made(load(group)[name], group, name, settings, *more)


def create_picked(group: str, wanted: str, settings: Mapping[str, Any]) -> Any | None:
    """Like `pick`, and made with its settings."""
    cls = pick(group, wanted)
    return cls and _made(cls, group, next((n for n, c in load(group).items() if c is cls), ""), settings)


def _made(cls: Any, group: str, name: str, settings: Mapping[str, Any], *more: Any) -> Any:
    if group == "ocr" and not fields_of(cls):
        return cls()  # most readers need no settings, and were never given any
    return cls(settings_for(group, name, settings), *more)


def overview(settings: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Every plugin with the package it is from, for the settings page. Broken ones are listed with the reason."""
    out = []
    for group in GROUPS:
        found = load(group)
        for ep in sorted(entry_points(group=f"jotalong.{group}"), key=lambda x: x.name):
            cls = found.get(ep.name)
            usable = getattr(cls, "available", None)
            ok, message = (
                usable()
                if usable
                else (cls is not None, "" if cls else f"It did not load. {broken.get((group, ep.name), '')}")
            )
            own = settings_for(group, ep.name, settings)["own"]
            out.append(
                {
                    "group": group,
                    "name": ep.name,
                    "label": getattr(cls, "label", ep.name),
                    "package": ep.dist.name if ep.dist else "",
                    "version": ep.dist.version if ep.dist else "",
                    "built_in": bool(ep.dist and ep.dist.name in ("jotalong-core", "jotalong-basic", "jotalong-ai")),
                    "ready": ok,
                    "message": message,
                    "fields": [
                        asdict(f) | {"value": HIDDEN if f.secret and own[f.key] else own[f.key]} for f in fields_of(cls)
                    ],
                }
            )
    return out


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
