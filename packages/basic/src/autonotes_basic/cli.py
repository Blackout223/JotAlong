"""Entry point of the model-free edition."""

from __future__ import annotations

import sys

from autonotes_core.cli import run


def main() -> None:
    sys.exit(run("autonotes", "Model-free edition", {"engine": "rules"}, allow_ai=False))
