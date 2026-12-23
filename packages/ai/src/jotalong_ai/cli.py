"""Entry point of the AI edition."""

from __future__ import annotations

import sys

from jotalong_core.cli import run


def main() -> None:
    sys.exit(run("jotalong-ai", "With AI", {"engine": "ai"}, allow_ai=True))
