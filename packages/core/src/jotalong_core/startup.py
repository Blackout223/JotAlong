"""A shortcut to open JotAlong, and starting it with the computer. Both only for this user, and only when asked.

They start the program that is installed already, without a window of its own. Nothing here needs an administrator.
"""

from __future__ import annotations

import base64
import os
import plistlib
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

NAME = "JotAlong"
PORT = 47600  # where the extension looks for JotAlong
AGENT = "io.github.jotalong"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
ICON = Path(__file__).parent / "web" / "icon.png"
MENU, LOGIN = "menu", "login"


class Startup:
    """`options` are what JotAlong was started with, such as another data folder."""

    def __init__(self, module: str, options: list[str], home: Path, port: int = PORT) -> None:
        self.module, self.options, self.home, self.port = module, options, home, port

    def command(self, what: str) -> list[str]:
        python = Path(sys.executable)
        if sys.platform == "win32" and (quiet := python.with_name("pythonw.exe")).is_file():
            python = quiet  # no black window
        out = [str(python), "-m", self.module, *self.options, "start"]
        out += ["--port", str(self.port)] if self.port != PORT else []
        return [*out, "--no-browser"] if what == LOGIN else out

    def state(self) -> dict[str, bool]:
        return {what: self._current(what) is not None for what in (MENU, LOGIN)}

    def set(self, what: str, wanted: bool) -> None:
        """Raises OSError when the system does not allow it."""
        if wanted:
            self._write(what)
        else:
            self._remove(what)

    def refresh(self) -> None:
        """Follow a change of the folder or the edition, for what the person has turned on."""
        for what in (MENU, LOGIN):
            if (now := self._current(what)) and now != self._stored(what):
                self._write(what)

    # One place for each system

    def _file(self, what: str) -> Path:
        user = Path.home()
        if sys.platform == "win32":
            return Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs" / f"{NAME}.lnk"
        if sys.platform == "darwin":
            if what == MENU:
                return user / "Applications" / f"{NAME}.app"
            return user / "Library/LaunchAgents" / f"{AGENT}.plist"
        if what == MENU:
            return Path(os.environ.get("XDG_DATA_HOME") or user / ".local/share") / "applications/jotalong.desktop"
        return Path(os.environ.get("XDG_CONFIG_HOME") or user / ".config") / "autostart/jotalong.desktop"

    def _stored(self, what: str) -> str:
        """What is written down for this command, to notice when it changed."""
        command = self.command(what)
        if sys.platform == "win32":
            return subprocess.list2cmdline(command)
        if sys.platform == "darwin":
            return _script(command) if what == MENU else plistlib.dumps(self._agent(command)).decode()
        return self._desktop(command)

    def _current(self, what: str) -> str | None:
        file = self._file(what)
        if sys.platform == "win32":
            if what == LOGIN:
                return _registered()
            note = self.home / "shortcut.txt"  # a .lnk file is not easy to read back
            return (note.read_text("utf-8") if note.is_file() else "?") if file.is_file() else None
        if sys.platform == "darwin" and what == MENU:
            file = file / "Contents/MacOS" / NAME
        return file.read_text("utf-8") if file.is_file() else None

    def _write(self, what: str) -> None:
        file, text = self._file(what), self._stored(what)
        if sys.platform == "win32":
            if what == LOGIN:
                return _register(text)
            _shortcut(file, self.command(what), self._icon())
            (self.home / "shortcut.txt").write_text(text, "utf-8")
            return None
        if sys.platform == "darwin" and what == MENU:
            about = {"CFBundleName": NAME, "CFBundleExecutable": NAME, "CFBundleIdentifier": AGENT, "LSUIElement": True}
            program = file / "Contents/MacOS" / NAME
            program.parent.mkdir(parents=True, exist_ok=True)
            (file / "Contents/Info.plist").write_bytes(plistlib.dumps({**about, "CFBundlePackageType": "APPL"}))
            program.write_text(text, "utf-8")
            program.chmod(0o755)
            return None
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, "utf-8")
        return None

    def _remove(self, what: str) -> None:
        if sys.platform == "win32" and what == LOGIN:
            return _register(None)
        file = self._file(what)
        if file.is_dir():
            shutil.rmtree(file)
        else:
            file.unlink(missing_ok=True)
        return None

    def _agent(self, command: list[str]) -> dict[str, object]:
        return {"Label": AGENT, "ProgramArguments": command, "RunAtLoad": True, "ProcessType": "Background"}

    def _desktop(self, command: list[str]) -> str:
        def quoted(part: str) -> str:  # the rules of the desktop entry specification
            for sign in ("\\", '"', "`", "$"):
                part = part.replace(sign, f"\\{sign}")
            return '"' + part.replace("%", "%%").replace("\\", "\\\\") + '"'

        line = " ".join(map(quoted, command))
        return (
            f"[Desktop Entry]\nType=Application\nName={NAME}\nComment=Notes from the videos you watch\n"
            f"Exec={line}\nIcon={ICON}\nTerminal=false\nCategories=Education;\n"
        )

    def _icon(self) -> Path | None:
        from PIL import Image

        target = self.home / "jotalong.ico"
        try:
            with Image.open(ICON) as image:
                image.save(target, sizes=[(16, 16), (32, 32), (48, 48), (128, 128)])
        except OSError:
            return None
        return target


def _script(command: list[str]) -> str:
    return f"#!/bin/sh\nexec {shlex.join(command)}\n"


def _shortcut(file: Path, command: list[str], icon: Path | None) -> None:
    """Windows has no other way to write a .lnk file without a further package."""

    def text(value: object) -> str:
        return "'" + str(value).replace("'", "''") + "'"

    file.parent.mkdir(parents=True, exist_ok=True)
    script = (
        f"$s = (New-Object -ComObject WScript.Shell).CreateShortcut({text(file)});"
        f"$s.TargetPath = {text(command[0])}; $s.Arguments = {text(subprocess.list2cmdline(command[1:]))};"
        f"$s.WorkingDirectory = {text(Path.home())};"
        + (f"$s.IconLocation = {text(icon)};" if icon else "")
        + "$s.Save()"
    )
    encoded = base64.b64encode(script.encode("utf-16-le")).decode()
    done = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
        capture_output=True,
        timeout=60,
        check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if done.returncode or not file.is_file():
        raise OSError(1, "Windows did not write the shortcut")


def _registered() -> str | None:
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            return str(winreg.QueryValueEx(key, NAME)[0])
    except FileNotFoundError:
        return None


def _register(command: str | None) -> None:
    import winreg

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
        if command is not None:
            winreg.SetValueEx(key, NAME, 0, winreg.REG_SZ, command)
        elif _registered() is not None:
            winreg.DeleteValue(key, NAME)
