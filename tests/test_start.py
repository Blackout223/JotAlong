"""Starts each edition as its own program, the way a person does."""

import subprocess
import sys
import time
import urllib.error
import urllib.request

import pytest


@pytest.mark.parametrize(
    ("module", "port", "name"),
    [("lessoncairn_basic.cli", 47611, "Model-free edition"), ("lessoncairn_ai.cli", 47612, "AI edition")],
)
def test_the_program_starts_and_shows_its_dashboard(tmp_path, module, port, name):
    code = f"from {module} import main; main()"
    options = ["--home", str(tmp_path / "home"), "start", "--no-browser", "--port", str(port)]
    log = tmp_path / "log.txt"
    with log.open("wb") as out:
        program = subprocess.Popen([sys.executable, "-u", "-c", code, *options], stdout=out, stderr=out)
        try:
            page = ""
            for _ in range(120):
                assert program.poll() is None, log.read_text("utf-8", errors="replace")
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=2) as response:
                        page = response.read().decode("utf-8")
                    break
                except (urllib.error.URLError, OSError):
                    time.sleep(0.5)
            assert "LessonCairn" in page
        finally:
            program.kill()
            program.wait()
    assert name in log.read_text("utf-8", errors="replace")
