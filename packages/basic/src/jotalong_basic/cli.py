"""Entry point of the model-free edition."""

from __future__ import annotations

import sys

from jotalong_core.cli import run


def main() -> None:
    sys.exit(run("jotalong", "Without AI", {"engine": "rules"}, allow_ai=False))
