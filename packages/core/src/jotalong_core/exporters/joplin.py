"""Joplin, through the local API of its desktop app (Settings > Web Clipper)."""

from __future__ import annotations

import hashlib
import json
import re
import urllib.parse
import uuid
from pathlib import Path
from typing import Any

from ..media import shown_size
from ..net import HttpError, call, is_local
from .base import (
    _FRAME,
    _LESSON,
    END_MARK,
    OLD_NAMES,
    Bundle,
    ExportError,
    Result,
    digest,
    fill_template,
    note_template,
    plain_callouts,
)


class JoplinExporter:
    name = "joplin"
    label = "Joplin"

    def __init__(self, settings: dict[str, Any], home: Path) -> None:
        self.url = settings["joplin_url"].rstrip("/")
        self.token = settings["joplin_token"]
        self.template = settings["path_template"]
        self.screenshots = settings.get("screenshot_size", "small")

    def _call(self, method: str, path: str, body: Any = None, query: dict[str, Any] | None = None) -> Any:
        """Call the Joplin API. Returns None when the thing asked for does not exist."""
        address = f"{self.url}/{path}?{urllib.parse.urlencode({**(query or {}), 'token': self.token})}"
        headers = {}
        if isinstance(body, tuple):
            body, headers["Content-Type"] = body
        try:
            return call(method, address, body, headers)
        except HttpError as error:
            if error.status == 404:
                return None
            if error.status in (401, 403):
                raise ExportError("Joplin refused the token. Copy it again from its Web Clipper settings.") from None
            raise ExportError(f"Joplin answered with error {error.status}.") from None
        except OSError:
            raise ExportError("Joplin is not reachable. Open it and turn on the Web Clipper service.") from None

    def check(self) -> tuple[bool, str]:
        if not self.url.startswith("http://") or not is_local(self.url):
            return False, "The Joplin address must be on this computer."
        if not self.token:
            return False, "Paste the token from Joplin's Web Clipper settings."
        return True, ""

    def _folder(self, parts: list[str]) -> str:
        folders, page = [], 1
        while True:
            answer = self._call("GET", "folders", query={"page": page, "limit": 100}) or {}
            folders += answer.get("items", [])
            if not answer.get("has_more"):
                break
            page += 1
        parent = ""
        for part in parts:
            match = next((f for f in folders if f["title"] == part and (f.get("parent_id") or "") == parent), None)
            match = match or self._call("POST", "folders", {"title": part, "parent_id": parent})
            parent = match["id"]
        return parent

    def _resource(self, path: Path, key: str, title: str) -> str:
        rid = hashlib.md5(key.encode(), usedforsecurity=False).hexdigest()
        if self._call("GET", f"resources/{rid}") is None:
            edge = uuid.uuid4().hex
            props = json.dumps({"id": rid, "title": title})
            head = (
                f'--{edge}\r\nContent-Disposition: form-data; name="props"\r\n\r\n{props}\r\n--{edge}\r\n'
                f'Content-Disposition: form-data; name="data"; filename="{path.name}"\r\n'
                "Content-Type: application/octet-stream\r\n\r\n"
            )
            data = head.encode() + path.read_bytes() + f"\r\n--{edge}--\r\n".encode()
            made = self._call("POST", "resources", (data, f"multipart/form-data; boundary={edge}"))
            return (made or {}).get("id", rid)
        return rid

    def export(self, bundle: Bundle, force: bool = False) -> Result:
        ok, message = self.check()
        if not ok:
            raise ExportError(message)
        lesson = bundle.lesson
        # Joplin accepts an id chosen by us, so the same lesson can never become two notes.
        # The old name of the app stays in here, or every note would be created a second time.
        note_id = hashlib.md5(f"autonotes:{lesson.key}".encode(), usedforsecurity=False).hexdigest()
        *folders, title = fill_template(note_template(self.template), lesson)

        def frame(match: re.Match[str]) -> str:
            shot = bundle.frames.get(int(match.group(2)))
            if not shot or not (bundle.media / shot.path).is_file():
                return ""
            rid = self._resource(bundle.media / shot.path, f"{lesson.key}:{shot.path}", match.group(1))
            if size := shown_size(bundle.media / shot.path, self.screenshots):
                return f'<img src=":/{rid}" alt="{match.group(1)}" width="{size[0]}">'
            return f"![{match.group(1)}](:/{rid})"

        old = self._call("GET", f"notes/{note_id}", query={"fields": "id,body,deleted_time"})

        def other(match: re.Match[str]) -> str:
            found = re.search(r"openNote\?id=(\w{32})$", bundle.lesson_target(int(match.group(2))))
            return f"[{match.group(1)}](:/{found[1]})" if found else match.group(1)

        body = _LESSON.sub(other, _FRAME.sub(frame, plain_callouts(bundle.markdown))).strip()
        target = f"joplin://x-callback-url/openNote?id={note_id}"
        mark = f"<!-- {END_MARK} Write below this line. JotAlong never changes it. -->"
        own = "\n## My notes\n"
        if old:
            previous = (bundle.previous or {}).get("hash", "")
            text = old["body"]
            for key, name in OLD_NAMES.items():
                text = text.replace(f"<!-- {key}:end Write below this line. {name} never changes it. -->", mark, 1)
            current, found, rest = text.partition(mark)
            own = rest if found else ""
            if digest(current) not in (previous, digest(body)) and not force:
                return Result(
                    "kept", target, previous, "You edited this note in Joplin, so it was left as it is.", target
                )  # noqa: E501
        fields = {"title": title, "body": f"{body}\n\n{mark}{own}", "source_url": lesson.url}
        if old:
            self._call("PUT", f"notes/{note_id}", {**fields, "deleted_time": 0})
        else:
            self._call("POST", "notes", {**fields, "id": note_id, "parent_id": self._folder(folders)})
        return Result("written", target, digest(body), "", target)
