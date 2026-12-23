import wave
from types import SimpleNamespace

import pytest
from lessoncairn_core.speech import whisper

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

    monkeypatch.setattr(whisper, "_model", lambda name: Model())
    cues = whisper.WhisperTranscriber({}).transcribe(write(tmp_path / "a.wav"), "en-GB")
    assert [c.text for c in cues] == ["Pods are small."]
    assert heard["language"] == "en"
    assert len(heard["sound"]) == 16000 and heard["sound"][0] == 0.5


def test_whisper_refuses_sound_it_would_misread(tmp_path):
    with pytest.raises(ValueError, match="16 kHz"):
        whisper._samples(write(tmp_path / "a.wav", rate=48000))
