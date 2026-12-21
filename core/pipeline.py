"""Dictation processing independent of the desktop, clipboard and microphone."""
from dataclasses import dataclass

from config import config
from core.ai_refiner import ai_refiner, TranslationError
from core.languages import LANGUAGES


@dataclass(frozen=True)
class Transcript:
    raw_text: str
    refined_text: str
    language: str
    output_language: str
    mode_key: str
    mode_name: str
    duration_sec: float
    model_name: str
    warning: str = ""


def process_audio(transcriber, audio, duration, *, mode=None, target=None):
    if not len(audio) or duration < config.get("min_recording_duration", 0.4):
        return None
    mode = mode or config.get("current_mode", "smart")
    target = target or config.get("translation_target", "en")
    model = config.get("whisper_model", "medium")
    raw, language, _ = transcriber.transcribe(audio)
    if not raw.strip():
        return None
    name = config.mode_info(mode).get("name", mode)
    output = language
    warning = ""
    try:
        text = ai_refiner.refine(raw, language, mode_key=mode, target=target)
        if mode == "translate":
            output = target
            name = "Translate to " + LANGUAGES[target]
    except TranslationError as exc:
        text, warning, name = raw, str(exc), "Original (translation failed)"
    return Transcript(raw, text or raw, language, output, mode, name, duration, model, warning)
