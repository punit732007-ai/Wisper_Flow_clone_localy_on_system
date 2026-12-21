import io
import wave
from unittest.mock import patch, Mock

import numpy as np
import pytest

from config import ConfigManager, config
from core.online_dictation import OnlineDictation, PROVIDERS
from core.pipeline import process_audio
from core.windows_dictation import WindowsDictation, RecognitionError, wav_bytes
from main import make_transcriber
from ui.materials import surface
from ui.theme_engine import BUILTIN_THEMES
from ui.theme_applicator import _build_hud_states
from ui.floating_hud import HUD_LAYOUTS


@pytest.fixture(autouse=True)
def isolate(monkeypatch):
    for provider in PROVIDERS:
        monkeypatch.delenv(provider.upper() + "_API_KEY", raising=False)
    with patch.dict(config._config, speech_engine="windows", ai_backend="none",
                    groq_speech_api_key="", openai_speech_api_key=""):
        yield


def test_builtin_skips_models_and_services():
    with patch("requests.post") as post, patch("core.transcriber.WhisperModel") as model:
        engine = make_transcriber()
        assert isinstance(engine, WindowsDictation)
        with patch.object(engine, "transcribe", return_value=("please send notes", "en", 1)):
            result = process_audio(engine, [1], 1, mode="smart")
        assert result.refined_text == "Please send notes."
        post.assert_not_called()
        model.assert_not_called()


def test_whisper_offline_only():
    config.update(dict(speech_engine="whisper", whisper_device="cpu"), auto_save=False)
    with patch("core.transcriber.WhisperModel") as model:
        make_transcriber().load_model()
        assert model.call_args.kwargs["local_files_only"]


def test_wav_format():
    with wave.open(io.BytesIO(wav_bytes(np.array([-2., 0, 2.])))) as audio:
        assert (audio.getnchannels(), audio.getframerate(), audio.getsampwidth()) == (1, 16000, 2)
        assert np.frombuffer(audio.readframes(3), dtype="<i2").tolist() == [-32767, 0, 32767]


@pytest.mark.parametrize("provider", PROVIDERS)
def test_own_key_and_no_automatic_upload(provider):
    config.set("speech_engine", provider, auto_save=False)
    engine = make_transcriber()
    with patch("requests.post") as post:
        with pytest.raises(RecognitionError):
            engine.load_model()
        config.set(provider + "_speech_api_key", "dummy", auto_save=False)
        engine.load_model()
        post.assert_not_called()
        post.return_value.status_code = 200
        post.return_value.json.return_value = {"text": "Hello"}
        assert engine.transcribe(np.ones(100))[0] == "Hello"
        assert post.call_args.args[0] == PROVIDERS[provider][1]
        args = post.call_args.kwargs
        assert args["headers"]["Authorization"] == "Bearer dummy"
        assert args["files"]["file"][1][:4] == b"RIFF"
        assert not args["allow_redirects"]
        assert args["data"]["model"] in PROVIDERS[provider][2]


@pytest.mark.parametrize("code", [302, 401, 429, 500])
def test_no_retry_or_fallback(code):
    config.set("groq_speech_api_key", "dummy", auto_save=False)
    with patch("requests.post", return_value=Mock(status_code=code)) as post:
        with pytest.raises(RecognitionError, match=str(code)):
            OnlineDictation("groq").transcribe(np.ones(100))
        post.assert_called_once()


def test_key_roundtrip(tmp_path):
    path = tmp_path / "settings.json"
    with patch("config.SETTINGS_FILE", path):
        settings = ConfigManager()
        settings.set("groq_speech_api_key", "example-only")
        assert "example-only" not in path.read_text(encoding="utf-8")
        assert ConfigManager().get("groq_speech_api_key") == "example-only"


def test_all_surfaces_have_cutouts_and_fit():
    for key, theme in BUILTIN_THEMES.items():
        for cfg in HUD_LAYOUTS.values():
            state = _build_hud_states(theme)["ready"]
            image = surface(key, theme, cfg, state)
            assert image.size == (cfg["width"], cfg["height"])
            assert image.getpixel((0, 0))[3] == 0
            assert image.getpixel((cfg["width"]//2, cfg["height"]//2))[3] == 255
