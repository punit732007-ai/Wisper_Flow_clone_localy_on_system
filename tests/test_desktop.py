import numpy as np
from unittest.mock import Mock, patch
from config import config
from core.local_models import Parakeet, personalize, format_local
from core.pipeline import process_audio
from main import make_transcriber


def test_engine_and_rules():
    with patch.dict(config._config, speech_engine="parakeet", ai_backend="none",
                    dictionary={"open ai": "OpenAI"}, snippets={"sign off": "Thanks"},
                    remove_fillers=True, writing_style="Formal", smart_format=False):
        engine = make_transcriber()
        assert isinstance(engine, Parakeet)
        text = "um open ai and sign off"
        assert personalize(text, "smart") == "OpenAI and Thanks."
        assert personalize(text, "direct") == text
        with patch.object(engine, "transcribe", return_value=(text, "en", 1.0)):
            result = process_audio(engine, np.ones(16000), 1, mode="smart")
            assert result.model_name == "Parakeet TDT 0.6B v2"
            assert result.raw_text == text


def test_formatter_preserves_numbers_and_accepts_lists():
    with patch("pathlib.Path.exists", return_value=True), patch("subprocess.run") as run:
        run.return_value = Mock(stdout=b"Pay 43 dollars. [end of text]")
        assert format_local("Pay 23 dollars.") == "Pay 23 dollars."
        run.return_value = Mock(stdout=b"1. Make tea\n2. Call home [end of text]")
        assert format_local("First make tea. Second call home.") == "1. Make tea\n2. Call home"


def test_parakeet_splits_long_clips():
    engine = Parakeet()
    engine.model = Mock()
    session = Mock()
    session.run.return_value.text = "speech"
    from contextlib import nullcontext
    engine.model.session.return_value = nullcontext(session)
    clip = np.full(65*16000, .1, dtype=np.float32)
    assert engine.transcribe(clip)[0] == "speech speech speech"
    assert sum(len(call.args[0]) for call in session.run.call_args_list) == len(clip)
