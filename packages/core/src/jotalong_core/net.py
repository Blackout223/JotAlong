"""The only place that opens network connections, so what may be contacted is easy to check."""

from __future__ import annotations

import ipaddress
import json
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterator
from typing import Any


class HttpError(Exception):
    def __init__(self, status: int, body: str) -> None:
        super().__init__(f"HTTP {status}")
        self.status, self.body = status, body


def is_local(url: str) -> bool:
    """True when the address is this computer."""
    host = urllib.parse.urlsplit(url).hostname or ""
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_: Any) -> None:
        return None  # a local service must not be able to send lesson text elsewhere


def call(method: str, url: str, body: Any = None, headers: dict[str, str] | None = None, timeout: float = 30) -> Any:
    """Send JSON, or bytes with your own Content-Type, and return the decoded JSON answer.

    Raises HttpError for an error answer and OSError when nothing answers.
    """
    try:
        with _open(method, url, body, headers, timeout) as response:
            raw = response.read()
    except urllib.error.HTTPError as error:
        raise HttpError(error.code, error.read(2000).decode("utf-8", "replace")) from None
    return json.loads(raw) if raw else {}


def stream(method: str, url: str, body: Any, headers: dict[str, str] | None, timeout: float) -> Iterator[Any]:
    """Like `call`, for an answer that comes as one JSON object on each line."""
    try:
        with _open(method, url, body, headers, timeout) as response:
            for line in response:
                if line.strip():
                    yield json.loads(line)
    except urllib.error.HTTPError as error:
        raise HttpError(error.code, error.read(2000).decode("utf-8", "replace")) from None


def _open(method: str, url: str, body: Any, headers: dict[str, str] | None, timeout: float) -> Any:
    if urllib.parse.urlsplit(url).scheme not in ("http", "https"):
        raise ValueError("only http and https addresses are allowed")
    headers = dict(headers or {})
    if body is not None and not isinstance(body, bytes):
        body = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    handlers: list[Any] = [_NoRedirect()]
    if is_local(url):
        handlers.append(urllib.request.ProxyHandler({}))
    request = urllib.request.Request(url, body, headers, method=method)  # noqa: S310 - scheme checked above
    return urllib.request.build_opener(*handlers).open(request, timeout=timeout)
