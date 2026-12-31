"""What every exporter shares: naming, frontmatter and care for the person's own edits."""

from __future__ import annotations

import filecmp
import hashlib
import html
import re
import shutil
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol

from ..media import shown_size
from ..models import Frame, Lesson

END_MARK = "jotalong:end"
MY_NOTES = "## My notes"
MOVED = "moved"  # added to the hash that we remember of a note that the person moved
OLD_NAMES = {"lessoncairn": "LessonCairn", "autonotes": "AutoNotes"}  # in notes from before the app was renamed


@dataclass
class Bundle:
    lesson: Lesson
    markdown: str  # canonical Markdown, see render.py
    frames: dict[int, Frame]
    media: Path
    keywords: list[str] = field(default_factory=list)
    previous: dict[str, Any] | None = None  # the last export of this lesson to this destination
    lesson_name: Callable[[int], str] = lambda _: ""
    lesson_target: Callable[[int], str] = lambda _: ""  # where another lesson was exported to, or empty
    terms: list[str] = field(default_factory=list)  # what the lesson explains or uses, most important first
    ours: set[str] = field(default_factory=set)  # every file that JotAlong wrote to this destination


@dataclass
class Result:
    status: str  # written | unchanged | kept
    target: str
    digest: str
    message: str = ""
    open_url: str = ""


class ExportError(Exception):
    """A problem the person can fix. The message is shown to them as it is."""


class Exporter(Protocol):
    name: str
    label: str

    def __init__(self, settings: dict[str, Any], home: Path) -> None: ...
    def check(self) -> tuple[bool, str]: ...
    def export(self, bundle: Bundle, force: bool = False) -> Result: ...


_BAD = re.compile(r'[<>:"/\\|?*#^\[\]\x00-\x1f]')
_RESERVED = {"con", "prn", "aux", "nul", *(f"{d}{i}" for d in ("com", "lpt") for i in range(1, 10))}


def safe_name(text: str) -> str:
    """A file name that works on Windows, macOS, Linux and in Obsidian links."""
    text = re.sub(r"\s+", " ", _BAD.sub(" ", text)).strip(" .")
    text = text[:100].rstrip(" .")
    if text.split(".")[0].lower() in _RESERVED:
        text = f"_{text}"
    return text or "Untitled"


def note_template(template: str) -> str:
    """People may enter only a folder, such as "Study/Security+". Every note still needs a name of its own."""
    return template if re.search(r"\{(?:title|lesson)\}", template) else template.rstrip("/\\ ") + "/{title}"


def fill_template(template: str, lesson: Lesson, root: Path | None = None) -> list[str]:
    """Path parts for a lesson. A value can never add a folder of its own or climb out of the root.

    A folder that exists under `root` keeps its exact name, even with signs that JotAlong would not use itself.
    """
    number = f"Lesson {lesson.number:02d}" if lesson.number is not None else ""
    values = {
        "course": safe_name(lesson.course or "Unsorted"),
        "title": safe_name(lesson.title),
        "lesson": number,
        "platform": safe_name(lesson.platform),
        "date": lesson.created[:10] or datetime.now().strftime("%Y-%m-%d"),
    }
    parts = []
    for part in template.replace("\\", "/").split("/"):
        folder = part.strip()
        if root and folder.strip(".") and "{" not in folder and root.joinpath(*parts, folder).is_dir():
            parts.append(folder)
            continue
        filled = re.sub(r"\{(\w+)\}", lambda m: values.get(m.group(1), ""), part)
        filled = re.sub(r"^[\s\-–.]+|[\s\-–]+$", "", filled)  # "{lesson} - {title}" without a number
        if filled and filled not in (".", ".."):
            parts.append(safe_name(filled))
    return parts or [values["title"]]


def digest(text: str) -> str:
    normal = "\n".join(line.rstrip() for line in text.strip().splitlines())
    return hashlib.sha256(normal.encode()).hexdigest()


def frontmatter(bundle: Bundle) -> dict[str, Any]:
    lesson = bundle.lesson
    fields: dict[str, Any] = {
        "jotalong_id": hashlib.sha256(lesson.key.encode()).hexdigest()[:16],
        "title": lesson.title,
        "course": lesson.course,
        "lesson": lesson.number,
        "source": lesson.url,
        "platform": lesson.platform,
        "created": lesson.created[:10],
        "tags": ["jotalong", *(slug(k) for k in bundle.keywords[:5])],
    }
    return {k: v for k, v in fields.items() if v not in (None, "", [])}


def slug(text: str) -> str:
    text = re.sub(r"[^\w]+", "-", text.lower()).strip("-")
    return f"n{text}" if text.isdigit() else text


def yaml_block(key: str, value: Any) -> str:
    if isinstance(value, list):
        return f"{key}:\n" + "\n".join(f"  - {yaml_scalar(v)}" for v in dict.fromkeys(value) if v)
    return f"{key}: {yaml_scalar(value)}"


def yaml_scalar(value: Any) -> str:
    if isinstance(value, int):
        return str(value)
    text = str(value)
    if re.fullmatch(r"[A-Za-z][\w-]*|\d{4}-\d\d-\d\d", text) and text.lower() not in {
        "yes",
        "no",
        "true",
        "false",
        "null",
        "on",
        "off",
    }:  # noqa: E501
        return text
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ") + '"'


def _new_names(content: str) -> str:
    for name in OLD_NAMES:
        if END_MARK not in content:
            content = content.replace(f"{name}:end", END_MARK, 1)
    return content


def _generated(text: str, known: str) -> int:
    """How long the start of `text` is that has this digest, or 0. It ends where the person's own text begins."""
    size, running, started = 0, hashlib.sha256(), False
    blank = 0  # empty lines count only when something follows them, as in digest()
    for line in text.splitlines(keepends=True):
        size += len(line)
        if not line.strip():
            blank += 1
            continue
        running.update(((("\n" * (blank + 1)) + line.rstrip()) if started else line.strip()).encode())
        started, blank = True, 0
        if running.hexdigest() == known:
            return size
    return 0


def _split_bare(content: str, *known: str) -> tuple[dict[str, str], str, str]:
    """Like split_note, for a file without a mark. `known` are the digests of what may have been written last."""
    blocks, text, _ = split_note(content)
    for hashed in known:
        if hashed and (end := _generated(text, hashed)):
            return blocks, text[:end], text[end:]
    # It was changed. Should the person choose to replace it, what stands under "My notes" is theirs.
    body, heading, own = text.rpartition(f"\n{MY_NOTES}\n")
    return (blocks, body, f"{MY_NOTES}\n{own}") if heading else (blocks, text, "")


def split_note(content: str) -> tuple[dict[str, str], str, str]:
    """Split a file into frontmatter blocks, our text, and whatever the person wrote below the end mark."""
    content = _new_names(content.replace("\r\n", "\n"))
    blocks: dict[str, str] = {}
    match = re.match(r"---\n(.*?)\n---\n", content, re.S)
    if match:
        key = ""
        for line in match.group(1).split("\n"):
            if m := re.match(r"([\w-]+):", line):
                key = m.group(1)
                blocks[key] = line
            elif key:
                blocks[key] += "\n" + line
        content = content[match.end() :]
    for name in OLD_NAMES:
        blocks.pop(f"{name}_id", None)
    body, mark, own = content.partition(END_MARK)
    if not mark:
        return blocks, body, ""
    return blocks, body.rpartition("\n")[0], own.partition("\n")[2]


_FRAME = re.compile(r"!\[([^\]]*)\]\(frame:(\d+)\)")
_LESSON = re.compile(r"\[((?:\\.|[^\]\\])*)\]\(lesson:(\d+)\)")
_CALLOUT = re.compile(r"^> \[!\w+\][-+]? ?(.*)$", re.M)


def plain_callouts(text: str) -> str:
    return _CALLOUT.sub(lambda m: f"> **{m.group(1)}**\n>" if m.group(1) else ">", text)


_FOLD = re.compile(r"> \[!\w+\]- ?(.*)$")


def folds(text: str) -> str:
    """Callouts that open on a click, as HTML that Markdown viewers know. Its title is no Markdown any more."""
    out: list[str] = []
    lines = text.split("\n")
    fence, n = "", 0
    while n < len(lines):
        line = lines[n]
        n += 1
        if mark := re.match(r"`{3,}", line):
            if not fence:
                fence = mark[0]
            elif line.startswith(fence):
                fence = ""
        match = None if fence else _FOLD.match(line)
        if not match:
            out.append(line)
            continue
        body = []
        while n < len(lines) and lines[n].startswith(">"):
            body.append(re.sub(r"^> ?", "", lines[n]))
            n += 1
        title = re.sub(r"\\([\\<\[\]*#>+.\-])|\*\*", r"\1", match[1])
        title = re.sub(r"`([^`]+)`", r"<code>\1</code>", html.escape(title, quote=False))
        out += ["<details>", f"<summary>{title}</summary>", "", *body, "", "</details>"]
    return "\n".join(out)


_ABOUT = re.compile(r"^> \[!abstract\][-+]? About this (?:note|guide)\n(?:>.*(?:\n|$))*\n*", re.M)
_OUR_ID = re.compile(rf"^(?:jotalong|{'|'.join(OLD_NAMES)})_id:", re.M)
_OUR_TAGS = 6  # "jotalong" and up to five key terms, always at the start of the list


def _tag_list(block: str) -> list[str]:
    return [t.strip().strip("\"'") for t in re.findall(r"^\s+- (.+)$", block, re.M)]


def _tags_to_remove(old: str, own_fields: dict[str, str], ours: list[str]) -> bool:
    """Whether removing our tags could take one along that the person added, so that a backup is worth it."""
    if not _OUR_ID.search(old):
        return False
    return any(t not in ours for t in _tag_list(own_fields.get("tags", ""))[:_OUR_TAGS])


def _own_properties(old: str, own_fields: dict[str, str], fields: dict[str, Any]) -> dict[str, str]:
    """The properties that the person added. Ours are left out, also those that an older version wrote."""
    if not _OUR_ID.search(old):
        return own_fields
    kept = {k: v for k, v in own_fields.items() if k not in fields}
    added = [t for t in _tag_list(own_fields.get("tags", ""))[_OUR_TAGS:] if t not in fields["tags"]]
    if added:
        kept["tags"] = yaml_block("tags", added)
    # A value that was empty this time, such as a course that was removed, is still one of ours.
    return {k: v for k, v in kept.items() if k not in ("title", "course", "lesson", "source", "platform", "created")}


def without_about(text: str) -> str:
    return _ABOUT.sub("", text, count=1)


class FileExporter:
    """Writes one Markdown file per lesson under a root folder, next to its screenshots."""

    name = label = ""
    bare = False  # only the note itself: no properties, no box about the note and no line that ends it

    def __init__(self, settings: dict[str, Any], home: Path) -> None:
        self.settings, self.home = settings, home

    # Subclasses decide where and in which dialect.

    def root(self) -> Path:
        raise NotImplementedError

    def note_path(self, bundle: Bundle) -> Path:
        *folders, name = fill_template(note_template(self.settings["path_template"]), bundle.lesson, self.root())
        return self.root().joinpath(*folders, f"{name}.md")

    def attachments(self, bundle: Bundle) -> Path:
        root = self.root()
        return root.joinpath(*fill_template(self.settings["attachments_template"], bundle.lesson, root))

    def image(self, caption: str, file: Path, note: Path) -> str:
        raise NotImplementedError

    def size(self, file: Path) -> tuple[int, int] | None:
        return shown_size(file, self.settings.get("screenshot_size", "small"))

    def lesson_link(self, text: str, name: str, target: Path | None, note: Path) -> str:
        """A link to another lesson. `target` is its file, when it was exported before."""
        return text

    def body(self, text: str) -> str:
        return text

    def own_notes(self, bundle: Bundle, path: Path) -> str:
        """Links to notes that the person wrote about the same things."""
        return ""

    def end_line(self, note_id: str) -> str:
        return f"<!-- {END_MARK} Write below this line. JotAlong never changes it. -->"

    def open_url(self, path: Path) -> str:
        return ""

    def check(self) -> tuple[bool, str]:
        """Whether notes can be saved with these settings, and if not, what is wrong in words for the person."""
        for key, label in (("path_template", "Name of each note"), ("attachments_template", "Folder for screenshots")):
            if re.match(r"[A-Za-z]:|~", self.settings[key]) or self._below_root(self.settings[key]) is not None:
                return False, (
                    f"{label} must start inside {self.root()}, without the path to it."
                    f" For example {self.instead().get(key, 'Study/{title}')}"
                )
        return True, ""

    def _below_root(self, template: str) -> str | None:
        """The part of a whole path that comes after the root, or None when it does not start with the root."""
        root, given = (x.replace("\\", "/").rstrip("/") for x in (str(self.root()), template))
        inside = given.lower().startswith(f"{root.lower()}/")
        return given[len(root) :].strip("/") if inside else None

    def instead(self) -> dict[str, str]:
        """Settings that would work, when what was entered shows what was meant."""
        found = {k: self._below_root(self.settings[k]) for k in ("path_template", "attachments_template")}
        return {k: note_template(v) if k == "path_template" else v for k, v in found.items() if v}

    def example(self, lesson: Lesson) -> str:
        """Where the note of a lesson would go."""
        return str(self.note_path(Bundle(lesson, "", {}, self.home, [], None, str, str)))

    # Shared work

    def export(self, bundle: Bundle, force: bool = False) -> Result:
        ok, message = self.check()
        if not ok:
            raise ExportError(message)
        fields = frontmatter(bundle)
        note_id = fields["jotalong_id"]
        path = self._existing(bundle, note_id)
        wanted = self.note_path(bundle)
        previous, _, note = (bundle.previous or {}).get("hash", "").partition(":")
        # Once the person has moved a note it stays where it is, also the next time.
        moved = path not in (None, wanted) and (note == MOVED or str(path) != (bundle.previous or {}).get("target"))
        suffix = f":{MOVED}" if moved and bundle.previous else ""
        old = None
        if path is None:
            path = _free(wanted)
        else:
            old = path.read_text("utf-8")
            if not moved and self._renamed(bundle, path, wanted) and (_has_id(path, note_id) or _written(old, bundle)):
                path = path.rename(_free(_ready(wanted)))
        text = _ABOUT.sub("", self._links(bundle, path), count=1) if self.bare else self._links(bundle, path)
        body = self.body(text).strip() + self.own_notes(bundle, path)
        if old is not None:
            own_fields, old_body, own_text = (
                split_note(old) if END_MARK in _new_names(old) else _split_bare(old, previous, digest(body))
            )
            if digest(old_body) != previous and digest(old_body) != digest(body) and not force:
                message = f"You edited this note in {self.label}, so it was left as it is."
                return Result("kept", str(path), previous + suffix, message, self.open_url(path))
            lost = self.bare and _tags_to_remove(old, own_fields, fields["tags"])
            if force or lost:
                backup = _ready(self.home / "backups" / f"{datetime.now():%Y%m%d-%H%M%S}-{path.name}")
                shutil.copy2(path, backup)
        else:
            own_fields, own_text = {}, f"\n{MY_NOTES}\n\n"
        if self.bare:
            blocks = _own_properties(old or "", own_fields, fields)
        else:
            blocks = {k: yaml_block(k, v) for k, v in fields.items()}
            blocks.update({k: v for k, v in own_fields.items() if k not in fields or k == "tags"})
        head = "---\n" + "\n".join(blocks.values()) + "\n---\n\n" if blocks else ""
        if self.bare:
            own_text = own_text.lstrip("\n")
            content = f"{head}{body}\n\n{own_text}" if own_text else f"{head}{body}\n"
        else:
            content = f"{head}{body}\n\n{self.end_line(note_id)}\n{own_text}"
        status = "unchanged" if content == old else "written"
        if content != old:
            tmp = _ready(path).with_name(f".{path.name}.tmp")
            tmp.write_text(content, "utf-8", newline="\n")
            tmp.replace(path)
        return Result(status, str(path), digest(body) + suffix, "", self.open_url(path))

    def _renamed(self, bundle: Bundle, path: Path, wanted: Path) -> bool:
        """Follow a rename made in JotAlong, but leave a file alone that the person moved."""
        last = (bundle.previous or {}).get("target")
        return (
            path != wanted and last == str(path) and not re.fullmatch(re.escape(wanted.stem) + r" \(\d+\)", path.stem)
        )

    def _existing(self, bundle: Bundle, note_id: str) -> Path | None:
        root = self.root()
        last = Path((bundle.previous or {}).get("target") or self.note_path(bundle))
        candidates = [last] if last.is_relative_to(root) else []
        candidates.append(self.note_path(bundle))
        for path in candidates:
            if path.is_file() and _has_id(path, note_id):
                return path
        # A note without an id. What the file holds decides later whether it may be written to.
        known = bundle.previous and candidates[0] == last and last.is_file()
        if known and self.bare:
            return last
        if bundle.previous and root.is_dir():  # moved by hand, so look for it by its id or by its text
            for path in root.rglob("*.md"):
                if any(p.startswith(".") for p in path.relative_to(root).parts):
                    continue
                if _has_id(path, note_id) or self.bare and _written(_read(path), bundle):
                    return path
        return last if known else None

    def _links(self, bundle: Bundle, path: Path) -> str:
        def frame(match: re.Match[str]) -> str:
            shot = bundle.frames.get(int(match.group(2)))
            source = bundle.media / shot.path if shot else None
            if not source or not source.is_file():
                return ""
            name = (
                f"{fill_template('{course}', bundle.lesson)[0][:40]}-{shot.path.split('/')[0]}-{shot.id}{source.suffix}"
            )
            target = _ready(self.attachments(bundle) / safe_name(name).replace(" ", "-"))
            if target.exists() and not filecmp.cmp(source, target, shallow=False):
                # Numbers are used again after a lesson was deleted, so this picture belongs to an older note.
                target = target.with_stem(f"{target.stem}-{hashlib.sha256(source.read_bytes()).hexdigest()[:8]}")
            if not target.exists():
                shutil.copyfile(source, target)
            return self.image(match.group(1), target, path)

        text = _FRAME.sub(frame, bundle.markdown)

        def lesson(match: re.Match[str]) -> str:
            other = int(match.group(2))
            target = bundle.lesson_target(other)
            file = Path(target) if target and Path(target).is_file() else None
            return self.lesson_link(match.group(1), bundle.lesson_name(other), file, path)

        return _LESSON.sub(lesson, text)


def _read(path: Path) -> str:
    try:
        return path.read_text("utf-8", errors="replace")
    except OSError:
        return ""


def _has_id(path: Path, note_id: str) -> bool:
    return note_id in _read(path)


def _written(text: str, bundle: Bundle) -> bool:
    """Whether a file still starts with exactly what was written to it last time."""
    known = (bundle.previous or {}).get("hash", "").partition(":")[0]
    return bool(known and _generated(split_note(text)[1], known))


def _ready(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _free(path: Path) -> Path:
    candidate, n = path, 2
    while candidate.exists():
        candidate, n = path.with_stem(f"{path.stem} ({n})"), n + 1
    return candidate
