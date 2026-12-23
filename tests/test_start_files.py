"""The files to double-click. uv and Ollama are stand-ins here; CI also runs the files for real."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="CI runs the Windows file in its own step")


@pytest.fixture
def folder(tmp_path):
    (tmp_path / "bin").mkdir()
    for name in ("start-on-linux.sh", "Start on Mac.command"):
        shutil.copy(ROOT / name, tmp_path / name)
    stand_in(tmp_path, "uv", 'echo "RAN $*"')
    return tmp_path


def stand_in(folder: Path, name: str, body: str) -> None:
    file = folder / "bin" / name
    file.write_text(f"#!/bin/sh\n{body}\n")
    file.chmod(0o755)


def start(folder: Path, typed: str, file: str = "start-on-linux.sh") -> str:
    env = {**os.environ, "HOME": str(folder), "PATH": f"{folder / 'bin'}:/usr/bin:/bin"}
    done = subprocess.run([folder / file, "doctor"], input=typed, text=True, capture_output=True, env=env, timeout=30)
    return done.stdout


def test_listening_is_off_until_chosen_and_then_remembered(folder):
    assert "whisper" not in start(folder, "1\n\n")
    assert "--extra ocr --extra whisper jotalong doctor" in start(folder, "1\ny\n")
    assert "--extra whisper" in start(folder, "\n\n")
    assert "whisper" not in start(folder, "1\nn\n")


def test_the_choice_is_remembered(folder):
    stand_in(folder, "ollama", "printf 'NAME ID\\nqwen3.5:4b abc\\n'")
    assert "RAN run --package jotalong-basic" in start(folder, "\n")
    assert "RAN run --package jotalong-ai" in start(folder, "2\n")
    assert "RAN run --package jotalong-ai" in start(folder, "\n", "Start on Mac.command")
    assert "jotalong doctor" in start(folder, "1\n")


@pytest.mark.skipif(bool(shutil.which("ollama", path="/usr/bin:/bin")), reason="Ollama is installed here")
def test_ai_without_ollama_says_what_to_install(folder):
    out = start(folder, "2\n\n\n")
    assert "ollama.com/download" in out
    assert "RAN" not in out


def test_a_model_is_downloaded_only_after_yes(folder):
    stand_in(folder, "ollama", 'echo "NAME ID"; [ "$1" = pull ] && echo "PULLED $2"; exit 0')
    assert "PULLED" not in start(folder, "2\n\nn\n\n")
    assert "PULLED qwen3.5:4b" in start(folder, "2\n\ny\n")
