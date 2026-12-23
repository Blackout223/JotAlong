"""Version B with a real local model. Set LESSONCAIRN_TEST_MODEL to choose which."""

import os

import pytest
from lessoncairn_ai.engine import AiEngine
from lessoncairn_ai.providers import OllamaProvider, OpenAiCompatibleProvider
from lessoncairn_core.config import DEFAULTS
from lessoncairn_core.models import Lesson, LessonData
from lessoncairn_core.timeline import parse_subtitles

pytestmark = pytest.mark.ollama
SETTINGS = {**DEFAULTS, "model": os.environ.get("LESSONCAIRN_TEST_MODEL", "qwen3.5:4b")}
TEXT = """WEBVTT

00:00.000 --> 00:06.000
In this lesson we're going to learn what a virtual environment is.

00:06.000 --> 00:14.000
A virtual environment is an isolated folder that holds its own Python interpreter and packages.

00:14.000 --> 00:22.000
Never install packages into the system interpreter, because the operating system depends on it.

00:22.000 --> 00:30.000
For example, on Ubuntu many desktop tools are written in Python, and you could break them.
"""


@pytest.mark.parametrize("provider", [OllamaProvider, OpenAiCompatibleProvider])
def test_provider_follows_a_schema(provider):
    service = provider(SETTINGS)
    ok, message = service.check()
    if not ok:
        pytest.skip(message)
    schema = {"type": "object", "properties": {"sum": {"type": "integer"}}, "required": ["sum"]}
    assert service.ask("You are a calculator.", "Add 2 and 3.", schema) == {"sum": 5}


def test_a_note_from_a_real_model():
    ok, message = OllamaProvider(SETTINGS).check()
    if not ok:
        pytest.skip(message)
    note = AiEngine(SETTINGS).generate(LessonData(Lesson(1, "k", "", "Virtual environments"), parse_subtitles(TEXT)))
    assert note.engine.startswith("ai:")
    assert any("virtual environment" in c.term.lower() for c in note.concepts)
    assert all(q.answer and q.t is not None for q in note.questions)
