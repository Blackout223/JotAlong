"""Entry point of the model-free edition."""

from __future__ import annotations

import sys

from lessoncairn_core.cli import run


def main() -> None:
    sys.exit(run("lessoncairn", "Model-free edition", {"engine": "rules"}, allow_ai=False))
