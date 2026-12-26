"""Which lessons may be sent to an AI service on another machine.

The setting `allow_external` permits such a service at all. On top of that the person is asked once for each course,
because one course may be public and the next one from their employer. A service on this computer needs no permission.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import urlsplit

from .net import is_local
from .storage import Store

WAITS = "Written Without AI for now."  # begins the message of a lesson that waits for an answer


def service(settings: dict[str, Any]) -> str:
    """The machine that lessons would be sent to, or nothing when they stay on this computer."""
    url = settings["provider_url"]
    if is_local(url) or not settings["allow_external"]:
        return ""  # without the setting, a provider refuses every other machine by itself
    return urlsplit(url).netloc.rpartition("@")[2].lower() or "unknown"


class Consent:
    """The answers for one set of settings."""

    def __init__(self, store: Store, settings: dict[str, Any]) -> None:
        self.store = store
        self.service = service(settings)
        self._known: dict[tuple[int | None, int | None], bool | None] = {}

    def answer(self, lesson_id: int | None = None, course_id: int | None = None) -> bool | None:
        """True, False, or None when the person was not asked yet."""
        if not self.service:
            return True
        if lesson_id is not None:
            course_id = self.store.course_of(lesson_id)
        about = (None if course_id else lesson_id, course_id)
        if about not in self._known:
            self._known[about] = self.store.consent(*about, self.service)
        return self._known[about]

    def why_not(self, answer: bool | None, what: str = "course") -> str:
        if answer is None:
            return f"JotAlong asks before it sends a {what} to {self.service}, and you have not answered yet."
        return f"You chose to keep this {what} on this computer, so nothing was sent to {self.service}."

    def to_dict(self, lesson_id: int | None = None, course_id: int | None = None) -> dict[str, Any] | None:
        """For the dashboard. Nothing when there is nothing to ask."""
        if not self.service:
            return None
        return {"service": self.service, "allowed": self.answer(lesson_id, course_id)}
