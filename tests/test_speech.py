import wave
from types import SimpleNamespace

import pytest
from jotalong_core.speech import whisper

pytest.importorskip("numpy")


def write(path, rate=16000):
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(b"\x00\x40" * rate)
    return str(path)


def test_whisper_gets_samples_and_drops_doubtful_speech(tmp_path, monkeypatch):
    heard = {}

    class Model:
        def transcribe(self, sound, **options):
            heard.update(sound=sound, **options)
            return [
                SimpleNamespace(start=0, end=1, text=" Pods are small. ", no_speech_prob=0.1),
                SimpleNamespace(start=1, end=2, text="Thanks for watching!", no_speech_prob=0.9),
            ], None

    monkeypatch.setattr(whisper, "_model", lambda name, processor_only=False: Model())
    cues = whisper.WhisperTranscriber({}).transcribe(write(tmp_path / "a.wav"), "en-GB")
    assert [c.text for c in cues] == ["Pods are small."]
    assert heard["language"] == "en"
    assert len(heard["sound"]) == 16000 and heard["sound"][0] == 0.5


def test_whisper_refuses_sound_it_would_misread(tmp_path):
    with pytest.raises(ValueError, match="16 kHz"):
        whisper._samples(write(tmp_path / "a.wav", rate=48000))


def test_whisper_uses_the_processor_when_the_graphics_card_does_not_work(tmp_path, monkeypatch):
    """The missing file shows up while the words are read, not when the model is loaded."""
    asked = []

    class Model:
        def __init__(self, broken):
            self.broken = broken

        def transcribe(self, sound, **options):
            def words():
                if self.broken:
                    raise RuntimeError("Library cublas64_12.dll is not found or cannot be loaded")
                yield SimpleNamespace(start=0, end=1, text="Pods are small.", no_speech_prob=0.1)

            return words(), None

    def model(name, processor_only=False):
        asked.append(processor_only)
        return Model(broken=not processor_only)

    monkeypatch.setattr(whisper, "_model", model)
    monkeypatch.setattr(whisper, "_processor_only", False)
    path = write(tmp_path / "a.wav")
    for _ in range(2):
        assert [c.text for c in whisper.WhisperTranscriber({}).transcribe(path, "en")] == ["Pods are small."]
    assert asked == [False, True, True], "the graphics card is tried once"


def test_sound_that_failed_is_tried_again_after_a_restart(make_app, monkeypatch):
    from jotalong_core.models import Cue

    works = False

    class Engine:
        def transcribe(self, path, language):
            if not works:
                raise RuntimeError("Library cublas64_12.dll is not found")
            return [Cue(0, 9, "A Service gives a group of Pods one stable address inside the whole cluster. " * 4)]

    app = make_app()
    monkeypatch.setattr(app.pipeline, "transcriber", Engine)
    lesson = app.lesson()
    sound = app.home / "a.wav"
    write(sound)
    app.pipeline.add_audio(lesson, 0, 1, sound.read_bytes())
    app.pipeline.request_note(lesson)
    app.pipeline.drain()
    assert app.store.lesson(lesson).state == "failed"
    assert "cublas64_12.dll" in app.pipeline.status()["errors"][0]
    works = True
    app.pipeline.start()
    app.pipeline.stop()
    app.pipeline.drain()
    assert app.store.lesson(lesson).state == "done" and app.store.note(lesson)
