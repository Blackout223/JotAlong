"""Obsidian: writes straight into a vault, so no Obsidian plugin is needed and it may be closed."""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import quote

from .base import FileExporter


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
    bare = True

    def root(self) -> Path:
        return Path(self.settings["obsidian_vault"]).expanduser()

    def check(self) -> tuple[bool, str]:
        if not self.settings["obsidian_vault"]:
            return False, "Choose your Obsidian vault in settings."
        if self._vault_above():
            better = self.instead()
            return False, (
                f"That is a folder inside your vault. Enter {better['obsidian_vault']} as the vault,"
                f" and {better['path_template']} as the name of each note."
            )
        if not (self.root() / ".obsidian").is_dir():
            return False, "That folder is not an Obsidian vault. Pick the folder that Obsidian opens."
        return super().check()

    def _vault_above(self) -> Path | None:
        """The vault, when a folder inside it was entered."""
        if (self.root() / ".obsidian").is_dir():
            return None
        return next((p for p in self.root().parents if (p / ".obsidian").is_dir()), None)

    def instead(self) -> dict[str, str]:
        vault = self._vault_above()
        if not vault:
            return super().instead()
        folder = self.root().relative_to(vault).as_posix()
        return {
            "obsidian_vault": str(vault),
            "path_template": f"{folder}/{{title}}",
            "attachments_template": f"{folder}/Attachments",
        }

    def image(self, caption: str, file: Path, note: Path) -> str:
        return f"![[{self._link(file)}|{caption}]]"

    def _link(self, file: Path, name: str = "") -> str:
        """The path in the vault, or only the name if the path holds a sign that ends a link. Obsidian finds both."""
        path = file.relative_to(self.root()).as_posix()
        return (name or file.name) if re.search(r"[#^|\[\]]", path) else path

    def lesson_link(self, text: str, name: str, target: Path | None, note: Path) -> str:
        """With the path, because every course can have a lesson called Introduction."""
        if target and target.is_relative_to(self.root()):
            name = self._link(target.with_name(target.stem), target.stem)
        shown = re.sub(r"\\(.)", r"\1", text).translate(str.maketrans("[]|", "()/"))
        return f"[[{name}|{shown}]]" if name else text

    def open_url(self, path: Path) -> str:
        file = path.relative_to(self.root()).with_suffix("").as_posix()
        return f"obsidian://open?vault={quote(self.root().name)}&file={quote(file, safe='')}"
