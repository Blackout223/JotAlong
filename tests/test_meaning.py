"""Search by meaning, with a stand-in for the model. How well real models do is in docs/development/testing.md."""

import time

import pytest
from jotalong_ai.engine import AiEngine
from jotalong_ai.providers import OllamaProvider, OpenAiCompatibleProvider, ProviderError
from jotalong_core import ask, meaning, plugins
from jotalong_core.config import DEFAULTS
from jotalong_core.models import Cue
from jotalong_core.pipeline import NoteError
from test_study_more import TALK

SAME = {"tiniest": "smallest", "thing": "unit", "run": "deploy"}


def vector(text: str) -> list[float]:
    """Words as directions, where a few words mean the same."""
    out = [0.0] * 512
    for word in text.lower().replace("?", "").replace(".", "").split():
        out[sum(ord(c) * 31**i for i, c in enumerate(SAME.get(word, word))) % 512] += 1.0
    return out


@pytest.fixture
def learned(make_app, monkeypatch):
    app = make_app(engine="ai", search_model="fake")
    calls: list[tuple[list[str], bool]] = []

    def embed(self, texts, questions):
        calls.append((texts, questions))
        return [vector(t) for t in texts]

    monkeypatch.setattr(AiEngine, "embed", embed, raising=True)
    lesson = app.lesson()
    app.store.add_cues(lesson, [Cue(i * 6, i * 6 + 5, t) for i, t in enumerate(TALK)])
    app.config.update({"engine": "rules"})
    app.pipeline.request_note(lesson)
    app.pipeline.drain()
    assert not calls, "Without AI nothing is prepared"
    app.config.update({"engine": "ai"})
    app.pipeline.drain()
    return app, lesson, calls


def test_a_question_in_other_words_finds_the_lesson(learned):
    app, lesson, _ = learned
    question = "tiniest thing you can run?"
    assert ask.find(app.store, question) == []
    found, problem = app.pipeline.find(question)
    assert problem == "" and "smallest unit" in found[0].text and found[0].near and found[0].t is not None
    assert ask.answer(question, found) == [1]
    app.config.update({"engine": "rules"})
    assert app.pipeline.find(question) == ([], ""), "Without AI searches by words only"


def test_only_what_changed_is_read_again(learned):
    app, lesson, calls = learned
    calls.clear()
    app.pipeline.drain()
    assert calls == []
    time.sleep(1.1)  # a note's time has whole seconds
    app.store.add_cues(lesson, [Cue(300, 305, "A sidecar is a helper container that stands beside the main one.")])
    app.config.update({"engine": "rules"})
    app.pipeline.request_note(lesson)
    app.pipeline.drain()
    app.config.update({"engine": "ai"})
    app.pipeline.drain()
    texts = [t for part, _ in calls for t in part]
    assert texts and all("sidecar" in t for t in texts), texts
    app.store.delete_lesson(lesson)
    assert app.store.rows("SELECT * FROM vectors") == []


def test_a_model_that_is_away_leaves_the_search_by_words(learned, monkeypatch):
    app, *_ = learned

    def away(self, texts, questions):
        raise NoteError("No AI service answers.")

    monkeypatch.setattr(AiEngine, "embed", away)
    found, problem = app.pipeline.find("What is a Pod?")
    assert found and problem == "No AI service answers."
    app.config.update({"search_model": "another"})
    app.pipeline.drain()  # does not try for ever
    assert app.pipeline.meaning_problem == "No AI service answers."


def test_nothing_close_is_nothing_found(learned):
    app, *_ = learned
    near = app.pipeline.meaning().near("sourdough")
    assert near == {}
    assert meaning.key("a") != meaning.key("b")


def test_transcripts_are_never_sent_away_for_the_search():
    settings = {**DEFAULTS, "provider_url": "https://ai.example.com", "allow_external": True, "search_model": "x"}
    with pytest.raises(ProviderError, match="on this computer"):
        AiEngine(settings).embed(["text"], False)


def test_what_the_two_kinds_of_service_are_asked(monkeypatch):
    sent = []

    def call(self, method, path, body=None, timeout=0):
        sent.append((path, body))
        if path == "/api/embed":
            return {"embeddings": [[1.0]]}
        return {"data": [{"index": 1, "embedding": [2.0]}, {"index": 0, "embedding": [1.0]}]}

    for provider in (OllamaProvider, OpenAiCompatibleProvider):
        monkeypatch.setattr(provider, "_call", call)
    real = plugins.load
    monkeypatch.setattr(plugins, "load", lambda g: {"ollama": OllamaProvider} if g == "providers" else real(g))
    engine = AiEngine({**DEFAULTS, "search_model": "embeddinggemma:300m"})
    assert engine.embed(["a pod?"], True) == [[1.0]]
    assert sent[-1] == (
        "/api/embed",
        {"model": "embeddinggemma:300m", "input": ["task: search result | query: a pod?"]},
    )
    assert OpenAiCompatibleProvider({**DEFAULTS}).embed(["a", "b"], "m") == [[1.0], [2.0]]
    assert sent[-1][0] == "/embeddings"
