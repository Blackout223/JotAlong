"""Vosk: light enough for old laptops, but less accurate and without punctuation."""

from __future__ import annotations

import importlib.util
import json
import wave
from functools import cache
from pathlib import Path
from typing import Any

from ..models import Cue


@cache
def _model(path: str, language: str) -> Any:
    import vosk

    vosk.SetLogLevel(-1)
    return vosk.Model(path) if path else vosk.Model(lang=language)


class VoskTranscriber:
    name = "vosk"

    def __init__(self, settings: dict[str, Any]) -> None:
        self.path = settings.get("vosk_model") or ""

    @staticmethod
    def available() -> tuple[bool, str]:
        ok = importlib.util.find_spec("vosk") is not None
        return ok, "" if ok else "Install the vosk extra to transcribe videos without captions."

    def transcribe(self, wav_path: str, language: str) -> list[Cue]:
        import vosk

        if self.path and not Path(self.path).is_dir():
            raise FileNotFoundError("The Vosk model folder in settings does not exist.")
        lang = "en-us" if language.startswith("en") else language.split("-")[0]
        results = []
        with wave.open(wav_path) as wav:
            recogniser = vosk.KaldiRecognizer(_model(self.path, lang), wav.getframerate())
            recogniser.SetWords(True)
            while data := wav.readframes(8000):
                if recogniser.AcceptWaveform(data):
                    results.append(json.loads(recogniser.Result()))
            results.append(json.loads(recogniser.FinalResult()))
        return split_on_pauses([word for r in results for word in r.get("result", [])])


def split_on_pauses(words: list[dict[str, Any]], pause: float = 0.3) -> list[Cue]:
    """Vosk writes no punctuation, so the pauses between words are the only trace of sentences."""
    cues: list[Cue] = []
    for word in words:
        if cues and word["start"] - cues[-1].end < pause:
            cues[-1].text += f" {word['word']}"
            cues[-1].end = word["end"]
        else:
            cues.append(Cue(word["start"], word["end"], word["word"], "speech"))
    return cues
