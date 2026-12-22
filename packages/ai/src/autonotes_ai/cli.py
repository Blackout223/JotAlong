"""Entry point of the AI edition."""

from __future__ import annotations

import sys

from autonotes_core.cli import run


def main() -> None:
    sys.exit(run("autonotes-ai", "AI edition", {"engine": "ai"}, allow_ai=True))
