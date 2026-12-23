"""Obsidian: writes straight into a vault, so no Obsidian plugin is needed and it may be closed."""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import quote

from .base import END_MARK, FileExporter


def find_vaults() -> list[str]:
    """Vault folders that Obsidian itself remembers on this computer."""
    home = Path.home()
    if sys.platform == "darwin":
        places = [home / "Library/Application Support/obsidian"]
    elif sys.platform == "win32":
        places = [Path(os.environ.get("APPDATA", home)) / "obsidian"]
    else:
        config = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config")
        places = [
            config / "obsidian",
            home / ".var/app/md.obsidian.Obsidian/config/obsidian",
            home / "snap/obsidian/current/.config/obsidian",
        ]
    vaults: list[str] = []
    for place in places:
        try:
            known = json.loads((place / "obsidian.json").read_text("utf-8"))["vaults"]
            vaults += [v["path"] for v in known.values() if Path(v["path"]).is_dir()]
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
    return list(dict.fromkeys(vaults))


class ObsidianExporter(FileExporter):
    name = "obsidian"
    label = "Obsidian"

    def root(self) -> Path:
        return Path(self.settings["obsidian_vault"]).expanduser()

    def check(self) -> tuple[bool, str]:
        if not self.settings["obsidian_vault"]:
            return False, "Choose your Obsidian vault in settings."
        if not (self.root() / ".obsidian").is_dir():
            return False, "That folder is not an Obsidian vault. Pick the folder that Obsidian opens."
        return True, ""

    def image(self, caption: str, file: Path, note: Path) -> str:
        return f"![[{file.relative_to(self.root()).as_posix()}|{caption}]]"

    def lesson_link(self, text: str, name: str, target: Path | None, note: Path) -> str:
        """With the path, because every course can have a lesson called Introduction."""
        if target and target.is_relative_to(self.root()):
            name = target.relative_to(self.root()).with_suffix("").as_posix()
        shown = re.sub(r"\\(.)", r"\1", text).translate(str.maketrans("[]|", "()/"))
        return f"[[{name}|{shown}]]" if name else text

    def end_line(self) -> str:
        return f"%% {END_MARK} Write below this line. LessonCairn never changes it. %%"

    def open_url(self, path: Path) -> str:
        file = path.relative_to(self.root()).with_suffix("").as_posix()
        return f"obsidian://open?vault={quote(self.root().name)}&file={quote(file, safe='')}"
