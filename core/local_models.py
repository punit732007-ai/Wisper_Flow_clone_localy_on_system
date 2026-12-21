"""Bundled offline engines and post-processing. No model server is required."""
from pathlib import Path
import os
import re
import subprocess
import sys
import tempfile
import threading
import numpy as np
from config import config
from core.windows_dictation import RecognitionError

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))


class Parakeet:
    model_name = "Parakeet TDT 0.6B v2"

    def __init__(self):
        self.is_loading = False
        self.model = None
        self._lock = threading.RLock()

    @property
    def is_loaded(self):
        return self.model is not None

    def load_model(self, force=False):
        with self._lock:
            if self.model and not force:
                return
            self.is_loading = True
            try:
                path = ROOT / "models/parakeet.gguf"
                if not path.exists():
                    raise FileNotFoundError(path)
                if getattr(sys, "frozen", False):
                    os.environ["TRANSCRIBE_LIBRARY"] = str(ROOT / "parakeet/transcribe.dll")
                import transcribe_cpp
                self.model = transcribe_cpp.Model(path, backend="cpu")
            except Exception as exc:
                raise RecognitionError("Parakeet could not load. Try Whisper in Settings → Speech.") from exc
            finally:
                self.is_loading = False

    def transcribe(self, audio):
        with self._lock:
            self.load_model()
            audio = np.ascontiguousarray(audio, dtype=np.float32)
            if not len(audio) or np.max(np.abs(audio)) < .001:
                return "", "en", 1.0
            outputs = []
            with self.model.session(n_threads=min(6, os.cpu_count() or 2)) as session:
                while len(audio) > 30 * 16000:
                    # Split on the quietest 50 ms window near each 30 second boundary.
                    frames = audio[24*16000:30*16000].reshape(-1, 800)
                    boundary = 24*16000 + np.argmin(np.mean(frames**2, axis=1))*800 + 400
                    outputs.append(session.run(audio[:boundary]).text.strip())
                    audio = audio[boundary:]
                if len(audio):
                    outputs.append(session.run(audio).text.strip())
            return " ".join(outputs).strip(), "en", 1.0


def format_local(text):
    """Use Qwen only for formatting. Reject missing numbers or unrelated output."""
    binary = ROOT / "llama/llama-completion.exe"
    model = ROOT / "models/cleanup.gguf"
    if not binary.exists() or not model.exists():
        raise RuntimeError("Install the complete desktop build to use Qwen.")
    # Chat template used by the Apache-2.0 Utter cleanup fine-tune.
    prompt = ("<|im_start|>system\nFormat this dictation. Add quotation marks, list layout and "
              "self-corrections where needed; otherwise return it unchanged.<|im_end|>\n<|im_start|>user\n" +
              text.replace("<|", "< |") + "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n")
    with tempfile.TemporaryDirectory(prefix="localwhisper-") as temp:
        path = Path(temp) / "input.txt"
        path.write_text(prompt, encoding="utf-8")
        output = subprocess.run(
            [str(binary), "-m", str(model), "-f", str(path), "--no-display-prompt", "--no-conversation",
             "--temp", "0", "-n", "768", "-c", "4096", "-t", "4", "-ngl", "0"],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            cwd=binary.parent, timeout=90, creationflags=subprocess.CREATE_NO_WINDOW, check=True)
    cleaned = output.stdout.decode("utf-8").strip().split("<|im_end|>")[0].strip()
    cleaned = cleaned.removesuffix("[end of text]").strip()
    unnumbered = re.sub(r"(?m)^\s*\d+[.)]\s+", "", cleaned)
    if (not cleaned or "<think>" in cleaned or len(cleaned) < len(text)*.55 or len(cleaned) > 2 * len(text) + 20 or
            re.findall(r"\d+", text) not in (re.findall(r"\d+", cleaned), re.findall(r"\d+", unnumbered))):
        return text
    return cleaned


def personalize(text, mode):
    if mode == "direct":
        return text
    if config.get("remove_fillers", False):
        text = re.sub(r"(?i)\b(?:um+|uh+|hmm+)\b[, ]*", "", text).strip() or text
    if mode == "smart" and config.get("smart_format", False):
        try:
            text = format_local(text)
        except (OSError, RuntimeError, subprocess.SubprocessError, UnicodeError) as exc:
            print("[Formatting] Kept the original:", type(exc).__name__)
    for kind in ("dictionary", "snippets"):
        rules = config.get(kind, {})
        if rules:
            normalized = {k.casefold(): v for k, v in rules.items() if k.strip()}
            if normalized:
                pattern = "|".join(map(re.escape, sorted(normalized, key=len, reverse=True)))
                text = re.sub(r"(?<!\w)(?:" + pattern + r")(?!\w)",
                              lambda m: normalized.get(m[0].casefold(), m[0]), text, flags=re.I)
    style = config.get("writing_style", "Original")
    if mode == "smart" and style != "Original":
        if style == "Formal":
            text = text[:1].upper() + text[1:]
            if not text.endswith((".", "!", "?", "।")):
                text += "."
        elif style == "Excited":
            text = text.rstrip(".!") + "!"
        else:
            text = text.rstrip(".")
            if style == "Very casual":
                text = text.lower()
    return text
