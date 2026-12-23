from __future__ import annotations

import contextlib
import http.server
import os
import re
import shutil
import socket
import sys
import threading
import time
from pathlib import Path

import pytest
import uvicorn

FIXTURES = Path(__file__).parent / "fixtures"
sys.path.insert(0, str(FIXTURES))

from lessoncairn_core.config import Config  # noqa: E402
from lessoncairn_core.pipeline import Pipeline  # noqa: E402
from lessoncairn_core.storage import Store  # noqa: E402


@pytest.fixture(scope="session")
def lesson_media() -> tuple[Path, Path]:
    """The spoken test lesson as (video, subtitles). Built once and then kept."""
    if not (shutil.which("espeak-ng") and shutil.which("ffmpeg")):
        pytest.skip("needs espeak-ng and ffmpeg to build the test video")
    import make_video

    return make_video.build(Path(os.environ.get("LESSONCAIRN_TEST_MEDIA", Path(__file__).parent / ".media")))


class App:
    """The application without its web server."""

    def __init__(self, home: Path, **settings) -> None:
        self.home = home
        self.config = Config(home)
        self.config.update({"notes_dir": str(home / "notes"), "speech": "off", **settings})
        self.store = Store(home)
        self.pipeline = Pipeline(self.store, self.config)

    def lesson(self, **info) -> int:
        base = {"key": "demo:1", "url": "https://learn.test/lesson/1", "title": "Services", "course": "Kubernetes"}
        return self.store.open_lesson({**base, **info})

    def notes(self) -> list[Path]:
        return sorted((self.home / "notes").rglob("*.md"))


@pytest.fixture
def app(tmp_path: Path) -> App:
    return App(tmp_path)


@pytest.fixture
def make_app(tmp_path: Path):
    return lambda **settings: App(tmp_path, **settings)


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def live(tmp_path: Path):
    """The real server on a real port, as (address, token, pipeline)."""
    from lessoncairn_core.config import access_token
    from lessoncairn_core.server import create_app

    port = free_port()
    Config(tmp_path).update({"notes_dir": str(tmp_path / "notes"), "speech": "off"})
    application = create_app(tmp_path, "Test edition", port)
    server = uvicorn.Server(uvicorn.Config(application, host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.02)
    yield f"http://127.0.0.1:{port}", access_token(tmp_path), application.state.pipeline
    server.should_exit = True
    thread.join(timeout=5)


class _Site(http.server.SimpleHTTPRequestHandler):
    """Static files with byte ranges, which browsers need for seeking."""

    pages: dict[str, tuple[str, bytes]] = {}

    def log_message(self, *_) -> None: ...

    def do_GET(self) -> None:
        kind, data = self.pages.get(self.path.split("?")[0], ("", b""))
        if not kind:
            return self.send_error(404)
        start, end, status = 0, len(data) - 1, 200
        if match := re.match(r"bytes=(\d+)-(\d*)", self.headers.get("Range", "")):
            start, status = int(match[1]), 206
            end = min(int(match[2] or end), end)
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{len(data)}")
        self.end_headers()
        with contextlib.suppress(BrokenPipeError, ConnectionResetError):
            self.wfile.write(data[start : end + 1])


@pytest.fixture
def site():
    """A small web server. Yields (port, pages), where pages maps a path to (content type, bytes)."""
    handler = type("Site", (_Site,), {"pages": {}})
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server.server_port, handler.pages
    server.shutdown()
