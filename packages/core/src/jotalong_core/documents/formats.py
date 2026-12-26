"""The built-in file formats of a document: HTML, PDF, Markdown and a ZIP file with everything."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any

from ..exporters.base import ExportError, plain_callouts, safe_name
from ..lab import safe_path
from .base import Finished
from .html import page

WAIT = 120  # seconds for a browser to print


class _Format:
    name = label = suffix = ""

    def __init__(self, settings: dict[str, Any]) -> None:
        self.settings = settings

    @staticmethod
    def available() -> tuple[bool, str]:
        return True, ""


class HtmlFormat(_Format):
    name = "html"
    label = "Web page (HTML)"
    suffix = ".html"

    def write(self, document: Finished, target: Path) -> None:
        target.write_text(page(document), "utf-8", newline="\n")


def markdown(document: Finished, pictures: str = "") -> str:
    """Markdown for any program. Pictures are looked for in the folder `pictures`, or left out when there is none."""

    def picture(m: re.Match[str]) -> str:
        return f"![{m[1]}]({pictures}/{m[2]}.jpg)" if pictures and int(m[2]) in document.pictures else ""

    def lesson(m: re.Match[str]) -> str:
        known = document.lessons.get(int(m[2]))
        if not known or not known.url.startswith(("http://", "https://")):
            return m[1]
        return f"[{m[1]}]({known.url.replace('(', '%28').replace(')', '%29').replace(' ', '%20')})"

    text = re.sub(
        r"!\[([^\]]*)\]\(frame:(\d+)\)\n*", lambda m: f"{p}\n\n" if (p := picture(m)) else "", document.markdown
    )
    text = re.sub(r"\[((?:\\.|[^\]\\])*)\]\(lesson:(\d+)\)", lesson, text)
    return plain_callouts(text).rstrip() + "\n"


class MarkdownFormat(_Format):
    name = "markdown"
    label = "Markdown, without pictures"
    suffix = ".md"

    def write(self, document: Finished, target: Path) -> None:
        target.write_text(markdown(document), "utf-8", newline="\n")


class ZipFormat(_Format):
    name = "zip"
    label = "ZIP with Markdown, HTML, pictures and files"
    suffix = ".zip"

    def write(self, document: Finished, target: Path) -> None:
        name = safe_name(document.title)
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as out:
            out.writestr(f"{name}/{name}.md", markdown(document, "pictures"))
            out.writestr(f"{name}/{name}.html", page(document))
            for number, file in document.pictures.items():
                out.write(file, f"{name}/pictures/{number}.jpg", zipfile.ZIP_STORED)
            for path, text in {safe_path(p): t for p, t in document.files.items()}.items():
                out.writestr(f"{name}/files/{path}", text)


class PdfFormat(_Format):
    """Printed by a browser that is on this computer already, so that JotAlong needs no PDF library."""

    name = "pdf"
    label = "PDF"
    suffix = ".pdf"

    @staticmethod
    def available() -> tuple[bool, str]:
        if browser():
            return True, ""
        return False, "A PDF needs Edge, Chrome, Brave or Chromium on this computer. Print the HTML file instead."

    def write(self, document: Finished, target: Path) -> None:
        program = browser()
        if not program:
            raise ExportError(self.available()[1])
        problem = f"{Path(program).stem} did not print the PDF. Print the HTML file instead."
        # A profile of its own: the browser of the person is not touched, and none of its extensions run.
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            source, made = Path(folder) / "document.html", Path(folder) / "document.pdf"
            source.write_text(page(document), "utf-8")
            command = [
                *(program, "--headless", "--disable-gpu", "--no-first-run", "--disable-extensions"),
                *("--disable-background-networking", "--disable-component-update", "--no-pdf-header-footer"),
                # The page needs nothing from the internet, so the browser cannot look anything up either.
                *("--no-proxy-server", "--host-resolver-rules=MAP * ~NOTFOUND"),
                *(f"--user-data-dir={Path(folder) / 'profile'}", f"--print-to-pdf={made}"),
            ]
            if hasattr(os, "geteuid") and os.geteuid() == 0:
                command.append("--no-sandbox")  # it refuses to start for root otherwise. The page holds no script.
            hidden = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}
            try:
                subprocess.run([*command, source.as_uri()], capture_output=True, timeout=WAIT, check=False, **hidden)
            except (OSError, subprocess.TimeoutExpired) as error:
                raise ExportError(problem) from error
            if not made.is_file() or not made.stat().st_size:
                raise ExportError(problem)
            shutil.copyfile(made, target)


def browser() -> str:
    """A browser that can print, or nothing. JOTALONG_BROWSER names one that is somewhere else."""
    if chosen := os.environ.get("JOTALONG_BROWSER"):
        return chosen if Path(chosen).is_file() else ""
    places: list[Path] = []
    if sys.platform == "win32":
        for variable in ("ProgramFiles(x86)", "ProgramFiles", "LocalAppData"):
            if root := os.environ.get(variable):
                places += [
                    Path(root) / "Microsoft/Edge/Application/msedge.exe",
                    Path(root) / "Google/Chrome/Application/chrome.exe",
                    Path(root) / "BraveSoftware/Brave-Browser/Application/brave.exe",
                ]
    elif sys.platform == "darwin":
        roots = (Path("/Applications"), Path.home() / "Applications")
        for name in ("Google Chrome", "Brave Browser", "Microsoft Edge", "Chromium"):
            places += [root / f"{name}.app/Contents/MacOS/{name}" for root in roots]
    if found := next((p for p in places if p.is_file()), None):
        return str(found)
    names = ("google-chrome", "chromium", "chromium-browser", "brave-browser", "brave", "microsoft-edge")
    return next((p for n in names if (p := shutil.which(n))), "")
