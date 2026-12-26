"""The AI models on this computer: which there are, and downloading one when the person presses the button.

The service that runs the models does the work. This file only asks it, through the provider that was chosen, so the
edition without AI never gets here.
"""

from __future__ import annotations

import os
import re
import sys
import threading
from typing import Any

from . import plugins
from .config import Config
from .pipeline import NoteError

NAME = re.compile(r"[\w][\w.:/-]{0,150}")


def memory() -> float:
    """Gigabytes of memory in this computer, or 0 when the system does not say."""
    try:
        if sys.platform == "win32":
            import ctypes

            class Status(ctypes.Structure):
                _fields_ = [
                    ("length", ctypes.c_ulong),
                    ("load", ctypes.c_ulong),
                    *(
                        (n, ctypes.c_ulonglong)
                        for n in ("total", "free", "page", "page_free", "own", "own_free", "more")
                    ),
                ]

            status = Status(length=ctypes.sizeof(Status))
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
            return round(status.total / 2**30, 1)
        return round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30, 1)
    except (OSError, ValueError, AttributeError):
        return 0.0


class Models:
    """One download at a time. It goes on when the page is closed, and stops with JotAlong."""

    def __init__(self, config: Config) -> None:
        self.config = config
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._state: dict[str, Any] = {"name": "", "running": False, "done": 0, "total": 0, "message": ""}

    def _service(self) -> Any:
        name = self.config["provider"]
        if name not in plugins.load("providers"):
            return None
        made = plugins.create("providers", name, self.config.all())
        return made if hasattr(made, "download") else None

    def _need(self) -> Any:
        if (service := self._service()) is None:
            raise NoteError("Models can only be managed here with Ollama. Choose it as the service first.")
        return service

    def overview(self) -> dict[str, Any]:
        service = self._service()
        out = {"possible": service is not None, "problem": "", "installed": [], "suggested": [], "memory": memory()}
        if service is not None:
            out["suggested"] = service.suggested
            try:
                out["installed"] = service.models()
            except NoteError as error:
                out["problem"] = str(error)
        with self._lock:
            return {**out, "download": dict(self._state)}

    def download(self, name: str) -> None:
        name = name.strip()
        if not NAME.fullmatch(name):
            raise NoteError("That is not the name of a model.")
        service = self._need()
        with self._lock:
            if self._state["running"]:
                raise NoteError(f"{self._state['name']} is being downloaded already.")
            self._state = {"name": name, "running": True, "done": 0, "total": 0, "message": ""}
        self._stop.clear()
        threading.Thread(target=self._work, args=(service, name), daemon=True, name="download").start()

    def download_now(self, name: str) -> int:
        """For the command line: wait for it, and show how far it is."""
        last = [-1]

        def progress(done: int, total: int) -> bool:
            percent = 100 * done // total if total else 0
            if percent != last[0]:
                last[0] = percent
                print(f"\r{name}: {percent}% of {total / 1e9:.1f} GB", end="", file=sys.stderr, flush=True)
            return True

        if not NAME.fullmatch(name):
            raise NoteError("That is not the name of a model.")
        self._need().download(name, progress)
        print(f"\n{name} is ready.", file=sys.stderr)
        return 0

    def _work(self, service: Any, name: str) -> None:
        def progress(done: int, total: int) -> bool:
            with self._lock:
                self._state.update(done=done, total=total)
            return not self._stop.is_set()

        try:
            finished = service.download(name, progress)
            message = f"{name} is ready." if finished else "Stopped. What was downloaded is used when you go on."
        except NoteError as error:
            message = str(error)
        except Exception as error:  # noqa: BLE001 - whatever went wrong, the page must not wait for ever
            message = f"The download failed: {type(error).__name__}"
        with self._lock:
            self._state.update(running=False, message=message)

    def stop(self) -> None:
        self._stop.set()

    def remove(self, name: str) -> None:
        self._need().remove(name)
