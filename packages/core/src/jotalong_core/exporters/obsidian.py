"""Obsidian: writes straight into a vault, so no Obsidian plugin is needed and it may be closed."""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import quote

from ..course import term_key
from .base import Bundle, FileExporter

MAX_OWN = 8


_IN_LINK = str.maketrans("[]|", "()/")  # signs that would end a link


_FENCED = re.compile(r"^(> )?(`{3,}).*\n(?:.*\n)*?(?:> )?\2$", re.M)
_BROKEN = (
    "\n\n*An invisible sign was added inside each \\<% here, because the Templater plugin could run it. Copy this code"
    " from JotAlong instead.*"
)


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

    def body(self, text: str) -> str:
        """Break up "<%". The Templater plugin runs what follows it in every new note, also inside code."""
        text = _FENCED.sub(lambda m: m[0] + (_BROKEN if "<%" in m[0] else ""), text)
        return text.replace("<%", "<\u2060%")

    def image(self, caption: str, file: Path, note: Path) -> str:
        # Obsidian takes a number after the line as the width in pixels.
        size = self.size(file)
        return f"![[{self._link(file)}|{size[0] if size else caption}]]"

    def _link(self, file: Path, name: str = "") -> str:
        """The path in the vault, or only the name if the path holds a sign that ends a link. Obsidian finds both."""
        path = file.relative_to(self.root()).as_posix()
        return (name or file.name) if re.search(r"[#^|\[\]]", path) else path

    def lesson_link(self, text: str, name: str, target: Path | None, note: Path) -> str:
        """With the path, because every course can have a lesson called Introduction."""
        if target and target.is_relative_to(self.root()):
            name = self._link(target.with_name(target.stem), target.stem)
        shown = re.sub(r"\\(.)", r"\1", text).translate(_IN_LINK)
        return f"[[{name}|{shown}]]" if name else text

    def own_notes(self, bundle: Bundle, path: Path) -> str:
        """Links to notes in the vault that are named after a term of this lesson. Those notes are never changed."""
        wanted = list(dict.fromkeys(k for t in bundle.terms if len(k := term_key(t)) > 1))
        if not wanted or not self.settings.get("link_own_notes", True):
            return ""
        found: dict[str, list[Path]] = {}
        for folder, inside, files in os.walk(self.root()):
            # Hidden folders hold settings and deleted notes. A template is not a note about anything.
            inside[:] = [d for d in inside if not d.startswith(".") and "template" not in d.lower()]
            for name in files:
                file = Path(folder, name)
                if file.suffix.lower() == ".md" and file != path and str(file) not in bundle.ours:
                    found.setdefault(term_key(file.stem), []).append(file)
        files = [f for key in wanted for f in sorted(found.get(key, []))][:MAX_OWN]
        if not files:
            return ""
        links = [f"- [[{self._link(f.with_suffix(''), f.stem)}|{f.stem.translate(_IN_LINK)}]]" for f in files]
        return "\n\n## Your own notes on this\n\n" + "\n".join(links)

    def open_url(self, path: Path) -> str:
        file = path.relative_to(self.root()).with_suffix("").as_posix()
        return f"obsidian://open?vault={quote(self.root().name)}&file={quote(file, safe='')}"
