"""
LocalWhisper Pro — Transcriber
High-speed speech-to-text using faster-whisper (CTranslate2 backend).
Features CUDA hardware auto-acceleration, warm-up caching, and bilingual English/Hindi prompts.
"""

import os
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
import sys
import time
import threading
from pathlib import Path
from typing import Tuple, Optional, List
import numpy as np

from faster_whisper import WhisperModel
from config import (
    config, DEFAULT_CONFIG,
    WARMUP_CACHE_FILE,
    WARMUP_CACHE_MAX_AGE,
)


def _is_warmup_cached(device: str, model_name: str) -> bool:
    """Check if model warm-up was already cached within 24h."""
    try:
        if WARMUP_CACHE_FILE.exists():
            age = time.time() - os.path.getmtime(WARMUP_CACHE_FILE)
            if age < WARMUP_CACHE_MAX_AGE:
                with open(WARMUP_CACHE_FILE, "r", encoding="utf-8") as f:
                    content = f.read().strip()
                if content == f"{device}:{model_name}":
                    return True
    except Exception:
        pass
    return False


def _mark_warmup_done(device: str, model_name: str):
    """Write warm-up cache marker."""
    try:
        with open(WARMUP_CACHE_FILE, "w", encoding="utf-8") as f:
            f.write(f"{device}:{model_name}")
    except Exception:
        pass


def _clear_warmup_cache():
    """Clear warm-up cache marker."""
    try:
        if WARMUP_CACHE_FILE.exists():
            WARMUP_CACHE_FILE.unlink()
    except Exception:
        pass


def model_path(name):
    folder = Path(getattr(sys, "_MEIPASS", Path(__file__).parent.parent)) / "models" / name
    return str(folder) if (folder / "model.bin").is_file() else name


def _find_cached_models() -> List[str]:
    """Return a list of Whisper model names that are already fully cached locally."""
    cached = ["small"] if model_path("small") != "small" else []
    try:
        from huggingface_hub.constants import HF_HUB_CACHE
        hub_dir = Path(HF_HUB_CACHE)
        if not hub_dir.exists():
            return cached
        for item in hub_dir.iterdir():
            if item.is_dir() and item.name.startswith("models--Systran--"):
                snapshots = item / "snapshots"
                if snapshots.exists():
                    for snap in snapshots.iterdir():
                        if snap.is_dir() and all((snap / f).is_file() for f in ("model.bin", "config.json", "tokenizer.json")):
                            raw_name = item.name.replace("models--Systran--faster-", "")
                            if raw_name.startswith("distil-whisper-"):
                                m_id = "distil-" + raw_name.replace("distil-whisper-", "")
                            elif raw_name.startswith("whisper-"):
                                m_id = raw_name.replace("whisper-", "")
                            else:
                                m_id = raw_name
                            if m_id not in cached:
                                cached.append(m_id)
                            break
    except Exception:
        pass
    return cached


class Transcriber:
    """CTranslate2 Whisper transcriber with GPU auto-tuning."""

    def __init__(self):
        self._model: Optional[WhisperModel] = None
        self._current_model_name: Optional[str] = None
        self._current_device: Optional[str] = None
        self._lock = threading.RLock()
        self._is_loading = False

    @property
    def model_name(self):
        return self._current_model_name or config.get("whisper_model", "small")

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    @property
    def is_loading(self) -> bool:
        return self._is_loading

    def load_model(self, force: bool = False) -> None:
        """Load or reload the Whisper model into GPU/CPU memory."""
        with self._lock:
            target_model = config.get("whisper_model", "small")
            target_device = config.get("whisper_device", "cuda")
            target_compute = config.get("whisper_compute_type", "float16")

            if (
                not force
                and self._model is not None
                and self._current_model_name == target_model
                and self._current_device == target_device
            ):
                return

            self._is_loading = True
            t0 = time.perf_counter()
            print(
                f"[Transcriber] Loading model '{target_model}' on {target_device} ({target_compute})..."
            )

            try:
                self._model = WhisperModel(
                    model_path(target_model),
                    device=target_device,
                    compute_type=target_compute, local_files_only=True,
                )
                self._current_model_name = target_model
                self._current_device = target_device

                # CUDA Warm-up execution
                if target_device == "cuda":
                    if _is_warmup_cached(target_device, target_model):
                        elapsed = time.perf_counter() - t0
                        print(f"[Transcriber] Warm-up cached — model ready in {elapsed:.1f}s")
                    else:
                        print("[Transcriber] Performing CUDA warm-up pass...")
                        dummy_audio = np.random.randn(16000).astype(np.float32) * 0.05
                        segments, _ = self._model.transcribe(dummy_audio, vad_filter=False)
                        list(segments)
                        _mark_warmup_done(target_device, target_model)
                        elapsed = time.perf_counter() - t0
                        print(f"[Transcriber] Warm-up complete — ready in {elapsed:.1f}s")
                else:
                    elapsed = time.perf_counter() - t0
                    print(f"[Transcriber] CPU model ready in {elapsed:.1f}s")

            except Exception as e:
                err_msg = str(e).lower()
                if "cublas" in err_msg or "cuda" in err_msg or "cudnn" in err_msg or "library" in err_msg:
                    print(f"[Transcriber] CUDA failed: {e}. Falling back to CPU int8...")
                    _clear_warmup_cache()
                    try:
                        self._model = WhisperModel(
                            model_path(target_model),
                            device="cpu",
                            compute_type="int8", local_files_only=True,
                        )
                        self._current_model_name = target_model
                        self._current_device = "cpu"
                        config.set("whisper_device", "cpu")
                        config.set("whisper_compute_type", "int8")
                        elapsed = time.perf_counter() - t0
                        print(f"[Transcriber] CPU fallback model ready in {elapsed:.1f}s")
                    except Exception as cpu_e:
                        print(f"[Transcriber] CPU fallback failed: {cpu_e}")
                        self._model = None
                        if not self._try_cached_fallback("cpu", "int8", t0):
                            raise
                else:
                    print(f"[Transcriber] Model '{target_model}' load failed: {e}")
                    if not self._try_cached_fallback(target_device, target_compute, t0):
                        raise
            finally:
                self._is_loading = False

    def _try_cached_fallback(self, device: str, compute: str, t0: float) -> bool:
        """Attempt to fall back to an already cached local model."""
        cached = _find_cached_models()
        if not cached:
            return False

        # Prefer medium, small, base, tiny in that order
        priority = ["medium", "distil-large-v3", "small", "base", "tiny", "large-v3"]
        fallback_model = None
        for p in priority:
            if p in cached:
                fallback_model = p
                break
        if not fallback_model and cached:
            fallback_model = cached[0]

        if fallback_model:
            print(f"[Transcriber] Falling back to available local model '{fallback_model}'...")
            try:
                self._model = WhisperModel(model_path(fallback_model), device=device, compute_type=compute, local_files_only=True)
                self._current_model_name = fallback_model
                self._current_device = device
                config.set("whisper_model", fallback_model)
                elapsed = time.perf_counter() - t0
                print(f"[Transcriber] Local fallback model '{fallback_model}' ready in {elapsed:.1f}s")
                return True
            except Exception as e:
                print(f"[Transcriber] Local fallback to '{fallback_model}' failed: {e}")
        return False

    def transcribe(self, audio: np.ndarray) -> Tuple[str, str, float]:
        """
        Transcribe 16kHz float32 audio array.
        Returns: (transcribed_text, detected_language, confidence_prob)
        """
        with self._lock:
            if self._model is None:
                self.load_model()
            try:
                return self._decode(audio)
            except Exception as exc:
                if self._current_device != "cuda" or not any(
                    token in str(exc).lower() for token in ("cuda", "cublas", "cudnn")
                ):
                    raise
                _clear_warmup_cache()
                self._model = WhisperModel(model_path(self._current_model_name), device="cpu", compute_type="int8", local_files_only=True)
                self._current_device = "cpu"
                return self._decode(audio)

    def _decode(self, audio: np.ndarray) -> Tuple[str, str, float]:
        if self._model is None:
            raise RuntimeError("Whisper model could not be initialized.")

        beam_size = config.get("whisper_beam_size", 3)
        vad_filter = config.get("whisper_vad_filter", True)
        language = config.get("whisper_language", None)
        initial_prompt = config.get("whisper_initial_prompt", None)

        if initial_prompt == DEFAULT_CONFIG["whisper_initial_prompt"]:
            initial_prompt = None
        segments, info = self._model.transcribe(
            audio, beam_size=beam_size, vad_filter=vad_filter,
            initial_prompt=initial_prompt, language=language,
        )
        # Whisper segments already carry their own word boundaries.
        text = "".join(segment.text for segment in segments).strip()
        return text, (info.language or "en") if info else "en", info.language_probability if info else 1.0
