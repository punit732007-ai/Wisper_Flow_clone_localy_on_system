from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np
import pytest

from config import config
from core.ai_refiner import ai_refiner, split_text
from core.audio_engine import AudioEngine
from core.hotkey_manager import HotkeyManager
from core.pipeline import process_audio
from core.transcriber import Transcriber


@pytest.fixture(autouse=True)
def isolated():
    with patch.dict(config._config, ai_backend="ollama", current_mode="direct"):
        yield


def test_translation_preserves_mode_and_source():
    model = Mock()
    model.transcribe.return_value = ("Good morning", "en", .96)
    with patch.object(ai_refiner, "_call_ollama", return_value="Buenos días") as call:
        result = process_audio(model, [1], 1, mode="translate", target="es")
    assert "Spanish" in call.call_args.args[0]
    assert result.refined_text == "Buenos días"
    assert result.language == "en" and result.output_language == "es"
    assert config.get("current_mode") == "direct"


def test_failure_keeps_whole_original():
    model = Mock()
    raw = "Hello. " * 90
    model.transcribe.return_value = (raw, "en", .98)
    with patch.object(ai_refiner, "_call_ollama", side_effect=["Bonjour", None]):
        result = process_audio(model, [1], 1, mode="translate", target="fr")
    assert result.warning and result.refined_text == raw
    assert result.output_language == "en"


def test_chunks():
    assert list(split_text("Yes. This is long.", 14)) == ["Yes.", "This is long."]
    assert list(split_text("abcde", 2)) == ["ab", "cd", "e"]


def test_short_recording():
    model = Mock()
    assert process_audio(model, [1], .01) is None
    model.transcribe.assert_not_called()


def test_cuda_retry_bounded():
    model = Transcriber()
    model._model = Mock()
    model._current_device = "cuda"
    model._current_model_name = "small"
    model._model.transcribe.side_effect = RuntimeError("CUDA error")
    with patch("core.transcriber.WhisperModel") as cpu, patch("core.transcriber._clear_warmup_cache"):
        cpu.return_value.transcribe.side_effect = RuntimeError("CUDA again")
        with pytest.raises(RuntimeError, match="again"):
            model.transcribe(np.ones(16))
        cpu.assert_called_once_with("small", device="cpu", compute_type="int8", local_files_only=True)


def test_whisper_spacing():
    model = Transcriber()
    model._model = Mock()
    model._model.transcribe.return_value = ([SimpleNamespace(text=t) for t in (" Hello", " world", "!")], None)
    assert model.transcribe(np.ones(16))[0] == "Hello world!"


@pytest.mark.parametrize("mode, count", [("toggle", 0), ("vad", 1)])
def test_silence_once(mode, count):
    engine = AudioEngine()
    engine._is_recording = True
    callback = Mock()
    engine._on_silence_stop = callback
    config.update(dict(recording_mode=mode, silence_duration=0), auto_save=False)
    for volume in (1, 0, 0, 0):
        engine._audio_callback(np.full((80, 1), volume, dtype="float32"), 80, None, None)
    assert callback.call_count == count


def test_repeat_does_not_toggle():
    toggle = Mock()
    manager = HotkeyManager(on_toggle_record=toggle)
    config.update(dict(recording_mode="toggle", hotkey="ctrl+space"), auto_save=False)
    with patch.object(manager, "_normalize_key", side_effect=lambda key: key):
        for key in ("ctrl", "space", "space", "x"):
            manager._handle_press(key)
    toggle.assert_called_once()


def test_failed_translation_never_pastes_or_speaks():
    from main import LocalWhisperApp

    app = LocalWhisperApp.__new__(LocalWhisperApp)
    app.transcriber = Mock()
    app.transcriber.transcribe.return_value = ("Original", "en", .9)
    app.hud = Mock()
    config.update(dict(ai_backend="none", read_aloud=True), auto_save=False)
    with patch("main.history_manager") as history, patch("main.paste_text") as paste, patch("main.speaker") as voice:
        app._pipeline_worker([1], 1, "translate", "fr")
    assert history.add_entry.call_args.kwargs["refined_text"] == "Original"
    paste.assert_not_called()
    voice.speak.assert_not_called()
    app.hud.schedule.assert_called_with(app._finish, "error")


def test_speech_uses_stdin_and_replaces_playback():
    import json
    from core.speech import Speaker

    speaker = Speaker()
    with patch("core.speech.subprocess.Popen") as launch:
        proc = launch.return_value
        proc.returncode = 0
        text = "नमस्ते ' $(example)"
        speaker.speak(text, "hi", wait=True)
        assert text not in str(launch.call_args)
        assert json.loads(proc.communicate.call_args.args[0])["text"] == text
        speaker._process = proc
        proc.poll.return_value = None
        speaker.stop()
        proc.terminate.assert_called_once()


def test_stale_silence_does_not_stop_new_session():
    from main import LocalWhisperApp

    app = LocalWhisperApp.__new__(LocalWhisperApp)
    app._session = 2
    app.stop_and_process = Mock()
    app._on_vad_silence(1)
    app.stop_and_process.assert_not_called()
