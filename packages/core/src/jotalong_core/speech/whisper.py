"""faster-whisper: accurate and punctuated. Downloads its model once, then works offline."""

from __future__ import annotations

import importlib.util
import logging
import wave
from functools import cache
from typing import Any

from ..models import Cue

log = logging.getLogger(__name__)
_processor_only = False


@cache
def _model(name: str, processor_only: bool = False) -> Any:
    from faster_whisper import WhisperModel

    if processor_only:
        return WhisperModel(name, device="cpu", compute_type="int8")
    return WhisperModel(name, device="auto", compute_type="auto")


def _samples(wav_path: str) -> Any:
    """The sound as Whisper wants it. Reading the file here avoids PyAV, which breaks between versions."""
    import numpy as np

    with wave.open(wav_path) as wav:
        if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) != (1, 2, 16000):
            raise ValueError("Whisper needs 16-bit mono sound at 16 kHz.")
        return np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2").astype("float32") / 32768


class WhisperTranscriber:
    name = "whisper"
    preference = 1  # chosen before Vosk when both are installed

    def __init__(self, settings: dict[str, Any]) -> None:
        self.model = settings.get("whisper_model") or "base"
        self.processor_only = bool(settings.get("processor_only"))

    @staticmethod
    def available() -> tuple[bool, str]:
        ok = importlib.util.find_spec("faster_whisper") is not None
        return ok, "" if ok else "Install the whisper extra to transcribe videos without captions."

    def transcribe(self, wav_path: str, language: str) -> list[Cue]:
        global _processor_only
        sound = _samples(wav_path)
        if not (_processor_only or self.processor_only):
            try:
                return self._listen(_model(self.model), sound, language)
            except RuntimeError as error:
                # Usually a graphics card whose own files (CUDA) are missing. That shows only on first use.
                log.warning("Speech recognition does not work this way, so it now uses the processor: %s", error)
        cues = self._listen(_model(self.model, processor_only=True), sound, language)
        _processor_only = True
        return cues

    @staticmethod
    def _listen(model: Any, sound: Any, language: str) -> list[Cue]:
        segments, _ = model.transcribe(
            sound,
            language=language.split("-")[0] or None,
            vad_filter=True,  # Whisper invents text during silence unless silence is removed
            condition_on_previous_text=False,
            beam_size=3,
        )
        return [Cue(s.start, s.end, s.text.strip(), "speech") for s in segments if s.no_speech_prob < 0.7]
